"""Máy chủ đọc tin (Hugging Face Space, CPU miễn phí) cho https://bantinmoi.pages.dev.

- GET /tts/<mã tin>.mp3[?d=YYYY-MM-DD]: đọc tin bằng VieNeu-TTS. Đã có sẵn → trả file (hỗ trợ tua);
  chưa có → vừa tạo vừa phát (bắt đầu nghe sau khoảng 1 giây), xong thì lưu lại.
- Chỉ đọc tin có trên trang (tra theo mã tin trong data/latest.json), không nhận văn bản tuỳ ý.
- Lúc rảnh, tự đọc trước các tin mới nhất để bấm là nghe ngay. Người dùng bấm nghe luôn được ưu tiên:
  việc đọc trước sẽ dừng lại nhường máy.
"""
from __future__ import annotations

import asyncio
import logging
import os
import queue
import re
import threading
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

import voice

SITE = os.environ.get("SITE_URL", "https://bantinmoi.pages.dev").rstrip("/")
VOICE = os.environ.get("VOICE", "Hải Đăng")
CACHE = Path(os.environ.get("CACHE_DIR", "/tmp/tts-cache"))
KEEP_DAYS = 4
CACHE.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("tts")

app = FastAPI(title="Tin Mới TTS")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[SITE, "http://localhost:8000"],
    allow_methods=["GET"],
    expose_headers=["Content-Length", "Content-Range", "Accept-Ranges"],
)

ID_RE = re.compile(r"[0-9a-f]{16}")
DAY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

gen_lock = threading.Lock()   # CPU chỉ đọc nổi một tin một lúc
users_waiting = 0             # >0 → việc đọc trước phải nhường
_wait_mx = threading.Lock()
_json_cache: dict[str, tuple[float, object]] = {}


# ── Dữ liệu tin ──
def get_json(url: str, ttl: float):
    hit = _json_cache.get(url)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    r = httpx.get(url, timeout=20, follow_redirects=True)
    r.raise_for_status()
    data = r.json()
    _json_cache[url] = (time.time(), data)
    return data


def text_of(a: dict, sources: dict) -> str:
    name = (sources.get(a.get("source_id")) or {}).get("name") or a.get("source_id", "")
    others = [(sources.get(r.get("source_id")) or {}).get("name") for r in a.get("related") or []]
    others = [o for o in others if o]
    also = f" Cùng đưa tin: {', '.join(others)}." if others else ""
    return f"Tin từ {name}. {a.get('title_vi', '')}. {a.get('summary_vi', '')}{also}"


def lookup(aid: str, day: str | None) -> str | None:
    for ttl in (300, 20):   # không thấy → tải lại latest.json (tin vừa đăng)
        latest = get_json(f"{SITE}/data/latest.json", ttl)
        a = next((x for x in latest.get("articles", []) if x.get("id") == aid), None)
        if a:
            return text_of(a, latest.get("sources", {}))
    if day and DAY_RE.fullmatch(day):
        try:
            arts = get_json(f"{SITE}/data/articles/{day}.json", 3600)
        except httpx.HTTPError:
            return None
        a = next((x for x in arts if x.get("id") == aid), None)
        if a:
            return text_of(a, latest.get("sources", {}))
    return None


# ── Tạo giọng ──
def synth(text: str, dest: Path, out: queue.Queue | None, stop: threading.Event, background: bool) -> bool:
    """Đọc text → dest (MP3). Gửi từng mẩu vào `out` nếu có. Trả False nếu bị dừng giữa chừng."""
    mp3 = voice.Mp3Stream()
    buf = bytearray()
    for chunk in voice.engine().infer_stream(text, voice=VOICE):
        if stop.is_set() or (background and users_waiting):
            return False
        b = mp3.feed(chunk)
        buf += b
        if out is not None and b:
            out.put(b)
    b = mp3.close()
    buf += b
    if out is not None and b:
        out.put(b)
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(buf)
    os.replace(tmp, dest)
    return True


def user_job(aid: str, text: str, out: queue.Queue, stop: threading.Event) -> None:
    global users_waiting
    dest = CACHE / f"{aid}.mp3"
    with _wait_mx:
        users_waiting += 1
    try:
        with gen_lock:
            with _wait_mx:
                users_waiting -= 1
            if dest.exists():                      # vừa có người khác tạo xong
                out.put(dest.read_bytes())
            else:
                t = time.time()
                if synth(text, dest, out, stop, background=False):
                    log.info("đọc %s theo yêu cầu: %.1fs", aid, time.time() - t)
    except Exception as e:  # báo lỗi cho trình phát; web tự chuyển sang giọng máy
        log.exception("lỗi đọc %s", aid)
        out.put(e)
    finally:
        out.put(None)


def prefetch_loop() -> None:
    """Lúc rảnh: đọc trước tin mới nhất chưa có, dọn file cũ."""
    time.sleep(20)
    while True:
        try:
            cutoff = time.time() - KEEP_DAYS * 86400
            for f in CACHE.glob("*.mp3"):
                if f.stat().st_mtime < cutoff:
                    f.unlink(missing_ok=True)
            latest = get_json(f"{SITE}/data/latest.json", 300)
            sources = latest.get("sources", {})
            todo = [a for a in sorted(latest.get("articles", []), key=lambda a: a.get("fetched_at", ""), reverse=True)
                    if ID_RE.fullmatch(a.get("id", "")) and not (CACHE / f"{a['id']}.mp3").exists()]
            for a in todo:
                if users_waiting:
                    break
                with gen_lock:
                    dest = CACHE / f"{a['id']}.mp3"
                    if not dest.exists():
                        synth(text_of(a, sources), dest, None, threading.Event(), background=True)
            time.sleep(30 if todo else 300)
        except Exception:
            log.exception("lỗi đọc trước")
            time.sleep(120)


@app.on_event("startup")
def startup() -> None:
    threading.Thread(target=lambda: voice.engine(), daemon=True).start()
    if os.environ.get("PREFETCH", "1") == "1":
        threading.Thread(target=prefetch_loop, daemon=True).start()


@app.get("/")
def health():
    return {"ok": True, "voice": VOICE, "cached": len(list(CACHE.glob("*.mp3"))), "busy": gen_lock.locked()}


@app.get("/tts/{aid}.mp3")
async def tts(aid: str, d: str | None = None):
    if not ID_RE.fullmatch(aid):
        raise HTTPException(404)
    dest = CACHE / f"{aid}.mp3"
    if dest.exists():
        return FileResponse(dest, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=604800"})
    text = await asyncio.to_thread(lookup, aid, d)
    if not text:
        raise HTTPException(404, "Không có tin này")

    out: queue.Queue = queue.Queue()
    stop = threading.Event()
    threading.Thread(target=user_job, args=(aid, text, out, stop), daemon=True).start()

    async def body():
        try:
            while True:
                item = await asyncio.to_thread(out.get)
                if item is None or isinstance(item, Exception):
                    break
                yield item
        finally:
            stop.set()   # người nghe bấm sang tin khác → dừng để nhường máy

    return StreamingResponse(body(), media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
