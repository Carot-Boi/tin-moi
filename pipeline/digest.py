"""Bước ⑥: bản tin tổng hợp sáng/tối, viết để đọc thành tiếng.

Mỗi khung giờ (cấu hình `digest.slots`) chỉ tạo một bản tin mỗi ngày: lần chạy đầu tiên rơi vào
khung giờ đó sẽ tạo bản tin. Có thể ép tạo bằng `python -m pipeline.main --digest sang`.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .ai import AIError, AIProvider
from .config import ARTICLES_DIR, DATA_DIR, load_prompt

log = logging.getLogger(__name__)

DIGESTS_DIR = DATA_DIR / "digests"

_ITEM = {
    "type": "object",
    "properties": {
        "article_id": {"type": "string"},
        "headline": {"type": "string"},
        "text": {"type": "string"},
    },
    "required": ["article_id", "headline", "text"],
    "additionalProperties": False,
}

DIGEST_SCHEMA = {
    "type": "object",
    "properties": {
        "intro": {"type": "string"},
        "items": {"type": "array", "items": _ITEM},
        "focus_items": {"type": "array", "items": _ITEM},
        "outro": {"type": "string"},
    },
    "required": ["intro", "items", "focus_items", "outro"],
    "additionalProperties": False,
}

_PICK_RE = re.compile(r"^\s*([HX])\s*\|\s*([0-9a-f]{16})\s*$", re.MULTILINE | re.IGNORECASE)


def _hot_score(a: dict, now: datetime) -> float:
    age_h = (now - datetime.fromisoformat(a["published_at"])).total_seconds() / 3600
    return a.get("importance", 5) + 0.4 * min(len(a.get("related") or []), 4) - age_h / 12


def _recent(now: datetime, hours: int) -> list[dict]:
    cutoff = (now - timedelta(hours=hours)).isoformat()
    out = []
    for p in sorted(ARTICLES_DIR.glob("*.json"), reverse=True)[:3]:
        out.extend(a for a in json.loads(p.read_text(encoding="utf-8")) if a.get("fetched_at", "") >= cutoff)
    return out


def due_slot(settings: dict, now: datetime) -> dict | None:
    """Khung giờ bản tin đang đến hạn mà chưa có bản tin hôm nay."""
    cfg = settings.get("digest", {})
    if not cfg.get("enabled"):
        return None
    local = now.astimezone(ZoneInfo(settings["timezone"]))
    for slot in cfg.get("slots", []):
        if slot["hour_from"] <= local.hour < slot["hour_to"]:
            if not (DIGESTS_DIR / f"{local.date().isoformat()}-{slot['id']}.json").exists():
                return slot
    return None


def parse_picks(text: str, hot_ids: set[str], focus_ids: set[str], max_hot: int, max_focus: int) -> tuple[list[str], list[str]]:
    """Đọc các dòng `H|mã` / `X|mã`; bỏ mã lạ, mã trùng; giới hạn số lượng."""
    hot, focus, seen = [], [], set()
    for m in _PICK_RE.finditer(text):
        kind, aid = m.group(1).upper(), m.group(2).lower()
        if aid in seen:
            continue
        if kind == "H" and aid in hot_ids and len(hot) < max_hot:
            hot.append(aid)
        elif kind == "X" and aid in focus_ids and len(focus) < max_focus:
            focus.append(aid)
        else:
            continue
        seen.add(aid)
    return hot, focus


def _brief(a: dict, sources_by_id: dict) -> str:
    src = sources_by_id.get(a["source_id"], {}).get("name", a["source_id"])
    n_rel = len(a.get("related") or [])
    also = f" · {n_rel} báo khác cùng đưa" if n_rel else ""
    return f"[{a['id']}] ({src} · {a['category']} · điểm {a['importance']}{also}) {a['title_vi']}\n{a['summary_vi']}"


def _material(picked: list[dict], sources_by_id: dict, settings: dict) -> None:
    """Lấy lại nội dung bài gốc (chỉ dùng tạm để viết bản tin, không lưu) để mỗi tin đủ chi tiết.

    Bài từ nguồn không cho lấy nội dung (Google News...) thì thử bài của báo khác cùng đưa tin.
    """
    from .extract import extract_all  # tránh nạp trafilatura khi không cần

    probes = []
    for a in picked:
        urls = [(a["source_id"], a["url"])] + [(r["source_id"], r["url"]) for r in a.get("related") or []]
        for sid, url in urls:
            if sources_by_id.get(sid, {}).get("fulltext"):
                probes.append({"_for": a["id"], "source_id": sid, "url": url})
                break
    big = dict(settings, extract=dict(settings["extract"], enabled=True, max_chars=settings["digest"].get("material_chars", 3500)))
    extract_all(probes, sources_by_id, big)
    got = {p["_for"]: p["content"] for p in probes if p.get("content")}
    for a in picked:
        a["_content"] = got.get(a["id"], "")


def _write_block(a: dict, sources_by_id: dict, tz: ZoneInfo) -> str:
    src = sources_by_id.get(a["source_id"], {}).get("name", a["source_id"])
    when = datetime.fromisoformat(a["published_at"]).astimezone(tz)
    others = [sources_by_id.get(r["source_id"], {}).get("name", r["source_id"]) for r in a.get("related") or []]
    lines = [
        f"[{a['id']}] {a['title_vi']}",
        f"Nguồn: {src} · đăng {when.hour} giờ {when.minute:02d} ngày {when.day} tháng {when.month}"
        + (f" · cùng đưa tin: {', '.join(others)}" if others else ""),
        f"Tóm tắt: {a['summary_vi']}",
    ]
    if a.get("_content"):
        lines.append(f"Trích nội dung bài gốc: {a['_content']}")
    return "\n".join(lines)


def make_digest(slot: dict, ai: AIProvider, sources_by_id: dict, settings: dict, now: datetime) -> dict | None:
    cfg = settings["digest"]
    fcfg = settings.get("focus") or {}
    focus_max = fcfg.get("digest_items", 0)
    tz = ZoneInfo(settings["timezone"])
    local = now.astimezone(tz)
    recent = _recent(now, cfg["lookback_hours"])
    pool = sorted(recent, key=lambda a: _hot_score(a, now), reverse=True)[: cfg["candidates"]]
    if len(pool) < cfg["min_items"]:
        log.info("Bản tin %s: chưa đủ tin (%d) → bỏ qua", slot["id"], len(pool))
        return None
    focus_pool = sorted((a for a in recent if a.get("focus")), key=lambda a: _hot_score(a, now), reverse=True)[:15]
    by_id = {a["id"]: a for a in pool + focus_pool}
    title = f"{slot['label']} {local.strftime('%d/%m/%Y')}"
    date_vi = f"ngày {local.day} tháng {local.month} năm {local.year}"
    focus_name = fcfg.get("name", "Chủ đề riêng")
    system = load_prompt("system")

    def fill(t: str) -> str:
        return (t.replace("{{TITLE}}", slot["label"]).replace("{{DATE}}", date_vi)
                .replace("{{HOURS}}", str(cfg["lookback_hours"])).replace("{{MIN}}", str(cfg["min_items"]))
                .replace("{{MAX}}", str(cfg["max_items"])).replace("{{FOCUS_MAX}}", str(focus_max))
                .replace("{{FOCUS_NAME_UPPER}}", focus_name.upper()).replace("{{FOCUS_NAME}}", focus_name))

    # 1) Claude chọn 5–10 tin nóng (+ tối đa N tin xăng dầu) tuỳ tình hình trong ngày
    pick_prompt = fill(load_prompt("digest_pick")).replace(
        "{{ITEMS}}", "\n\n".join(_brief(a, sources_by_id) for a in pool)
    ).replace("{{FOCUS_ITEMS}}", "\n\n".join(_brief(a, sources_by_id) for a in focus_pool) or "(không có)")
    try:
        hot, focus = parse_picks(ai.complete_text("digest", system, pick_prompt), {a["id"] for a in pool},
                                 {a["id"] for a in focus_pool}, cfg["max_items"], focus_max)
    except AIError as e:
        log.error("Chọn tin cho bản tin %s lỗi: %s", slot["id"], e)
        return None
    if len(hot) < min(cfg["min_items"], len(pool)):
        log.warning("Bản tin %s: Claude chọn %d tin, bổ sung theo độ nóng", slot["id"], len(hot))
        hot += [a["id"] for a in pool if a["id"] not in hot and a["id"] not in focus][: cfg["min_items"] - len(hot)]

    # 2) đọc lại bài gốc để viết đủ chi tiết, 3) viết bản tin
    picked = [by_id[i] for i in hot + focus]
    _material(picked, sources_by_id, settings)
    blocks = "TIN NÓNG:\n\n" + "\n\n".join(_write_block(by_id[i], sources_by_id, tz) for i in hot)
    if focus:
        blocks += f"\n\n{focus_name.upper()}:\n\n" + "\n\n".join(_write_block(by_id[i], sources_by_id, tz) for i in focus)
    try:
        result = ai.complete_json("digest", system, fill(load_prompt("digest")).replace("{{ITEMS}}", blocks), DIGEST_SCHEMA)
    except AIError as e:
        log.error("Tạo bản tin %s lỗi: %s", slot["id"], e)
        return None
    for a in picked:
        a.pop("_content", None)

    def clean(lst, allowed):
        return [it for it in lst or [] if it.get("article_id") in allowed and it.get("text")]

    items, focus_items = clean(result.get("items"), set(hot)), clean(result.get("focus_items"), set(focus))
    if not items:
        log.error("Bản tin %s: kết quả rỗng", slot["id"])
        return None
    digest = {
        "id": f"{local.date().isoformat()}-{slot['id']}",
        "slot": slot["id"],
        "title": title,
        "created_at": now.isoformat(),
        "intro": result.get("intro", "").strip(),
        "items": items,
        "focus_title": f"Góc {focus_name.lower()}" if focus_items else "",
        "focus_items": focus_items,
        "outro": result.get("outro", "").strip(),
    }
    DIGESTS_DIR.mkdir(parents=True, exist_ok=True)
    from .store import _write  # tránh import vòng

    _write(DIGESTS_DIR / f"{digest['id']}.json", digest)
    words = sum(len(it["text"].split()) for it in items + focus_items)
    log.info("⑥ Đã tạo %s (%d tin nóng + %d tin %s, %d chữ)", title, len(items), len(focus_items), focus_name, words)
    return digest


WEEKLY_SECTIONS = [f"w{i}" for i in range(1, 9)]


def due_weekly(settings: dict, now: datetime) -> bool:
    """Đến giờ viết báo cáo tuần (mặc định Chủ nhật 17–23 giờ) mà tuần này chưa có."""
    w = (settings.get("digest") or {}).get("weekly") or {}
    if not w.get("enabled"):
        return False
    local = now.astimezone(ZoneInfo(settings["timezone"]))
    if local.weekday() != w.get("weekday", 6) or not (w.get("hour_from", 17) <= local.hour < w.get("hour_to", 23)):
        return False
    return not (DIGESTS_DIR / f"{local.date().isoformat()}-{w.get('id', 'tuan')}.json").exists()


def _week_articles(now: datetime, days: int) -> list[dict]:
    cutoff = (now - timedelta(days=days)).isoformat()
    out = []
    for p in sorted(ARTICLES_DIR.glob("*.json"), reverse=True)[: days + 1]:
        out.extend(a for a in json.loads(p.read_text(encoding="utf-8")) if a.get("published_at", "") >= cutoff)
    return out


def make_weekly(ai: AIProvider, sources_by_id: dict, settings: dict, now: datetime) -> dict | None:
    """Báo cáo tuần của mục theo dõi riêng (xăng dầu): tổng kết giá, sự kiện chính, tuần tới cần để ý."""
    from .market import market_for_site, week_text

    w = settings["digest"].get("weekly") or {}
    fcfg = settings.get("focus") or {}
    focus_name = fcfg.get("name", "Chủ đề riêng")
    tz = ZoneInfo(settings["timezone"])
    local = now.astimezone(tz)
    days = w.get("days", 7)
    arts = [a for a in _week_articles(now, days) if a.get("focus")]
    arts.sort(key=lambda a: (a.get("importance", 0), a["published_at"]), reverse=True)
    arts = arts[: w.get("candidates", 30)]
    if len(arts) < w.get("min_articles", 3):
        log.info("Báo cáo tuần: chỉ có %d tin %s → bỏ qua", len(arts), focus_name)
        return None
    arts.sort(key=lambda a: a["published_at"])
    start = (local - timedelta(days=days - 1)).date()
    date_vi = f"ngày {local.day} tháng {local.month} năm {local.year}"
    period = f"từ ngày {start.day} tháng {start.month} đến ngày {local.day} tháng {local.month} năm {local.year}"
    blocks = []
    for a in arts:
        src = sources_by_id.get(a["source_id"], {}).get("name", a["source_id"])
        t = datetime.fromisoformat(a["published_at"]).astimezone(tz)
        blocks.append(f"- [{t.day}/{t.month}] ({src}) {a['title_vi']}: {a['summary_vi']}")
    prompt = (load_prompt("weekly").replace("{{FOCUS_NAME_UPPER}}", focus_name.upper()).replace("{{FOCUS_NAME}}", focus_name).replace("{{DATE}}", date_vi)
              .replace("{{PERIOD}}", period).replace("{{MARKET}}", week_text(market_for_site(), start, local.date()))
              .replace("{{ITEMS}}", "\n".join(blocks)))
    try:
        result = ai.complete_json("digest", load_prompt("system"), prompt, DIGEST_SCHEMA)
    except AIError as e:
        log.error("Báo cáo tuần lỗi: %s", e)
        return None
    items = [it for it in result.get("items") or [] if it.get("article_id") in WEEKLY_SECTIONS and it.get("text")]
    if len(items) < 2:
        log.error("Báo cáo tuần: kết quả rỗng")
        return None
    digest = {
        "id": f"{local.date().isoformat()}-{w.get('id', 'tuan')}",
        "slot": w.get("id", "tuan"),
        "kind": "weekly",
        "title": f"{w.get('label', 'Báo cáo tuần')} {start.strftime('%d/%m')}–{local.strftime('%d/%m/%Y')}",
        "created_at": now.isoformat(),
        "intro": result.get("intro", "").strip(),
        "items": items,
        "focus_title": "",
        "focus_items": [],
        "outro": result.get("outro", "").strip(),
        "articles": len(arts),
    }
    DIGESTS_DIR.mkdir(parents=True, exist_ok=True)
    from .store import _write  # tránh import vòng

    _write(DIGESTS_DIR / f"{digest['id']}.json", digest)
    log.info("⑥ Đã tạo %s (%d phần, từ %d tin, %d chữ)", digest["title"], len(items), len(arts),
             sum(len(it["text"].split()) for it in items))
    return digest


def active_digest_paths(limit: int, folder=None) -> list:
    """N bản tin sáng/tối gần nhất + báo cáo tuần gần nhất (nếu trong 7 ngày), mới trước."""
    files = sorted((folder or DIGESTS_DIR).glob("*.json"), key=lambda p: p.stem, reverse=True)
    daily = [p for p in files if not p.stem.endswith("-tuan")][:limit]
    weekly = [p for p in files if p.stem.endswith("-tuan")][:1]
    if weekly:
        newest = daily[0].stem[:10] if daily else weekly[0].stem[:10]
        if (datetime.fromisoformat(newest) - datetime.fromisoformat(weekly[0].stem[:10])).days <= 7:
            daily.append(weekly[0])
    return sorted(daily, key=lambda p: p.stem, reverse=True)


def latest_digests(limit: int = 4) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in active_digest_paths(limit)]


def prune_digests(keep_days: int, now: datetime) -> None:
    cutoff = (now - timedelta(days=keep_days)).date().isoformat()
    for p in DIGESTS_DIR.glob("*.json"):
        if p.stem[:10] < cutoff:
            p.unlink()
