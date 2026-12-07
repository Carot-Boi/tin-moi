"""Bước ②: chuẩn hoá URL, tạo id, lọc tin cũ, loại tin trùng."""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from rapidfuzz import fuzz

_TRACKING_PREFIXES = ("utm_", "fbclid", "gclid", "ocid", "cmpid", "at_", "mc_")


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.netloc == "news.google.com":
        # link Google News giữ nguyên (đường dẫn chính là định danh)
        return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    query = [(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith(_TRACKING_PREFIXES)]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), urlencode(query), ""))


def make_id(url: str) -> str:
    return hashlib.sha1(canonical_url(url).encode("utf-8")).hexdigest()[:16]


def normalize(items: list[dict], seen: dict, settings: dict, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    max_age = timedelta(hours=settings["fetch"]["max_age_hours"])
    threshold = settings["select"]["title_similarity"]

    out: list[dict] = []
    ids: set[str] = set()
    for it in items:
        it["id"] = make_id(it["url"])
        if it["id"] in seen or it["id"] in ids:
            continue
        if it["published_at"]:
            if now - datetime.fromisoformat(it["published_at"]) > max_age:
                continue
        else:
            it["published_at"] = now.isoformat()
        it["fetched_at"] = now.isoformat()
        # trùng tiêu đề gần giống (cùng một tin đăng lại / đăng qua nhiều kênh)
        if any(fuzz.token_sort_ratio(it["title_orig"], o["title_orig"]) >= threshold for o in out):
            continue
        ids.add(it["id"])
        out.append(it)
    return out
