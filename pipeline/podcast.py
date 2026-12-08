"""Podcast MP3 cho bản tin sáng/tối, đọc bằng giọng neural tiếng Việt.

Nhà cung cấp giọng (config `podcast.provider`):
- `edge`: dịch vụ đọc của trình duyệt Microsoft Edge (thư viện edge-tts). Không cần tài khoản,
  miễn phí, nhưng KHÔNG chính thức: Microsoft có thể đổi/chặn bất cứ lúc nào.
- `azure`: Azure AI Speech (chính thức). Cần tài khoản Azure + secret AZURE_SPEECH_KEY,
  AZURE_SPEECH_REGION. Gói miễn phí F0: 500.000 ký tự/tháng (đủ cho ~2 bản tin/ngày).
- `off`: không tạo podcast (web dùng giọng có sẵn của máy).
Hai nhà cung cấp dùng cùng bộ giọng: vi-VN-HoaiMyNeural (nữ), vi-VN-NamMinhNeural (nam).

Lưu trữ: file MP3 nằm ở data/audio/ và KHÔNG lưu trong git (để repo không phình to).
Mỗi lần chạy, file của các bản tin gần đây được tải lại từ trang web đang chạy (site_url);
chỉ bản tin chưa có podcast mới được tạo mới.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import httpx

from .config import DATA_DIR

log = logging.getLogger(__name__)

AUDIO_DIR = DATA_DIR / "audio"
DIGESTS_DIR = DATA_DIR / "digests"
BITRATE = 48_000  # audio-24khz-48kbitrate-mono-mp3 (cả edge và azure)


class PodcastError(RuntimeError):
    pass


# ── Kịch bản đọc ──
def build_segments(digest: dict) -> list[str]:
    """Chia bản tin thành các đoạn đọc (mở đầu, từng tin, kết) để tạo song song."""
    segs = [f"{digest['title']}.\n\n{digest['intro']}".strip()]
    for it in digest.get("items", []):
        segs.append(f"{it['headline']}.\n{it['text']}".strip())
    if digest.get("outro"):
        segs.append(digest["outro"].strip())
    return [s for s in segs if s]


def mp3_duration_s(size_bytes: int) -> int:
    return round(size_bytes * 8 / BITRATE)


# ── Nhà cung cấp giọng ──
async def _edge_segment(text: str, voice: str, rate: str) -> bytes:
    import edge_tts  # chỉ cần khi dùng provider edge

    buf = bytearray()
    async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
        if chunk["type"] == "audio":
            buf.extend(chunk["data"])
    if not buf:
        raise PodcastError("edge-tts không trả âm thanh")
    return bytes(buf)


async def _edge_all(segments: list[str], voice: str, rate: str, concurrency: int) -> bytes:
    sem = asyncio.Semaphore(concurrency)

    async def one(text: str) -> bytes:
        async with sem:
            for attempt, wait in enumerate((5, 15, 30, None)):
                try:
                    return await _edge_segment(text, voice, rate)
                except Exception as e:  # mạng chập chờn / bị giới hạn tạm thời → chờ lâu dần rồi thử lại
                    if wait is None:
                        raise PodcastError(f"edge-tts lỗi: {e}") from e
                    log.warning("  edge-tts lỗi (lần %d), thử lại sau %ds", attempt + 1, wait)
                    await asyncio.sleep(wait)
        raise PodcastError("không tới được")

    parts = await asyncio.gather(*(one(s) for s in segments))
    # các đoạn cùng định dạng MP3 (24kHz, 48kbps, mono) → nối thẳng các frame là phát liền mạch
    return b"".join(parts)


def _ssml(segments: list[str], voice: str, rate: str, pause_ms: int) -> str:
    pct = rate if rate.endswith("%") else f"{rate}%"
    body = f'<break time="{pause_ms}ms"/>'.join(escape(s).replace("\n", " ") for s in segments)
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="vi-VN">'
        f'<voice name="{voice}"><prosody rate="{pct}">{body}</prosody></voice></speak>'
    )


def _azure_all(segments: list[str], voice: str, rate: str, pause_ms: int) -> bytes:
    key, region = os.environ.get("AZURE_SPEECH_KEY"), os.environ.get("AZURE_SPEECH_REGION")
    if not key or not region:
        raise PodcastError("Thiếu AZURE_SPEECH_KEY / AZURE_SPEECH_REGION")
    r = httpx.post(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "tin-moi",
        },
        content=_ssml(segments, voice, rate, pause_ms).encode("utf-8"),
        timeout=300,
    )
    if r.status_code != 200:
        raise PodcastError(f"Azure TTS lỗi HTTP {r.status_code}: {r.text[:200]}")
    return r.content


def synthesize(segments: list[str], cfg: dict) -> bytes:
    provider = cfg.get("provider", "edge")
    voice, rate = cfg.get("voice", "vi-VN-HoaiMyNeural"), cfg.get("rate", "+0%")
    if provider == "edge":
        return asyncio.run(_edge_all(segments, voice, rate, cfg.get("concurrency", 2)))
    if provider == "azure":
        return _azure_all(segments, voice, rate, cfg.get("pause_ms", 700))
    raise PodcastError(f"podcast.provider không hợp lệ: {provider}")


# ── Lưu trữ ──
def _digest_files(limit: int) -> list[Path]:
    return sorted(DIGESTS_DIR.glob("*.json"), key=lambda p: p.stem, reverse=True)[:limit]


def fetch_existing(site_url: str, keep: int) -> int:
    """Tải lại MP3 đã có trên web (vì MP3 không lưu trong git). Trả về số file tải được."""
    if not site_url:
        return 0
    got = 0
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        for p in _digest_files(keep):
            d = json.loads(p.read_text(encoding="utf-8"))
            audio = d.get("audio")
            if not audio:
                continue
            dest = DATA_DIR / audio["file"]
            if dest.exists():
                continue
            try:
                r = client.get(f"{site_url.rstrip('/')}/{audio['file']}")
                if r.status_code == 200 and r.headers.get("content-type", "").startswith("audio"):
                    dest.write_bytes(r.content)
                    got += 1
                else:
                    log.warning("Không tải lại được %s (HTTP %s)", audio["file"], r.status_code)
            except httpx.HTTPError as e:
                log.warning("Không tải lại được %s: %s", audio["file"], e)
    return got


def make_podcasts(settings: dict, now: datetime) -> list[str]:
    """Tạo MP3 cho các bản tin gần đây chưa có podcast (hoặc mất file). Trả về danh sách id đã tạo."""
    cfg = settings.get("podcast", {})
    if cfg.get("provider", "off") == "off":
        return []
    from .store import _write  # tránh import vòng

    keep = cfg.get("keep_digests", 6)
    fetched = fetch_existing(settings.get("site_url", ""), keep)
    if fetched:
        log.info("  tải lại %d podcast từ web", fetched)

    made = []
    for p in _digest_files(cfg.get("backfill", 2)):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("audio") and (DATA_DIR / d["audio"]["file"]).exists():
            continue  # đã có (hoặc vừa tải lại từ web); nếu mất file thì tạo lại
        segments = build_segments(d)
        try:
            data = synthesize(segments, cfg)
        except PodcastError as e:
            log.error("Podcast %s lỗi: %s", d["id"], e)
            continue
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        rel = f"audio/{d['id']}.mp3"
        (DATA_DIR / rel).write_bytes(data)
        d["audio"] = {
            "file": rel,
            "bytes": len(data),
            "duration_s": mp3_duration_s(len(data)),
            "voice": cfg.get("voice"),
            "provider": cfg.get("provider"),
            "created_at": now.isoformat(),
        }
        _write(p, d)
        made.append(d["id"])
        log.info("  🎧 podcast %s: %ds, %d KB", d["id"], d["audio"]["duration_s"], len(data) // 1024)
    return made


def audio_files_for_site(keep: int) -> list[Path]:
    """Các file MP3 cần đưa lên web (của các bản tin gần đây, nếu có trên máy)."""
    out = []
    for p in _digest_files(keep):
        audio = json.loads(p.read_text(encoding="utf-8")).get("audio")
        if audio and (DATA_DIR / audio["file"]).exists():
            out.append(DATA_DIR / audio["file"])
    return out
