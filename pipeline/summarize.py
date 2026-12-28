"""Bước ⑤: Claude dịch + tóm tắt sang tiếng Việt."""
from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from .ai import AIError, AIProvider
from .config import CATEGORIES, load_prompt, source_name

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
                    "story": {"type": "string"},
                    "perspectives": {"type": "string"},
                    "gia_hieu_luc": {"type": "string"},
                    "gia_ban_le": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "mat_hang": {"type": "string"},
                                "gia": {"type": "integer"},
                                "thay_doi": {"type": "integer"},
                            },
                            "required": ["mat_hang", "gia", "thay_doi"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["id", "title_vi", "summary_vi", "category", "keywords", "importance",
                             "story", "perspectives", "gia_hieu_luc", "gia_ban_le"],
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
    weekday = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật")[t.weekday()]
    return f"{t.hour} giờ {t.minute:02d} {weekday} ngày {t.day} tháng {t.month} năm {t.year} (giờ Việt Nam)"


def multi_source(it: dict, sources_by_id: dict) -> bool:
    """Sự kiện có từ 3 báo trở lên, thuộc ít nhất 2 quốc gia → viết thêm "góc nhìn các bên"."""
    srcs = [it["source_id"]] + [r["source_id"] for r in it.get("related") or []]
    countries = {sources_by_id.get(s, {}).get("country") for s in srcs} - {None}
    return len(set(srcs)) >= 3 and len(countries) >= 2


def _length(it: dict) -> str:
    """Độ dài bài tóm tắt theo điểm và theo lượng nội dung đọc được (luôn ngắn hơn hẳn bài gốc)."""
    n = len(it.get("content") or "")
    if n >= 3000 and it.get("importance", 5) >= 7:
        return "3 đoạn, tổng cộng 7–9 câu, khoảng 200 từ"
    if n >= 1200:
        return "2 đoạn, tổng cộng 5–6 câu, khoảng 150 từ"
    return "1 đoạn, 3–4 câu" if n else "1 đoạn, 1–3 câu"


def _format_items(items: list[dict], sources_by_id: dict, tz: ZoneInfo | None = None) -> str:
    tz = tz or ZoneInfo("Asia/Ho_Chi_Minh")
    blocks = []
    for it in items:
        src = sources_by_id[it["source_id"]]
        tag = " · [ĐA NGUỒN]" if multi_source(it, sources_by_id) else ""
        parts = [
            f"[id:{it['id']}] Nguồn: {source_name(it, sources_by_id)} ({src.get('country', '?')}) · Ngôn ngữ: {src['lang']}"
            f" · Điểm gợi ý: {it.get('importance', 5)}{tag}",
            f"Đăng lúc: {_posted(it.get('published_at'), tz)}",
            f"Độ dài summary_vi: {_length(it)}",
            f"Tiêu đề: {it['title_orig']}",
        ]
        for r in it.get("related") or []:
            rs = sources_by_id.get(r["source_id"], {})
            parts.append(f"Cùng đưa tin: {source_name(r, sources_by_id)} ({rs.get('country', '?')}): {r.get('title_orig', '')}")
        if it.get("description"):
            parts.append(f"Mô tả: {it['description']}")
        if it.get("content"):
            by = f" (theo {source_name({'source_id': it['content_from']}, sources_by_id)})" if it.get("content_from") else ""
            parts.append(f"Nội dung{by}: {it['content']}")
        blocks.append("\n".join(parts))
    return "\n\n---\n\n".join(blocks)


def _summarize_batch(batch, sources_by_id, ai, system, template, tz=None) -> dict[str, dict]:
    prompt = template.replace("{{ITEMS}}", _format_items(batch, sources_by_id, tz))
    result = ai.complete_json("summarize", system, prompt, SUMMARY_SCHEMA)
    return {r["id"]: r for r in result.get("items", []) if r.get("title_vi") and r.get("summary_vi")}


def summarize_items(items: list[dict], sources_by_id: dict, ai: AIProvider, settings: dict) -> list[dict]:
    from .store import open_stories  # tránh import vòng

    system = load_prompt("system")
    stories = open_stories()
    template = load_prompt("summarize").replace(
        "{{STORIES}}", "\n".join(f"- {s}" for s in stories) or "(chưa có)")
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
            it["story"] = (r.get("story") or "").strip()[:80] or None
            persp = (r.get("perspectives") or "").strip()
            it["perspectives"] = persp if persp and multi_source(it, sources_by_id) else None
            if r.get("gia_ban_le"):  # giá bán lẻ trong nước mới công bố → bảng giá ⛽ (market.py)
                it["_retail"] = {"effective": r.get("gia_hieu_luc", ""), "items": r["gia_ban_le"]}
            done.append(it)
    log.info("Đã dịch/tóm tắt %d/%d tin", len(done), len(items))
    return done
