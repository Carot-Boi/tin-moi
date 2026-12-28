"""Danh sách thông báo cho điện thoại: data/thong-bao.json, tạo lại mỗi lần build. Worker push/ đọc và gửi mục chưa gửi.

Ba loại (topic): `gia` = kỳ giá xăng dầu mới, `nong` = tin rất nóng, `bantin` = bản tin có podcast.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def _short(name: str) -> str:
    for key, label in (("E5", "E5"), ("E10", "E10"), ("diesel", "Diesel")):
        if key.lower() in name.lower():
            return label
    return ""


def _signed(n: int) -> str:
    return f"{'+' if n > 0 else '−' if n < 0 else ''}{abs(n):,}".replace(",", ".")


def _cut(s: str, n: int = 160) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def build_events(latest: dict, settings: dict, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    cfg = settings.get("notify") or {}
    if not cfg.get("enabled"):
        return []
    tz = ZoneInfo(settings["timezone"])
    since = now - timedelta(hours=24)
    out = []

    r = (latest.get("market") or {}).get("retail")
    if r and (eff := datetime.fromisoformat(r["effective"]).astimezone(tz)) >= since:
        items = [(s, x) for x in r["items"] if (s := _short(x["name"]))]
        moves = [x["change"] for _, x in items]
        what = "giảm" if moves and max(moves) < 0 else "tăng" if moves and min(moves) > 0 else "có giá mới"
        out.append({"id": f"gia:{eff.date()}", "topic": "gia", "at": eff.isoformat(), "url": "/#/xang-dau",
                    "title": f"Giá xăng dầu {what} từ {eff:%H:%M} ngày {eff:%d/%m}",
                    "body": " · ".join(f"{s} {x['price']:,}".replace(",", ".") + f" ({_signed(x['change'])})" for s, x in items)})

    for a in latest.get("articles", []):
        at = datetime.fromisoformat(a["fetched_at"])
        if a.get("importance", 0) >= cfg["min_importance"] and at >= since:
            day = at.astimezone(tz).date()
            out.append({"id": f"nong:{a['id']}", "topic": "nong", "at": a["fetched_at"], "url": f"/#/tin/{a['id']}?d={day}",
                        "group": f"su-kien:{day}:{a['story']}" if a.get("story") else "",
                        "title": a["title_vi"], "body": _cut(a["summary_vi"])})

    for g in latest.get("digests", []):
        if g.get("audio") and datetime.fromisoformat(g["created_at"]) >= since:
            heads = [i["headline"] for i in g["items"][:3]]
            out.append({"id": f"bantin:{g['id']}", "topic": "bantin", "at": g["created_at"], "url": f"/#/nghe/{g['id']}",
                        "title": g["title"], "body": _cut("; ".join(heads))})
    out.sort(key=lambda e: e["at"])
    return out
