"""Bước ⑧: gom web/ + data/ thành thư mục dist/ để deploy lên Cloudflare Pages.

    python -m pipeline.build
    python -m http.server -d dist 8000   # xem thử tại http://localhost:8000
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone

from . import notify, podcast, store
from .config import ARTICLES_DIR, DATA_DIR, DIST_DIR, WEB_DIR, load_settings, load_sources


def build() -> None:
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    shutil.copytree(WEB_DIR, DIST_DIR)
    (DIST_DIR / "data" / "articles").mkdir(parents=True)
    # latest.json không lưu trong git → luôn tạo lại từ dữ liệu theo ngày
    latest = store.rebuild_latest(load_sources(), load_settings())
    shutil.copy2(DATA_DIR / "latest.json", DIST_DIR / "data" / "latest.json")
    (DIST_DIR / "data" / "dau.json").write_text(   # gói nhẹ để trang nhất hiện ngay
        json.dumps(store.first_load(latest), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    shutil.copy2(DATA_DIR / "stories.json", DIST_DIR / "data" / "stories.json")  # dòng thời gian (tạo cùng latest)
    for p in ARTICLES_DIR.glob("*.json"):
        shutil.copy2(p, DIST_DIR / "data" / "articles" / p.name)

    # thông báo về điện thoại: Worker tin-moi-thong-bao đọc file này
    (DIST_DIR / "data" / "thong-bao.json").write_text(
        json.dumps(notify.build_events(latest, load_settings()), ensure_ascii=False), encoding="utf-8")

    # mục lục tìm tin cũ, mỗi tuần một file
    (DIST_DIR / "data" / "tim").mkdir()
    for week, days in store.search_index().items():
        (DIST_DIR / "data" / "tim" / f"{week}.json").write_text(
            json.dumps(days, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # podcast MP3 (không có trong git → tải lại từ web nếu máy chưa có)
    settings = load_settings()
    keep = settings.get("podcast", {}).get("keep_digests", 6)
    podcast.fetch_existing(settings.get("site_url", ""), keep)
    audio = podcast.audio_files_for_site(keep)
    if audio:
        (DIST_DIR / "audio").mkdir()
        for p in audio:
            shutil.copy2(p, DIST_DIR / "audio" / p.name)

    # đổi tên cache của service worker mỗi lần build để điện thoại nhận bản mới
    sw = DIST_DIR / "sw.js"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    sw.write_text(sw.read_text(encoding="utf-8").replace("__BUILD__", stamp), encoding="utf-8")
    print(f"Đã build vào {DIST_DIR} (phiên bản {stamp}, {len(audio)} podcast)")


if __name__ == "__main__":
    build()
