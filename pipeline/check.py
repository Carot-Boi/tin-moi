"""Tự kiểm tra web đang chạy: tin, giọng đọc, podcast, bảng giá, link chia sẻ. Có gì hỏng thì báo.

    python -m pipeline.check                 # chỉ in kết quả
    python -m pipeline.check --report FILE   # ghi thêm nội dung báo cáo (Markdown) ra file

Kiểm tra trên bản thật người đọc đang dùng, không tin vào dấu "thành công" của lượt chạy: tháng 12/2026 giọng đọc
mất cả tuần mà mọi lượt chạy vẫn xanh. Mã thoát 1 = có lỗi (workflow kiem-tra.yml mở Issue, GitHub gửi email). Ngưỡng nằm ở mục `check` trong settings.yaml.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from .config import load_settings


def _age_h(iso: str | None, now: datetime) -> float:
    return (now - datetime.fromisoformat(iso)).total_seconds() / 3600 if iso else float("inf")


def expected_digests(settings: dict, now: datetime) -> list[tuple[str, str]]:
    """Các bản tin đáng lẽ đã có vào lúc này: (mã, tên). Chờ `digest_grace_hours` giờ sau khi khung giờ bắt đầu."""
    cfg = settings["digest"]
    if not cfg.get("enabled", True):
        return []
    grace = timedelta(hours=settings["check"]["digest_grace_hours"])
    local = now.astimezone(ZoneInfo(settings["timezone"]))
    out = []
    for back in (0, 1):
        day = local.date() - timedelta(days=back)
        slots = [(s["id"], s["label"], s["hour_from"]) for s in cfg["slots"]]
        w = cfg.get("weekly") or {}
        if w.get("enabled") and day.weekday() == w["weekday"]:
            slots.append((w["id"], w["label"], w["hour_from"]))
        for sid, label, hour in slots:
            start = datetime(day.year, day.month, day.day, hour, tzinfo=local.tzinfo)
            if start + grace <= local < start + timedelta(hours=26):
                out.append((f"{day.isoformat()}-{sid}", f"{label} {day.strftime('%d/%m')}"))
    return out


def find_problems(latest: dict, voices: dict | None, settings: dict, now: datetime) -> tuple[list[str], list[str]]:
    """(lỗi, ghi chú tình trạng) từ latest.json của web và index.json của kho giọng đọc (None = không tải được)."""
    c = settings["check"]
    bad, ok = [], []

    age = _age_h(latest.get("updated_at"), now)
    (bad if age > c["max_update_hours"] else ok).append(f"Lần cập nhật gần nhất: {age:.1f} giờ trước")
    new = _age_h(latest.get("last_new_at"), now)
    if new > c["max_new_article_hours"]:
        bad.append(f"Đã {new:.0f} giờ không có tin mới nào (có thể hết hạn mức hoặc hết hạn khoá Claude)")

    status = latest.get("source_status") or {}
    dead = [k for k, v in status.items() if v.get("error")]
    names = ", ".join((latest.get("sources", {}).get(k) or {}).get("name", k) for k in dead)
    if status and len(dead) / len(status) > c["max_source_error_ratio"]:
        bad.append(f"{len(dead)}/{len(status)} nguồn báo lỗi: {names}")
    else:
        ok.append(f"Nguồn báo hoạt động: {len(status) - len(dead)}/{len(status)}" + (f" (lỗi: {names})" if dead else ""))

    if (latest.get("tts") or {}).get("server"):
        # tin mới cần thời gian để đọc sẵn → chỉ xét tin đã lên web đủ lâu
        due = [a["id"] for a in latest.get("articles", []) if _age_h(a.get("fetched_at"), now) > c["voice_grace_hours"]]
        if voices is None:
            bad.append("Không tải được danh sách giọng đọc của kho tin-moi-giong")
        elif due:
            have = sum(i in voices for i in due)
            line = f"Giọng đọc: {have}/{len(due)} tin đã có file"
            (bad if have / len(due) < c["min_voice_ratio"] else ok).append(line)

    by_id = {g["id"]: g for g in latest.get("digests", [])}
    for gid, name in expected_digests(settings, now):
        g = by_id.get(gid)
        if not g:
            bad.append(f"Chưa có {name}")
        elif settings.get("podcast", {}).get("provider", "off") != "off" and not g.get("audio"):
            bad.append(f"{name} có chữ nhưng thiếu podcast")
        else:
            ok.append(f"{name}: đủ")

    m = latest.get("market") or {}
    if (settings.get("market") or {}).get("enabled", True):
        for what, day, limit in (("Giá dầu Brent", ((m.get("crude") or {}).get("brent") or {}).get("date"), c["max_crude_days"]),
                                 ("Giá bán lẻ trong nước", ((m.get("retail") or {}).get("effective") or "")[:10], c["max_retail_days"])):
            days = (now.date() - datetime.fromisoformat(day).date()).days if day else 999
            (bad if days > limit else ok).append(f"{what}: số liệu ngày {day}" if day else f"{what}: chưa có số liệu")
    return bad, ok


def _get(client: httpx.Client, url: str, tries: int = 3) -> httpx.Response | None:
    for i in range(tries):
        try:
            r = client.get(url)
            if r.status_code == 200:
                return r
        except httpx.HTTPError:
            pass
        if i < tries - 1:
            time.sleep(5 * (i + 1))
    return None


def check_site(settings: dict, now: datetime) -> tuple[list[str], list[str]]:
    site = settings["site_url"].rstrip("/")
    with httpx.Client(timeout=40, follow_redirects=True) as client:
        home, r = _get(client, site + "/"), _get(client, f"{site}/data/latest.json")
        if not home or "app.js" not in home.text:
            return [f"Không mở được trang {site}"], []
        try:
            latest = r.json()
        except (AttributeError, ValueError):
            return ["Không đọc được dữ liệu tin (data/latest.json)"], []
        server = (latest.get("tts") or {}).get("server")
        voices = None
        if server and (v := _get(client, f"{server.rstrip('/')}/index.json")):
            voices = v.json().get("items", {})
        bad, ok = find_problems(latest, voices, settings, now)

        arts = latest.get("articles") or []
        if arts:
            a = arts[0]
            day = datetime.fromisoformat(a["fetched_at"]).astimezone(ZoneInfo(settings["timezone"])).date()
            page = _get(client, f"{site}/tin/{day}/{a['id']}")
            good = page is not None and 'property="og:title"' in page.text and a["id"] in page.text
            (ok if good else bad).append("Link chia sẻ: " + ("mở được" if good else "không mở được"))
            # file âm thanh có thật, không chỉ có tên trong danh sách
            sample = [f"{server.rstrip('/')}/a/{x['id']}.mp3" for x in arts if voices and x["id"] in voices][:1]
            sample += [f"{site}/{g['audio']['file']}" for g in latest.get("digests", [])[:1] if g.get("audio")]
            for url in sample:
                try:
                    h = client.head(url)
                    fine = h.status_code == 200 and h.headers.get("content-type", "").startswith("audio")
                except httpx.HTTPError:
                    fine = False
                if not fine:
                    bad.append(f"File âm thanh không mở được: {url}")
    return bad, ok


def report(bad: list[str], ok: list[str], when: str) -> str:
    out = [f"Kiểm tra lúc {when} (giờ Việt Nam).", ""]
    if bad:
        out += ["**Đang hỏng:**", *[f"- ❌ {x}" for x in bad], ""]
    out += ["**Đang tốt:**", *[f"- ✅ {x}" for x in ok]]
    if bad:
        out += ["", "Mở Claude Code trong thư mục dự án và nhắn: *web báo lỗi, xem giúp tôi*. Mục này tự đóng khi web chạy tốt lại."]
    return "\n".join(out)


def main() -> int:
    p = argparse.ArgumentParser(description="Tự kiểm tra web Tin Mới")
    p.add_argument("--report", help="ghi báo cáo ra file")
    p.add_argument("--thu", action="store_true", help="giả một lỗi để thử đường báo lỗi")
    args = p.parse_args()
    settings = load_settings()
    now = datetime.now(timezone.utc)
    bad, ok = check_site(settings, now)
    if args.thu:
        bad = ["Đây là tin thử, web không hỏng gì", *bad]
    text = report(bad, ok, now.astimezone(ZoneInfo(settings["timezone"])).strftime("%H:%M %d/%m/%Y"))
    print(text)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
