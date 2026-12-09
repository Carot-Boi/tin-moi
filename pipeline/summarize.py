"""Bước ⑤: Claude dịch + tóm tắt sang tiếng Việt."""
from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from .ai import AIError, AIProvider
from .config import CATEGORIES, load_prompt

log = logging.getLogger(__name__)

SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title_vi": {"type": "string"},
                    "summary_vi": {"type": "string"},
                    "category": {"type": "string", "enum": list(CATEGORIES)},
                    "keywords": {"type": "array", "items": {"type": "string"}},
                    "importance": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["id", "title_vi", "summary_vi", "category", "keywords", "importance"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def _posted(iso: str | None, tz: ZoneInfo) -> str:
    if not iso:
        return "không rõ"
    t = datetime.fromisoformat(iso).astimezone(tz)
    return f"{t.hour} giờ {t.minute:02d} ngày {t.day} tháng {t.month} năm {t.year} (giờ Việt Nam)"


def _format_items(items: list[dict], sources_by_id: dict, tz: ZoneInfo | None = None) -> str:
    tz = tz or ZoneInfo("Asia/Ho_Chi_Minh")
    blocks = []
    for it in items:
        src = sources_by_id[it["source_id"]]
        parts = [
            f"[id:{it['id']}] Nguồn: {src['name']} · Ngôn ngữ: {src['lang']} · Điểm gợi ý: {it.get('importance', 5)}",
            f"Đăng lúc: {_posted(it.get('published_at'), tz)}",
            f"Tiêu đề: {it['title_orig']}",
        ]
        if it.get("description"):
            parts.append(f"Mô tả: {it['description']}")
        if it.get("content"):
            parts.append(f"Nội dung: {it['content']}")
        blocks.append("\n".join(parts))
    return "\n\n---\n\n".join(blocks)


def _summarize_batch(batch, sources_by_id, ai, system, template, tz=None) -> dict[str, dict]:
    prompt = template.replace("{{ITEMS}}", _format_items(batch, sources_by_id, tz))
    result = ai.complete_json("summarize", system, prompt, SUMMARY_SCHEMA)
    return {r["id"]: r for r in result.get("items", []) if r.get("title_vi") and r.get("summary_vi")}


def summarize_items(items: list[dict], sources_by_id: dict, ai: AIProvider, settings: dict) -> list[dict]:
    system = load_prompt("system")
    template = load_prompt("summarize")
    size = settings["ai"]["summarize_batch_size"]
    tz = ZoneInfo(settings.get("timezone", "Asia/Ho_Chi_Minh"))
    done: list[dict] = []
    for start in range(0, len(items), size):
        batch = items[start : start + size]
        try:
            results = _summarize_batch(batch, sources_by_id, ai, system, template, tz)
        except AIError as e:
            log.warning("Tóm tắt lô %d lỗi (%s), thử lại 1 lần...", start // size + 1, e)
            try:
                results = _summarize_batch(batch, sources_by_id, ai, system, template, tz)
            except AIError as e2:
                log.error("Tóm tắt lô %d lỗi lần 2, bỏ qua: %s", start // size + 1, e2)
                continue
        for it in batch:
            r = results.get(it["id"])
            if not r:
                continue
            it["title_vi"] = r["title_vi"].strip()
            it["summary_vi"] = r["summary_vi"].strip()
            it["category"] = r["category"] if r["category"] in CATEGORIES else it.get("category", "khac")
            it["keywords"] = [k.strip() for k in r.get("keywords", []) if k.strip()][:5]
            it["importance"] = max(1, min(10, int(r.get("importance", it.get("importance", 5)))))
            done.append(it)
    log.info("Đã dịch/tóm tắt %d/%d tin", len(done), len(items))
    return done
