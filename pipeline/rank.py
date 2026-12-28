"""Bước ④: Claude chấm điểm quan trọng + phân chủ đề, rồi chọn tin để tóm tắt.

Dùng định dạng trả lời gọn `số|điểm|chủ_đề|trùng` (mỗi tin một dòng) thay vì JSON:
nhanh hơn và tốn ít token hơn nhiều khi chấm hàng trăm tin.
`trùng` = số thứ tự của tin cùng sự kiện xuất hiện trước đó (0 = không trùng) → mỗi sự kiện
chỉ giữ một bài đại diện, các báo khác đưa cùng tin được ghi vào `related`.
"""
from __future__ import annotations

import logging
import re

from .ai import AIError, AIProvider
from .config import CATEGORIES, load_prompt

log = logging.getLogger(__name__)

_LINE_RE = re.compile(
    r"^\s*\[?(\d+)\]?\s*\|\s*(\d+)\s*\|\s*([a-z-]+)\s*(?:\|\s*(D?\d+)\s*)?(?:\|\s*([01])\s*)?$", re.MULTILINE | re.IGNORECASE
)


def _format_items(items: list[dict], sources_by_id: dict) -> str:
    lines = []
    for n, it in enumerate(items, 1):
        src = sources_by_id[it["source_id"]]
        line = f"[{n}] ({src['name']}, {src['lang']}) {it['title_orig']}"
        if it.get("description"):
            line += f" — {it['description'][:200]}"
        lines.append(line)
    return "\n".join(lines)


def parse_rank_lines(text: str) -> dict[int, tuple[int, str, int, int, bool]]:
    """Trả về {số: (điểm, chủ_đề, trùng_tin_mới, trùng_tin_đã_đăng, thuộc_chủ_đề_riêng)}; 0 = không trùng."""
    out: dict[int, tuple[int, str, int, int, bool]] = {}
    for m in _LINE_RE.finditer(text):
        n, score, cat = int(m.group(1)), int(m.group(2)), m.group(3).lower()
        raw = (m.group(4) or "0").upper()
        dup_new, dup_old = 0, 0
        if raw.startswith("D"):
            dup_old = int(raw[1:])
        else:
            dup_new = int(raw)
            if dup_new >= n:  # chỉ được trỏ về tin đứng trước
                dup_new = 0
        focus = m.group(5) == "1"
        out[n] = (max(1, min(10, score)), cat if cat in CATEGORIES else "khac", dup_new, dup_old, focus)
    return out


def _format_recent(recent: list[dict]) -> str:
    if not recent:
        return "(chưa có)"
    return "\n".join(f"[D{k}] {a['title_vi']}" for k, a in enumerate(recent, 1))


def rank_items(items: list[dict], sources_by_id: dict, ai: AIProvider, settings: dict,
               recent: list[dict] | None = None) -> list[dict]:
    """Gắn importance/category cho từng tin. Trả về các tin đã được chấm (lô lỗi bị bỏ qua).

    recent: các bài đã đăng gần đây (để phát hiện tin mới trùng sự kiện đã có).
    """
    recent = recent or []
    system = load_prompt("system")
    focus = settings.get("focus") or {}
    template = (
        load_prompt("rank")
        .replace("{{FOCUS_NAME}}", focus.get("name", "(không có)"))
        .replace("{{FOCUS_DESC}}", " ".join(focus.get("description", "(không có chủ đề riêng, luôn ghi 0)").split()))
    )
    size = settings["select"]["rank_batch_size"]
    ranked: list[dict] = []
    for start in range(0, len(items), size):
        batch = items[start : start + size]
        prompt = template.replace("{{RECENT}}", _format_recent(recent)).replace(
            "{{ITEMS}}", _format_items(batch, sources_by_id)
        )
        try:
            scores = parse_rank_lines(ai.complete_text("rank", system, prompt))
        except AIError as e:
            log.error("Chấm điểm lô %d lỗi: %s", start // size + 1, e)
            continue
        if not scores:
            log.error("Chấm điểm lô %d: không đọc được kết quả", start // size + 1)
            continue
        for n, it in enumerate(batch, 1):
            if n in scores:
                it["importance"], it["category"], dup_new, dup_old, it["focus"] = scores[n]
                it["dup_of"] = batch[dup_new - 1]["id"] if dup_new and dup_new in scores else None
                it["dup_existing"] = recent[dup_old - 1]["id"] if 0 < dup_old <= len(recent) else None
                ranked.append(it)
    log.info("Đã chấm điểm %d/%d tin", len(ranked), len(items))
    return ranked


def _group_events(ranked: list[dict]) -> list[list[dict]]:
    """Gom các tin trùng sự kiện (theo dup_of) thành nhóm."""
    by_id = {it["id"]: it for it in ranked}

    def root(it: dict) -> str:
        seen = set()
        while it.get("dup_of") in by_id and it["id"] not in seen:
            seen.add(it["id"])
            it = by_id[it["dup_of"]]
        return it["id"]

    groups: dict[str, list[dict]] = {}
    for it in ranked:
        groups.setdefault(root(it), []).append(it)
    return list(groups.values())


def enough_material(it: dict, sources_by_id: dict, settings: dict) -> bool:
    """Có gì để viết hơn là một dòng tiêu đề không: báo cho đọc nội dung, hoặc mô tả trong RSS đủ dài."""
    return (bool(sources_by_id.get(it["source_id"], {}).get("fulltext"))
            or len(it.get("description") or "") >= settings["select"].get("min_material_chars", 0))


def select_items(ranked: list[dict], sources_by_id: dict, settings: dict) -> tuple[list[dict], dict[str, list[dict]]]:
    """Chọn tin để tóm tắt: mỗi sự kiện 1 bài đại diện, ưu tiên điểm cao, giới hạn số bài mỗi nguồn.

    Trả về (các tin được chọn, {id bài đã đăng: [tin mới cùng sự kiện]}).
    """
    cfg = settings["select"]
    fcfg = settings.get("focus") or {}
    f_min = fcfg.get("min_importance", cfg["min_importance"])
    f_bonus = fcfg.get("bonus", 0)

    def weight(it):
        return sources_by_id[it["source_id"]].get("weight", 1.0)

    def rep_score(it):
        # bài đại diện: ưu tiên nguồn lấy được nội dung, có mô tả, trọng số cao, điểm cao
        src = sources_by_id[it["source_id"]]
        return (bool(src.get("fulltext")), bool(it.get("description")), weight(it), it["importance"])

    events, title_only = [], 0
    existing: dict[str, list[dict]] = {}
    for group in _group_events(ranked):
        old_id = next((it["dup_existing"] for it in group if it.get("dup_existing")), None)
        if old_id:  # sự kiện đã có bài đăng → chỉ bổ sung nguồn, không tóm tắt lại
            existing.setdefault(old_id, []).extend(group)
            continue
        importance = max(it["importance"] for it in group)
        focus = any(it.get("focus") for it in group)
        if importance < (min(f_min, cfg["min_importance"]) if focus else cfg["min_importance"]):
            continue
        if importance < cfg.get("title_only_min", 0) and not any(enough_material(it, sources_by_id, settings) for it in group):
            title_only += 1
            continue
        members = sorted(group, key=rep_score, reverse=True)
        events.append((importance, focus, members))

    # sự kiện nhiều báo cùng đưa được cộng điểm nhẹ; tin chủ đề riêng (xăng dầu) được cộng thêm
    events.sort(
        key=lambda e: (e[0] * weight(e[2][0]) + 0.3 * min(len(e[2]) - 1, 3) + (f_bonus if e[1] else 0),
                       e[2][0]["published_at"]),
        reverse=True,
    )

    chosen: list[dict] = []
    per_source: dict[str, int] = {}
    n_general, n_focus = 0, 0
    for importance, focus, members in events:
        # tin thường: tối đa max_items_per_run; tin chủ đề riêng: thêm tối đa focus.max_per_run (không chiếm chỗ tin thường)
        if focus and n_focus < fcfg.get("max_per_run", 0):
            cap = cfg["max_per_source"] * 2
        elif not focus and n_general < cfg["max_items_per_run"] and importance >= cfg["min_importance"]:
            cap = cfg["max_per_source"]
        else:
            continue
        rep = next((m for m in members if per_source.get(m["source_id"], 0) < cap), None)
        if rep is None:
            continue
        rep["importance"] = importance
        rep["focus"] = focus
        related, used_sources = [], {rep["source_id"]}
        for m in members:  # mỗi báo chỉ ghi một lần
            if m["source_id"] in used_sources:
                continue
            used_sources.add(m["source_id"])
            related.append({"source_id": m["source_id"], "url": m["url"], "title_orig": m["title_orig"],
                            **({"publisher": m["publisher"]} if m.get("publisher") else {})})
        rep["related"] = related[:6]
        chosen.append(rep)
        per_source[rep["source_id"]] = per_source.get(rep["source_id"], 0) + 1
        if focus:
            n_focus += 1
        else:
            n_general += 1
    dup_count = sum(len(m) - 1 for _, _, m in events)
    old_count = sum(len(v) for v in existing.values())
    log.info(
        "Chọn %d tin để dịch/tóm tắt (%d tin %s; %d sự kiện mới đạt ngưỡng, gộp %d tin trùng, %d tin trùng bài đã đăng, bỏ %d tin chỉ có tiêu đề)",
        len(chosen), n_focus, fcfg.get("name", "chủ đề riêng"), len(events), dup_count, old_count, title_only,
    )
    return chosen, existing
