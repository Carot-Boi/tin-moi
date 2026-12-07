"""Bước ⑥: bản tin tổng hợp sáng/tối, viết để đọc thành tiếng.

Mỗi khung giờ (cấu hình `digest.slots`) chỉ tạo một bản tin mỗi ngày: lần chạy đầu tiên rơi vào
khung giờ đó sẽ tạo bản tin. Có thể ép tạo bằng `python -m pipeline.main --digest sang`.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .ai import AIError, AIProvider
from .config import ARTICLES_DIR, DATA_DIR, load_prompt

log = logging.getLogger(__name__)

DIGESTS_DIR = DATA_DIR / "digests"

DIGEST_SCHEMA = {
    "type": "object",
    "properties": {
        "intro": {"type": "string"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "article_id": {"type": "string"},
                    "headline": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["article_id", "headline", "text"],
                "additionalProperties": False,
            },
        },
        "outro": {"type": "string"},
    },
    "required": ["intro", "items", "outro"],
    "additionalProperties": False,
}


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


def make_digest(slot: dict, ai: AIProvider, sources_by_id: dict, settings: dict, now: datetime) -> dict | None:
    cfg = settings["digest"]
    tz = ZoneInfo(settings["timezone"])
    local = now.astimezone(tz)
    pool = sorted(_recent(now, cfg["lookback_hours"]), key=lambda a: _hot_score(a, now), reverse=True)
    pool = pool[: cfg["candidates"]]
    if len(pool) < cfg["min_items"]:
        log.info("Bản tin %s: chưa đủ tin (%d) → bỏ qua", slot["id"], len(pool))
        return None

    lines = []
    for a in pool:
        src = sources_by_id.get(a["source_id"], {}).get("name", a["source_id"])
        lines.append(f"[{a['id']}] ({src} · {a['category']} · điểm {a['importance']}) {a['title_vi']}\n{a['summary_vi']}")
    title = f"{slot['label']} {local.strftime('%d/%m/%Y')}"
    prompt = (
        load_prompt("digest")
        .replace("{{TITLE}}", slot["label"])
        .replace("{{DATE}}", local.strftime("%d/%m/%Y"))
        .replace("{{HOURS}}", str(cfg["lookback_hours"]))
        .replace("{{MIN}}", str(cfg["min_items"]))
        .replace("{{MAX}}", str(cfg["max_items"]))
        .replace("{{ITEMS}}", "\n\n".join(lines))
    )
    try:
        result = ai.complete_json("digest", load_prompt("system"), prompt, DIGEST_SCHEMA)
    except AIError as e:
        log.error("Tạo bản tin %s lỗi: %s", slot["id"], e)
        return None

    valid_ids = {a["id"] for a in pool}
    items = [it for it in result.get("items", []) if it.get("article_id") in valid_ids and it.get("text")]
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
        "outro": result.get("outro", "").strip(),
    }
    DIGESTS_DIR.mkdir(parents=True, exist_ok=True)
    from .store import _write  # tránh import vòng

    _write(DIGESTS_DIR / f"{digest['id']}.json", digest)
    log.info("⑥ Đã tạo %s (%d tin)", title, len(items))
    return digest


def latest_digests(limit: int = 4) -> list[dict]:
    files = sorted(DIGESTS_DIR.glob("*.json"), key=lambda p: p.stem, reverse=True)[:limit]
    return [json.loads(p.read_text(encoding="utf-8")) for p in files]


def prune_digests(keep_days: int, now: datetime) -> None:
    cutoff = (now - timedelta(days=keep_days)).date().isoformat()
    for p in DIGESTS_DIR.glob("*.json"):
        if p.stem[:10] < cutoff:
            p.unlink()
