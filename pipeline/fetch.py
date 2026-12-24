"""Bước ①: đọc RSS của các nguồn."""
from __future__ import annotations

import html
import logging
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser
import httpx

log = logging.getLogger(__name__)

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_IMG_RE = re.compile(r"<img[^>]+src=[\"']([^\"']+)", re.I)
VN = timezone(timedelta(hours=7))


def clean_text(s: str | None) -> str:
    if not s:
        return ""
    s = _TAG_RE.sub(" ", s)
    s = html.unescape(s)
    # một số báo Việt dùng Unicode tổ hợp (NFD) → dấu bị tách khi hiển thị; chuẩn hoá về NFC
    s = unicodedata.normalize("NFC", s)
    return _WS_RE.sub(" ", s).strip()


def _odd_time(raw: str) -> datetime | None:
    """Kiểu ngày giờ lạ của vài báo Việt: "Thu, 24 Dec 2026 10:34:00 +07" (VTV), "12/24/2026 10:58:00 AM" (Tuổi Trẻ)."""
    raw = _WS_RE.sub(" ", raw).strip()   # Tuổi Trẻ dùng khoảng trắng đặc biệt trước AM/PM
    if re.search(r" [+-]\d{2}$", raw):
        try:
            return parsedate_to_datetime(raw + "00").astimezone(timezone.utc)
        except (TypeError, ValueError):
            return None
    try:
        return datetime.strptime(raw, "%m/%d/%Y %I:%M:%S %p").replace(tzinfo=VN).astimezone(timezone.utc)
    except ValueError:
        return None


def _feed_image(entry) -> str | None:
    """Ảnh nhỏ kèm theo tin trong RSS (dùng làm ảnh trong danh sách, xem images.py)."""
    for key in ("media_thumbnail", "media_content"):
        for m in entry.get(key) or []:
            if m.get("url"):
                return html.unescape(m["url"])
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and str(link.get("type", "image")).startswith("image"):
            return html.unescape(link.get("href", "")) or None
    m = _IMG_RE.search(entry.get("summary") or "")
    return html.unescape(m.group(1)) if m else None


def _entry_time(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            try:
                return datetime(*t[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                pass
    for key in ("published", "updated"):
        raw = entry.get(key)
        if raw and (odd := _odd_time(raw)):
            return odd
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                pass
    return None


def _strip_gn_suffix(title: str, source_name: str) -> str:
    """Google News thêm ' - Tên báo' vào cuối tiêu đề."""
    if " - " in title:
        head, _, tail = title.rpartition(" - ")
        if head and len(tail) < 40:
            return head.strip()
    return title


def _get_with_retry(client: httpx.Client, url: str, attempts: int = 2) -> httpx.Response:
    """GET, thử lại 1 lần khi lỗi mạng / 429 / 5xx."""
    last: Exception | None = None
    for i in range(attempts):
        try:
            resp = client.get(url)
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError as e:
            last = e
            if e.response.status_code != 429 and e.response.status_code < 500:
                break  # lỗi 4xx khác (404, 403...) → thử lại cũng vô ích
        except httpx.HTTPError as e:
            last = e
        if i + 1 < attempts:
            time.sleep(4)
    raise last  # type: ignore[misc]


def _short_error(e: Exception) -> str:
    if isinstance(e, httpx.HTTPStatusError):
        return f"HTTP {e.response.status_code}"
    return type(e).__name__


def fetch_source(source: dict, client: httpx.Client, max_items: int) -> tuple[list[dict], str | None]:
    """Trả về (danh sách tin, lỗi hoặc None)."""
    try:
        resp = _get_with_retry(client, source["url"])
    except httpx.HTTPError as e:
        log.warning("Nguồn %s lỗi: %s", source["id"], _short_error(e))
        return [], _short_error(e)

    feed = feedparser.parse(resp.content)
    items: list[dict] = []
    now = datetime.now(timezone.utc)
    for entry in feed.entries[: max_items * 3]:  # đọc dư rồi lọc theo thời gian sau
        url = entry.get("link")
        title = clean_text(entry.get("title"))
        if not url or not title:
            continue
        desc = clean_text(entry.get("summary") or entry.get("description"))
        if source.get("type") == "google_news":
            title = _strip_gn_suffix(title, source["name"])
            desc = ""  # mô tả của Google News chỉ lặp lại tiêu đề
        published = _entry_time(entry)
        if published and published > now:
            published = now
        items.append(
            {
                "url": url,
                "title_orig": title,
                "description": desc[:600],
                "published_at": published.isoformat() if published else None,
                "source_id": source["id"],
                "feed_image": _feed_image(entry),
                # nguồn gom nhiều báo (multi: true) → ghi tên báo thật
                "publisher": clean_text((entry.get("source") or {}).get("title")) or None if source.get("multi") else None,
            }
        )
    # mới nhất trước; tin không có ngày xếp cuối
    items.sort(key=lambda x: x["published_at"] or "", reverse=True)
    if not feed.entries:
        return [], "RSS rỗng"
    return items[: max_items], None


def fetch_all(sources: list[dict], settings: dict) -> tuple[list[dict], dict[str, dict]]:
    """Trả về (tất cả tin, tình trạng từng nguồn {id: {count, error}})."""
    cfg = settings["fetch"]
    headers = {"User-Agent": cfg["user_agent"]}
    results: list[dict] = []
    status: dict[str, dict] = {}
    with httpx.Client(headers=headers, timeout=cfg["timeout_seconds"], follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = {
                s["id"]: pool.submit(fetch_source, s, client, cfg["max_per_source"]) for s in sources
            }
            for sid, fut in futures.items():
                items, error = fut.result()
                log.info("  %-14s %3d tin%s", sid, len(items), f"  (lỗi: {error})" if error else "")
                status[sid] = {"count": len(items), "error": error}
                results.extend(items)
    return results, status
