"""Bảng giá xăng dầu cho mục ⛽: giá dầu thô thế giới, tỷ giá USD, giá bán lẻ trong nước, kỳ điều hành tới.

- Dầu thô Brent/WTI: FRED (Ngân hàng Dự trữ Liên bang St. Louis, số liệu giao ngay của EIA Mỹ).
  Tải file CSV công khai, không cần khoá. Số liệu chậm khoảng 1–3 ngày.
- Tỷ giá USD: bảng tỷ giá công khai (XML) của Vietcombank.
- Giá bán lẻ trong nước: Claude đọc từ chính các bài báo về kỳ điều chỉnh giá khi tóm tắt tin
  (trường `gia_ban_le`, xem summarize.py). Trang Petrolimex mã hoá bảng giá nên không lấy trực tiếp.
- Kỳ điều hành tới: theo Nghị định 80/2023, giá điều chỉnh vào thứ Năm hằng tuần (ghi "dự kiến").

Mọi bước đều "lỗi thì giữ số cũ": mất mạng không làm hỏng lần chạy.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from .config import DATA_DIR

log = logging.getLogger(__name__)

MARKET_FILE = DATA_DIR / "market.json"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}"

# Giá bán lẻ hợp lý (đồng/lít hoặc đồng/kg); ngoài khoảng này coi là đọc sai
PRICE_MIN, PRICE_MAX = 5_000, 80_000


def _read() -> dict:
    if MARKET_FILE.exists():
        return json.loads(MARKET_FILE.read_text(encoding="utf-8"))
    return {}


def _save(data: dict) -> None:
    from .store import _write  # tránh import vòng

    _write(MARKET_FILE, data)


# ── Dầu thô ──
def parse_fred_csv(text: str) -> list[tuple[str, float]]:
    """CSV của FRED: dòng đầu là tiêu đề, ngày không giao dịch ghi '.' hoặc để trống."""
    out = []
    rows = csv.reader(io.StringIO(text))
    next(rows, None)
    for row in rows:
        if len(row) < 2:
            continue
        try:
            out.append((row[0], round(float(row[1]), 2)))
        except ValueError:
            continue
    return out


def crude_summary(name: str, series: list[tuple[str, float]], keep: int = 30) -> dict | None:
    if len(series) < 2:
        return None
    (d1, v1), (d0, v0) = series[-1], series[-2]
    week = next((v for d, v in reversed(series) if d <= (date.fromisoformat(d1) - timedelta(days=7)).isoformat()), None)
    return {
        "name": name,
        "unit": "USD/thùng",
        "date": d1,
        "value": v1,
        "prev_date": d0,
        "change": round(v1 - v0, 2),
        "change_pct": round((v1 - v0) / v0 * 100, 2) if v0 else None,
        "week_change_pct": round((v1 - week) / week * 100, 2) if week else None,
        "series": [[d, v] for d, v in series[-keep:]],
    }


def fetch_crude(client: httpx.Client, cfg: dict, today: date) -> dict:
    out = {}
    start = (today - timedelta(days=cfg.get("history_days", 60))).isoformat()
    for key, (series_id, name) in {"brent": (cfg.get("brent", "DCOILBRENTEU"), "Brent"),
                                    "wti": (cfg.get("wti", "DCOILWTICO"), "WTI")}.items():
        for attempt in (1, 2):
            try:
                r = client.get(FRED_CSV.format(series=series_id, start=start))
                r.raise_for_status()
                s = crude_summary(name, parse_fred_csv(r.text))
                if s:
                    out[key] = s
                break
            except (httpx.HTTPError, ValueError) as e:
                if attempt == 2:
                    log.warning("Giá dầu %s: không tải được (%s)", name, e)
    return out


# ── Tỷ giá ──
_EXRATE_RE = re.compile(r'<Exrate\s+CurrencyCode="USD"[^>]*?Buy="([\d.,-]+)"[^>]*?Transfer="([\d.,-]+)"[^>]*?Sell="([\d.,-]+)"')
_DATETIME_RE = re.compile(r"<DateTime>([^<]+)</DateTime>")


def _num(s: str) -> float | None:
    s = s.replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def parse_vcb_xml(text: str) -> dict | None:
    m = _EXRATE_RE.search(text)
    if not m:
        return None
    buy, transfer, sell = (_num(x) for x in m.groups())
    if not sell:
        return None
    t = _DATETIME_RE.search(text)
    return {"buy": buy, "transfer": transfer, "sell": sell, "as_of": t.group(1).strip() if t else None}


def fetch_fx(client: httpx.Client, cfg: dict) -> dict | None:
    url = cfg.get("vcb_url")
    if not url:
        return None
    try:
        r = client.get(url)
        r.raise_for_status()
        return parse_vcb_xml(r.text)
    except httpx.HTTPError as e:
        log.warning("Tỷ giá: không tải được (%s)", e)
        return None


# ── Giá bán lẻ (Claude đọc từ bài báo) ──
def clean_retail(raw_items: list[dict]) -> list[dict]:
    items = []
    for x in raw_items or []:
        name = str(x.get("mat_hang", "")).strip()
        try:
            price = int(x.get("gia", 0))
            change = int(x.get("thay_doi", 0))
        except (TypeError, ValueError):
            continue
        if name and PRICE_MIN <= price <= PRICE_MAX and abs(change) < 10_000:
            items.append({"name": name, "price": price, "change": change})
    return items


def _parse_effective(s: str, tz: ZoneInfo) -> datetime | None:
    s = (s or "").strip()
    for fmt, n in (("%Y-%m-%dT%H:%M", 16), ("%Y-%m-%d %H:%M", 16), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(s[:n], fmt).replace(tzinfo=tz)
        except ValueError:
            continue
    return None


def update_retail(articles: list[dict], sources_by_id: dict, settings: dict, now: datetime) -> bool:
    """Cập nhật giá bán lẻ từ các bài vừa tóm tắt có trường `_retail`. Trả về True nếu có giá mới."""
    tz = ZoneInfo(settings["timezone"])
    data = _read()
    current = data.get("retail") or {}
    history = data.get("retail_history") or []
    changed = False
    for a in articles:
        r = a.get("_retail")
        if not r:
            continue
        items = clean_retail(r.get("items"))
        eff = _parse_effective(r.get("effective", ""), tz)
        if len(items) < 2 or not eff:
            continue
        # giá áp dụng quá xa tương lai hoặc quá cũ (bài nhắc lại kỳ trước) thì bỏ qua
        if eff > now.astimezone(tz) + timedelta(days=1) or eff < now.astimezone(tz) - timedelta(days=21):
            continue
        entry = {
            "effective": eff.isoformat(),
            "items": items,
            "article_id": a["id"],
            "source": sources_by_id.get(a["source_id"], {}).get("name", a["source_id"]),
            "url": a["url"],
        }
        old = next((h for h in history if h["effective"][:10] == entry["effective"][:10]), None)
        if old:
            if len(items) > len(old["items"]):  # cùng kỳ: giữ bản đầy đủ hơn
                history[history.index(old)] = entry
                changed = True
        else:
            history.append(entry)
            changed = True
        if not current or entry["effective"] >= current.get("effective", ""):
            if current.get("effective", "")[:10] != entry["effective"][:10] or len(items) > len(current.get("items", [])):
                current = entry
                changed = True
    if changed:
        history.sort(key=lambda h: h["effective"], reverse=True)
        data["retail"] = current
        data["retail_history"] = history[:12]
        _save(data)
        log.info("⛽ Giá bán lẻ mới: áp dụng từ %s (%d mặt hàng, theo %s)",
                 current["effective"], len(current["items"]), current["source"])
    return changed


# ── Kỳ điều hành tới ──
def next_cycle(last_effective: str | None, now_local: datetime, weekday: int = 3, hour: int = 15) -> str:
    """Ngày kỳ điều hành tới (mặc định thứ Năm, 15 giờ): thứ Năm đầu tiên sau kỳ gần nhất và chưa qua."""
    d = now_local.date()
    days = (weekday - d.weekday()) % 7
    candidate = d + timedelta(days=days)
    if days == 0 and now_local.hour >= hour:
        candidate += timedelta(days=7)
    if last_effective:
        last = date.fromisoformat(last_effective[:10])
        while candidate <= last:
            candidate += timedelta(days=7)
    return candidate.isoformat()


def update_market(settings: dict, now: datetime) -> dict:
    """Tải giá dầu thô + tỷ giá, tính kỳ điều hành tới, ghi data/market.json."""
    cfg = settings.get("market") or {}
    if not cfg.get("enabled", True):
        return {}
    tz = ZoneInfo(settings["timezone"])
    local = now.astimezone(tz)
    data = _read()
    ua = cfg.get("user_agent") or settings.get("fetch", {}).get("user_agent", "TinMoiReader/0.1")
    with httpx.Client(timeout=cfg.get("timeout_seconds", 20), follow_redirects=True, headers={"User-Agent": ua}) as client:
        crude = fetch_crude(client, cfg, local.date())
        fx = fetch_fx(client, cfg)
    if crude:
        data["crude"] = {**data.get("crude", {}), **crude}
    if fx:
        data["fx"] = fx
    data["next_cycle"] = next_cycle((data.get("retail") or {}).get("effective"), local,
                                    cfg.get("cycle_weekday", 3), cfg.get("cycle_hour", 15))
    data["sources"] = {"crude": "FRED/EIA (giá giao ngay, chậm 1–3 ngày)", "fx": "Vietcombank",
                       "retail": "tự đọc từ bài báo về kỳ điều chỉnh giá"}
    data["updated_at"] = now.astimezone(timezone.utc).isoformat()
    _save(data)
    b = (data.get("crude") or {}).get("brent")
    log.info("⛽ Bảng giá: Brent %s (%s) · USD bán %s · kỳ điều hành tới %s",
             b and b["value"], b and b["date"], (data.get("fx") or {}).get("sell"), data["next_cycle"])
    return data


def market_for_site() -> dict:
    return _read()


def week_text(data: dict, start: date, end: date) -> str:
    """Tóm tắt số liệu tuần (cho báo cáo tuần): giá dầu đầu/cuối tuần và các kỳ điều chỉnh giá trong tuần."""
    lines = []
    for key in ("brent", "wti"):
        c = (data.get("crude") or {}).get(key)
        if not c:
            continue
        pts = [(d, v) for d, v in c["series"] if start.isoformat() <= d <= end.isoformat()]
        before = [(d, v) for d, v in c["series"] if d < start.isoformat()]
        if before:
            pts = [before[-1]] + pts
        if len(pts) >= 2:
            (d0, v0), (d1, v1) = pts[0], pts[-1]
            hi, lo = max(v for _, v in pts), min(v for _, v in pts)
            lines.append(f"Dầu {c['name']}: {v0} USD/thùng (ngày {d0}) → {v1} USD/thùng (ngày {d1}), "
                         f"thay đổi {v1 - v0:+.2f} USD ({(v1 - v0) / v0 * 100:+.1f}%), cao nhất {hi}, thấp nhất {lo}.")
    for h in data.get("retail_history") or []:
        if start.isoformat() <= h["effective"][:10] <= end.isoformat():
            items = "; ".join(f"{x['name']} {x['price']:,} đồng ({x['change']:+,} đồng)".replace(",", ".") for x in h["items"])
            lines.append(f"Kỳ điều hành giá áp dụng từ {h['effective'][:16].replace('T', ' ')}: {items} (theo {h['source']}).")
    fx = data.get("fx")
    if fx:
        lines.append(f"Tỷ giá USD Vietcombank bán ra: {fx['sell']:,.0f} đồng.".replace(",", "."))
    return "\n".join(lines) or "(không có số liệu)"
