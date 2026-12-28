"""Bước ⑦: lưu dữ liệu JSON (seen, tin theo ngày, latest cho web)."""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import ARTICLES_DIR, CATEGORIES, DATA_DIR

ARTICLE_FIELDS = (
    "id", "url", "source_id", "published_at", "fetched_at",
    "title_orig", "title_vi", "summary_vi", "category", "keywords", "importance", "related", "focus",
    "story", "perspectives", "image", "image_by", "image_small", "publisher", "brief",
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


def _recent_day_articles(n_days: int) -> list[dict]:
    out: list[dict] = []
    for path in sorted(ARTICLES_DIR.glob("*.json"), reverse=True)[:n_days]:
        out.extend(_read(path, []))
    return out


def recent_articles(hours: int = 36, limit: int = 80) -> list[dict]:
    """Bài đã đăng gần đây (đọc từ file theo ngày) để so trùng sự kiện với tin mới."""
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    items = [a for a in _recent_day_articles(3) if a.get("fetched_at", "") >= cutoff]
    items.sort(key=lambda a: (a.get("importance", 0), a.get("published_at", "")), reverse=True)
    return items[:limit]


def rewrites(existing: dict[str, list[dict]], sources_by_id: dict, hours: int = 48) -> list[dict]:
    """Bài đã đăng mà lúc đó mới có tiêu đề, nay có báo khác đọc được nội dung → viết lại, giữ nguyên mã tin và link.

    Gọi sau add_related: báo đưa tin đầu tiên chuyển xuống mục "cùng đưa tin"."""
    def short(a: dict) -> bool:
        return bool(a.get("brief")) or (not sources_by_id.get(a["source_id"], {}).get("fulltext")
                                        and len(a["summary_vi"].split()) < 45)

    out = []
    for a in recent_articles(hours, 5000):
        full = [it for it in existing.get(a["id"], []) if sources_by_id.get(it["source_id"], {}).get("fulltext")]
        if not full or not short(a):
            continue
        new = max(full, key=lambda it: (sources_by_id[it["source_id"]].get("weight", 1.0), len(it.get("description") or "")))
        first = {k: a[k] for k in ("source_id", "url", "title_orig", "publisher") if a.get(k)}
        out.append({**a, **{k: new.get(k) for k in ("source_id", "url", "title_orig", "description", "feed_image", "publisher")},
                    "importance": max(a["importance"], new["importance"]),
                    "related": [first, *(r for r in a.get("related") or [] if r["source_id"] != new["source_id"])]})
    return out


def _story_key(name: str) -> str:
    return " ".join(unicodedata.normalize("NFC", name).lower().replace("–", "-").replace("—", "-").split())


def open_stories(days: int = 14, limit: int = 40) -> list[str]:
    """Tên các dòng sự kiện gần đây (nhiều bài nhất trước) để Claude dùng lại cho thống nhất."""
    count: dict[str, int] = {}
    name: dict[str, str] = {}
    for a in _recent_day_articles(days):
        if a.get("story"):
            k = _story_key(a["story"])
            count[k] = count.get(k, 0) + 1
            name.setdefault(k, a["story"])
    return [name[k] for k in sorted(count, key=lambda k: -count[k])[:limit]]


STORIES_FILE = DATA_DIR / "stories.json"   # tạo lại mỗi lần build, KHÔNG lưu trong git


def build_stories(days: int = 30, min_items: int = 3, min_days: int = 2, max_items: int = 60) -> list[dict]:
    """Dòng thời gian: gom các bài cùng dòng sự kiện (trường `story`) trong N ngày, mới cập nhật trước."""
    groups: dict[str, list[dict]] = {}
    names: dict[str, dict[str, int]] = {}
    for path in sorted(ARTICLES_DIR.glob("*.json"), reverse=True)[:days]:
        for a in _read(path, []):
            if not a.get("story"):
                continue
            k = _story_key(a["story"])
            groups.setdefault(k, []).append(a)
            names.setdefault(k, {})
            names[k][a["story"]] = names[k].get(a["story"], 0) + 1
    stories = []
    for k, arts in groups.items():
        arts.sort(key=lambda a: a["published_at"])
        n_days = len({a["published_at"][:10] for a in arts})
        if len(arts) < min_items or n_days < min_days:
            continue
        stories.append({
            "id": k,
            "name": max(names[k], key=names[k].get),
            "count": len(arts),
            "days": n_days,
            "first": arts[0]["published_at"],
            "last": arts[-1]["published_at"],
            "focus": any(a.get("focus") for a in arts),
            "items": [{f: a.get(f) for f in ("id", "published_at", "title_vi", "summary_vi", "source_id", "publisher", "url",
                                             "importance", "focus")} for a in arts[-max_items:]],
        })
    stories.sort(key=lambda s: s["last"], reverse=True)
    _write(STORIES_FILE, stories)
    return stories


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
                rel.append({"source_id": it["source_id"], "url": it["url"], "title_orig": it["title_orig"],
                            **({"publisher": it["publisher"]} if it.get("publisher") else {})})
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


_NAME_RE = re.compile(r"[^\W\d_a-zà-ỹ][\w.&-]*(?: [^\W\d_a-zà-ỹ][\w.&-]*)*")


def _names(text: str) -> str:
    """Tên riêng trong tóm tắt (Petrolimex, Bộ Công Thương…) để tìm được tin mà tiêu đề không nhắc tới."""
    found = (m.group().rstrip(".") for m in _NAME_RE.finditer(text or ""))
    return " ".join(dict.fromkeys(x for x in found if len(x) > 1))


def search_index() -> dict[str, dict[str, list]]:
    """Mục lục tìm tin cũ: thứ Hai đầu tuần → ngày → [mã, tiêu đề, nguồn, tên báo, giờ đăng, chủ đề, từ khoá, tên riêng].

    Không kèm tóm tắt để nhẹ (khoảng 300 KB nén mỗi tuần); web chỉ tải từng tuần khi người dùng bấm tìm tin cũ.
    """
    weeks: dict[str, dict[str, list]] = {}
    for path in sorted(ARTICLES_DIR.glob("*.json"), reverse=True):
        d = date.fromisoformat(path.stem)
        monday = (d - timedelta(days=d.weekday())).isoformat()
        weeks.setdefault(monday, {})[path.stem] = [
            [a["id"], a["title_vi"], a["source_id"], a.get("publisher") or "", a["published_at"], a.get("category"),
             ", ".join(a.get("keywords") or []), _names(a.get("summary_vi"))] for a in _read(path, [])]
    return weeks


STATUS_FILE = DATA_DIR / "status.json"   # nhỏ, lưu trong git
LATEST_FILE = DATA_DIR / "latest.json"   # lớn, tạo lại mỗi lần build, KHÔNG lưu trong git


def build_latest(sources: list[dict], settings: dict, now: datetime, run_stats: dict,
                 source_status: dict | None = None) -> dict:
    """Ghi status.json (thông tin lần chạy) rồi tạo lại latest.json."""
    previous = _read(STATUS_FILE, {})
    _write(STATUS_FILE, {
        "updated_at": now.isoformat(),
        "run": run_stats,
        "source_status": source_status if source_status is not None else previous.get("source_status", {}),
    })
    return rebuild_latest(sources, settings)


def rebuild_latest(sources: list[dict], settings: dict) -> dict:
    """Tạo data/latest.json từ các file tin theo ngày + bản tin + status.json.

    Không gọi mạng, không gọi AI → chạy được ở bất kỳ đâu (build, deploy lại).
    """
    from .digest import latest_digests  # tránh import vòng
    from .market import market_for_site

    tz = ZoneInfo(settings["timezone"])
    status = _read(STATUS_FILE, {})
    days = sorted((p.stem for p in ARTICLES_DIR.glob("*.json")), reverse=True)
    recent = _recent_day_articles(settings["retention"]["latest_days"])
    recent.sort(key=lambda a: a["published_at"], reverse=True)
    fetched = [a.get("fetched_at") for a in recent if a.get("fetched_at")]

    latest = {
        "updated_at": status.get("updated_at") or (max(fetched) if fetched else None),
        "last_new_at": max(fetched) if fetched else None,
        "timezone": str(tz),
        "categories": CATEGORIES,
        "sources": {
            s["id"]: {k: s.get(k) for k in ("name", "country", "lang", "label") if s.get(k)} for s in sources
        },
        "days": days,
        "run": status.get("run", {}),
        "source_status": status.get("source_status", {}),
        "digests": latest_digests(),
        "focus": {k: v for k, v in (settings.get("focus") or {}).items() if k in ("id", "name", "icon")},
        "tts": {k: v for k, v in settings.get("tts", {}).items() if k in ("server", "voice")},
        "market": market_for_site(),
        # ảnh xem trước: web bỏ qua ảnh của các nguồn đã tắt, kể cả tin cũ
        "images": {
            "enabled": bool((settings.get("images") or {}).get("enabled")),
            "off": [s["id"] for s in sources if s.get("image") is False],
        },
        "stories": [{k: s[k] for k in ("id", "name", "count", "last", "focus")} for s in build_stories()],
        "articles": recent,
    }
    _write(LATEST_FILE, latest)
    return latest


def _hot_score(a: dict) -> float:
    """Giống hotScore trong web/app.js. Tuổi tin trừ đều cho mọi tin nên thứ tự không đổi theo giờ xem."""
    hours = datetime.fromisoformat(a["published_at"]).timestamp() / 3600
    return (a.get("importance") or 5) + 0.4 * min(len(a.get("related") or []), 4) + hours / 12


def first_load(latest: dict) -> dict:
    """Gói mở đầu (data/dau.json): như latest.json nhưng chỉ có các tin trang nhất có thể dùng tới,
    để web hiện ngay rồi mới tải ngầm latest.json.

    Số lượng tính từ viewHome trong web/app.js: 7 + 4 tin đầu trang (mỗi sự kiện tối đa 1 + 1), 6 tin focus
    (tối đa 3), mỗi chuyên mục 4 tin (tối đa 2), và không lặp tin đã dùng. Đổi số ở đó thì đổi ở đây.
    """
    arts = latest["articles"]
    hot = sorted(arts, key=_hot_score, reverse=True)

    def top(items: list[dict], n: int, per_story: int) -> list[str]:
        out, count = [], Counter()
        for a in items:
            if len(out) >= n:
                break
            story = _story_key(a["story"]) if a.get("story") else ""
            if story and count[story] >= per_story:
                continue
            count[story] += 1
            out.append(a["id"])
        return out

    keep = {a["id"] for a in hot[:6]} | set(top(hot, 40, 2)) | set(top([a for a in hot if a.get("focus")], 17, 5))
    for cat in latest["categories"]:
        keep |= set(top([a for a in hot if a.get("category") == cat], 21, 7))
    keep |= {a["id"] for a in sorted(arts, key=lambda a: a["published_at"], reverse=True)[:16]}
    return {**latest, "partial": True,
            "fetched": sorted(Counter(a.get("fetched_at") or "" for a in arts).items()),   # đếm tin mới từ lần ghé trước
            "articles": [a for a in arts if a["id"] in keep]}
