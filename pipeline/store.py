"""Bước ⑦: lưu dữ liệu JSON (seen, tin theo ngày, latest cho web)."""
from __future__ import annotations

import json
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import ARTICLES_DIR, CATEGORIES, DATA_DIR

ARTICLE_FIELDS = (
    "id", "url", "source_id", "published_at", "fetched_at",
    "title_orig", "title_vi", "summary_vi", "category", "keywords", "importance", "related",
)


def _read(path: Path, default):
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _nfc(obj):
    """Chuẩn hoá mọi chuỗi về Unicode NFC (dấu tiếng Việt dựng sẵn)."""
    if isinstance(obj, str):
        return unicodedata.normalize("NFC", obj)
    if isinstance(obj, list):
        return [_nfc(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _nfc(v) for k, v in obj.items()}
    return obj


def _write(path: Path, data) -> None:
    data = _nfc(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    tmp.replace(path)


def load_seen() -> dict:
    return _read(DATA_DIR / "seen.json", {})


def save_seen(seen: dict, settings: dict, now: datetime) -> None:
    cutoff = (now - timedelta(days=settings["retention"]["seen_days"])).date().isoformat()
    _write(DATA_DIR / "seen.json", {k: v for k, v in seen.items() if v >= cutoff})


def local_day(iso: str, tz: ZoneInfo) -> str:
    return datetime.fromisoformat(iso).astimezone(tz).date().isoformat()


def save_articles(articles: list[dict], settings: dict) -> None:
    tz = ZoneInfo(settings["timezone"])
    by_day: dict[str, list[dict]] = {}
    for a in articles:
        by_day.setdefault(local_day(a["fetched_at"], tz), []).append({k: a.get(k) for k in ARTICLE_FIELDS})
    for day, new in by_day.items():
        path = ARTICLES_DIR / f"{day}.json"
        existing = {a["id"]: a for a in _read(path, [])}
        existing.update({a["id"]: a for a in new})
        merged = sorted(existing.values(), key=lambda a: a["published_at"], reverse=True)
        _write(path, merged)


def recent_articles(hours: int = 36, limit: int = 80) -> list[dict]:
    """Bài đã đăng gần đây (từ latest.json) để so trùng sự kiện với tin mới."""
    latest = _read(DATA_DIR / "latest.json", {})
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    items = [a for a in latest.get("articles", []) if a.get("fetched_at", "") >= cutoff]
    items.sort(key=lambda a: (a.get("importance", 0), a.get("published_at", "")), reverse=True)
    return items[:limit]


def add_related(updates: dict[str, list[dict]], max_related: int = 8) -> int:
    """Gắn tin mới (cùng sự kiện) vào mục "Cùng đưa tin" của bài đã đăng. Trả về số tin đã gắn."""
    if not updates:
        return 0
    added = 0
    for path in sorted(ARTICLES_DIR.glob("*.json"), reverse=True)[:5]:
        articles = _read(path, [])
        changed = False
        for a in articles:
            new = updates.get(a["id"])
            if not new:
                continue
            rel = a.get("related") or []
            have = {r["url"] for r in rel} | {a["url"]}
            have_src = {r["source_id"] for r in rel} | {a["source_id"]}
            for it in new:
                if it["url"] in have or it["source_id"] in have_src or len(rel) >= max_related:
                    continue
                rel.append({"source_id": it["source_id"], "url": it["url"], "title_orig": it["title_orig"]})
                have.add(it["url"])
                have_src.add(it["source_id"])
                added += 1
                changed = True
            a["related"] = rel
        if changed:
            _write(path, articles)
    return added


def prune_archive(settings: dict, now: datetime) -> None:
    cutoff = (now - timedelta(days=settings["retention"]["archive_days"])).date().isoformat()
    for p in ARTICLES_DIR.glob("*.json"):
        if p.stem < cutoff:
            p.unlink()


def build_latest(sources: list[dict], settings: dict, now: datetime, run_stats: dict,
                 source_status: dict | None = None) -> dict:
    from .digest import latest_digests  # tránh import vòng

    tz = ZoneInfo(settings["timezone"])
    days = sorted((p.stem for p in ARTICLES_DIR.glob("*.json")), reverse=True)
    recent: list[dict] = []
    for day in days[: settings["retention"]["latest_days"]]:
        recent.extend(_read(ARTICLES_DIR / f"{day}.json", []))
    recent.sort(key=lambda a: a["published_at"], reverse=True)

    previous = _read(DATA_DIR / "latest.json", {})
    last_new_at = now.isoformat() if run_stats.get("summarized") else previous.get("last_new_at")

    latest = {
        "updated_at": now.isoformat(),
        "last_new_at": last_new_at,
        "timezone": str(tz),
        "categories": CATEGORIES,
        "sources": {
            s["id"]: {k: s.get(k) for k in ("name", "country", "lang", "label") if s.get(k)} for s in sources
        },
        "days": days,
        "run": run_stats,
        "source_status": source_status if source_status is not None else previous.get("source_status", {}),
        "digests": latest_digests(),
        "articles": recent,
    }
    _write(DATA_DIR / "latest.json", latest)
    return latest
