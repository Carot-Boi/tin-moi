"""Chạy toàn bộ pipeline: lấy tin → lọc → chấm điểm → dịch/tóm tắt → lưu.

Cách chạy:
    python -m pipeline.main                  # dùng provider trong config/settings.yaml
    python -m pipeline.main --provider mock  # chạy thử, không gọi AI
    python -m pipeline.main --max-items 5    # giới hạn số tin tóm tắt (thử nghiệm)
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime, timezone

from . import digest as digest_mod
from . import images
from . import market
from . import podcast
from . import store
from .ai import AIError, get_provider
from .config import load_settings, load_sources
from .extract import extract_all
from .fetch import fetch_all
from .normalize import normalize
from .rank import rank_items, select_items
from .summarize import summarize_items

log = logging.getLogger("tinmoi")


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Pipeline tổng hợp tin tức Tin Mới")
    p.add_argument("--provider", choices=["claude_cli", "anthropic_api", "mock"], help="ghi đè ai.provider")
    p.add_argument("--max-items", type=int, help="ghi đè select.max_items_per_run")
    p.add_argument("--sources", help="chỉ chạy các nguồn này (id, cách nhau bằng dấu phẩy)")
    p.add_argument("--no-extract", action="store_true", help="không lấy nội dung bài")
    p.add_argument("--digest", choices=["auto", "sang", "toi", "tuan", "off"], default="auto",
                   help="bản tin tổng hợp: auto = theo khung giờ (mặc định), sang/toi/tuan = ép tạo, off = không tạo")
    p.add_argument("--podcast", choices=["auto", "on", "off"], default="auto",
                   help="podcast MP3: auto = theo cấu hình, nhưng tắt khi --provider mock (mặc định); on = luôn tạo; off = không tạo")
    return p.parse_args(argv)


def run(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("httpx", "trafilatura", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    t0 = time.time()
    settings = load_settings()
    if args.max_items is not None:
        settings["select"]["max_items_per_run"] = args.max_items
    if args.no_extract:
        settings["extract"]["enabled"] = False
    sources = load_sources()
    if args.sources:
        wanted = {s.strip() for s in args.sources.split(",")}
        sources = [s for s in sources if s["id"] in wanted]
    sources_by_id = {s["id"]: s for s in sources}
    now = datetime.now(timezone.utc)

    try:
        ai = get_provider(settings, args.provider)
    except AIError as e:
        log.error("%s", e)
        return 2
    log.info("Provider AI: %s · %d nguồn", ai.name, len(sources))

    # ① lấy tin
    log.info("① Đọc RSS...")
    raw, source_status = fetch_all(sources, settings)

    # ② lọc trùng / tin cũ
    seen = store.load_seen()
    fresh = normalize(raw, seen, settings, now)
    log.info("② %d tin thô → %d tin mới chưa xử lý", len(raw), len(fresh))

    stats = {"fetched": len(raw), "new": len(fresh), "ranked": 0, "selected": 0, "summarized": 0,
             "provider": ai.name, "source_errors": sum(1 for v in source_status.values() if v["error"])}
    ok = True
    summarized: list[dict] = []
    if fresh:
        # ④ chấm điểm (trước khi lấy nội dung để chỉ tải bài được chọn)
        log.info("④ Chấm điểm...")
        recent = store.recent_articles()
        ranked = rank_items(fresh, sources_by_id, ai, settings, recent)
        stats["ranked"] = len(ranked)
        if not ranked:
            ok = False
        selected, existing = select_items(ranked, sources_by_id, settings)
        stats["selected"] = len(selected)
        stats["merged_into_existing"] = store.add_related(existing)
        again = store.rewrites(existing, sources_by_id)   # bài trước đây mới có tiêu đề, nay viết được đầy đủ
        again_ids = {it["id"] for it in again}
        selected += again

        # ③ lấy nội dung chính cho các tin được chọn
        if selected:
            log.info("③ Lấy nội dung bài...")
            extract_all(selected, sources_by_id, settings)
            for it in selected:
                it["brief"] = not it.get("content") and len(it.get("description") or "") < settings["select"].get("min_material_chars", 0)
            # không đọc được bài nào: chỉ giữ tin rất nóng; bài viết lại mà vẫn không có nội dung thì để nguyên bài cũ
            selected = [it for it in selected if not it["brief"]
                        or (it["id"] not in again_ids and it["importance"] >= settings["select"].get("title_only_min", 0))]
            stats["rewritten"] = sum(it["id"] in again_ids for it in selected)

            # ⑤ dịch + tóm tắt
            log.info("⑤ Dịch & tóm tắt...")
            summarized = summarize_items(selected, sources_by_id, ai, settings)
            stats["summarized"] = len(summarized)
            if selected and not summarized:
                ok = False

        # Đánh dấu đã xử lý: tin đã tóm tắt + tin đã chấm nhưng không được chọn.
        # Tin được chọn mà tóm tắt lỗi sẽ được thử lại ở lần chạy sau.
        selected_ids = {it["id"] for it in selected}
        done_ids = {it["id"] for it in summarized}
        today = now.date().isoformat()
        for it in ranked:
            if it["id"] in done_ids or it["id"] not in selected_ids:
                seen[it["id"]] = today

    # ⑤b địa chỉ ảnh xem trước của bài gốc (không tải ảnh về)
    if summarized:
        try:
            used = {a["image"] for a in store.recent_articles(hours=72, limit=5000) if a.get("image")}
            found = images.find_images(summarized, sources_by_id, settings, used)
            for it in summarized:
                it.update(found.get(it["id"], {}))
            stats["images"] = len(found)
        except Exception as e:  # ảnh lỗi không được làm hỏng cả lần chạy
            log.error("Lấy ảnh lỗi: %s", e)

    # ⑦ lưu
    if summarized:
        store.save_articles(summarized, settings)

    # ⛽ bảng giá xăng dầu: giá dầu thô, tỷ giá (tải mạng) + giá bán lẻ Claude vừa đọc từ bài báo
    try:
        market.update_retail(summarized, sources_by_id, settings, now)
        market.update_market(settings, now)
    except Exception as e:  # bảng giá lỗi không được làm hỏng cả lần chạy
        log.error("Bảng giá xăng dầu lỗi: %s", e)

    # ⑥ bản tin tổng hợp (sáng/tối)
    if args.digest != "off":
        if args.digest == "auto":
            slot = digest_mod.due_slot(settings, now)
        else:
            slot = next((s for s in settings["digest"]["slots"] if s["id"] == args.digest), None)
        if slot:
            log.info("⑥ Viết %s...", slot["label"])
            made = digest_mod.make_digest(slot, ai, sources_by_id, settings, now)
            stats["digest"] = made["id"] if made else None
        # báo cáo tuần xăng dầu (Chủ nhật)
        if args.digest == "tuan" or (args.digest == "auto" and digest_mod.due_weekly(settings, now)):
            log.info("⑥ Viết báo cáo tuần...")
            made = digest_mod.make_weekly(ai, sources_by_id, settings, now)
            stats["weekly"] = made["id"] if made else None

    # ⑥b podcast MP3 cho bản tin (giọng neural)
    want_podcast = args.podcast == "on" or (args.podcast == "auto" and args.provider != "mock")
    if want_podcast and settings.get("podcast", {}).get("provider", "off") != "off":
        log.info("⑥b Podcast MP3...")
        try:
            stats["podcasts"] = podcast.make_podcasts(settings, now)
        except Exception as e:  # podcast lỗi không được làm hỏng cả lần chạy
            log.error("Podcast lỗi: %s", e)

    store.prune_archive(settings, now)
    digest_mod.prune_digests(settings["retention"]["archive_days"], now)
    store.save_seen(seen, settings, now)
    stats["duration_s"] = round(time.time() - t0, 1)
    latest = store.build_latest(load_sources(), settings, now, stats, source_status)
    log.info("⑦ Xong: %s · trang chủ có %d tin", stats, len(latest["articles"]))

    if not ok:
        log.error("Có bước AI thất bại hoàn toàn — kiểm tra xác thực/hạn mức Claude.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run())
