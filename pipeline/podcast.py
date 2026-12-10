"""Podcast MP3 cho bản tin sáng/tối, đọc bằng giọng neural tiếng Việt.

Nhà cung cấp giọng (config `podcast.provider`):
- `vieneu`: VieNeu-TTS, mã nguồn mở (Apache 2.0), chạy ngay trên máy chủ GitHub, không cần
  tài khoản (pipeline/voice.py). Giọng đặt tên tiếng Việt, ví dụ "Hải Đăng" (nam, Bắc).
- `azure`: Azure AI Speech (chính thức). Cần tài khoản Azure + secret AZURE_SPEECH_KEY,
  AZURE_SPEECH_REGION. Gói miễn phí F0: 500.000 ký tự/tháng. Giọng vi-VN-HoaiMyNeural / NamMinhNeural.
- `off`: không tạo podcast (web dùng giọng có sẵn của máy).
(Đã bỏ edge-tts: nó dùng dịch vụ đọc riêng của trình duyệt Edge bằng cách giả làm Edge.)

Lưu trữ: file MP3 nằm ở data/audio/ và KHÔNG lưu trong git (để repo không phình to).
Mỗi lần chạy, file của các bản tin gần đây được tải lại từ trang web đang chạy (site_url);
chỉ bản tin chưa có podcast mới được tạo mới.
"""
from __future__ import annotations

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
BITRATE = 48_000  # MP3 24 kHz mono 48 kbps (vieneu qua voice.py, azure audio-24khz-48kbitrate-mono-mp3)


class PodcastError(RuntimeError):
    pass


# ── Kịch bản đọc ──
def build_script(digest: dict) -> list[dict]:
    """Kịch bản đọc: [{title, article_id, text}] gồm mở đầu, từng tin nóng, góc chủ đề riêng, kết."""
    script = [{"title": "Mở đầu", "article_id": None, "text": f"{digest['title']}.\n\n{digest['intro']}".strip()}]
    for it in digest.get("items", []):
        script.append({"title": it["headline"], "article_id": it["article_id"],
                       "text": f"{it['headline']}.\n{it['text']}".strip()})
    for k, it in enumerate(digest.get("focus_items") or []):
        lead = f"Tiếp theo là {digest.get('focus_title') or 'mục tin riêng'}.\n\n" if k == 0 else ""
        script.append({"title": it["headline"], "article_id": it["article_id"], "focus": True,
                       "text": f"{lead}{it['headline']}.\n{it['text']}".strip()})
    if digest.get("outro"):
        script.append({"title": "Kết", "article_id": None, "text": digest["outro"].strip()})
    return [s for s in script if s["text"]]


def build_segments(digest: dict) -> list[str]:
    return [s["text"] for s in build_script(digest)]


def mp3_duration_s(size_bytes: int) -> int:
    return round(size_bytes * 8 / BITRATE)


# ── Nhà cung cấp giọng ──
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


def synthesize(segments: list[str], cfg: dict) -> tuple[bytes, list[float] | None]:
    """Trả về (MP3, giây bắt đầu của từng đoạn hoặc None nếu nhà cung cấp không cho biết)."""
    provider = cfg.get("provider", "vieneu")
    voice, rate = cfg.get("voice", "Hải Đăng"), cfg.get("rate", "+0%")
    if provider == "vieneu":
        from . import voice as vn

        try:
            return vn.synth_mp3_timed(segments, voice, cfg.get("pause_ms", 700) / 1000)
        except Exception as e:  # thư viện / mô hình lỗi → báo lỗi podcast, không làm hỏng lần chạy
            raise PodcastError(f"VieNeu lỗi: {e}") from e
    if provider == "azure":
        return _azure_all(segments, voice, rate, cfg.get("pause_ms", 700)), None
    raise PodcastError(f"podcast.provider không hợp lệ: {provider}")


# ── Lưu trữ ──
def _digest_files(limit: int) -> list[Path]:
    """N bản tin gần nhất + báo cáo tuần còn hiển thị trên web (xem digest.active_digest_paths)."""
    from .digest import active_digest_paths

    return active_digest_paths(limit, DIGESTS_DIR)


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
    """Tạo MP3 cho các bản tin gần đây chưa có podcast (hoặc mất file, hoặc đổi giọng). Trả về id đã tạo."""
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
        a = d.get("audio")
        if a and (DATA_DIR / a["file"]).exists() and a.get("voice") == cfg.get("voice"):
            continue  # đã có, đúng giọng đang chọn; mất file hoặc đổi giọng thì tạo lại
        script = build_script(d)
        try:
            data, starts = synthesize([s["text"] for s in script], cfg)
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
        if starts:  # mục lục: bấm tên tin trên web để nhảy tới đoạn đó
            d["audio"]["chapters"] = [
                {"title": s["title"], "article_id": s["article_id"], "start": round(t, 1),
                 **({"focus": True} if s.get("focus") else {})}
                for s, t in zip(script, starts)
            ]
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
