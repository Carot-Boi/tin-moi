"""Bảng giá xăng dầu cho mục ⛽: giá dầu thô thế giới, tỷ giá USD, giá bán lẻ trong nước, kỳ điều hành tới.

- Dầu thô Brent/WTI: FRED (Ngân hàng Dự trữ Liên bang St. Louis, số liệu giao ngay của EIA Mỹ).
  Tải file CSV công khai, không cần khoá. Số liệu chậm khoảng 1–3 ngày.
- Tỷ giá USD: bảng tỷ giá công khai (XML) của Vietcombank.
- Giá bán lẻ trong nước: đọc thẳng thông báo của Bộ Công Thương (moit.gov.vn). Dự phòng: Claude đọc từ các bài báo
  về kỳ điều chỉnh giá khi tóm tắt tin (trường `gia_ban_le`, xem summarize.py). Giữ lịch sử 60 kỳ để vẽ biểu đồ.
- Giá thành phẩm thế giới (cơ sở tính giá trong nước): Bộ Công Thương ghi số bình quân mỗi kỳ trong chính thông báo đó.
  Giá Platts Singapore hằng ngày là dữ liệu bán bản quyền của S&P Global, không lấy.
- Vàng trong nước: bảng giá công khai của SJC và PNJ. Giá trực tiếp trên sàn (dầu, vàng thế giới, tiền số) do web tự hỏi sàn (web/gia.js).
- Kỳ điều hành tới: theo Nghị định 80/2023, giá điều chỉnh vào thứ Năm hằng tuần (ghi "dự kiến").

Mọi bước đều "lỗi thì giữ số cũ": mất mạng không làm hỏng lần chạy.
"""
from __future__ import annotations

import csv
import html
import io
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from .config import DATA_DIR, source_name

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


def _key(name: str) -> str:
    """Cùng một mặt hàng dù mỗi báo ghi một kiểu: "Xăng E10RON95-III" và "Xăng E10 RON 95-III"."""
    n = re.sub(r"[\s,.-]", "", name.lower())
    for key, words in (("e5", ("e5",)), ("e10", ("e10",)), ("ron95", ("95",)), ("diesel", ("diesel", "điêzen", "điezen")),
                       ("mazut", ("mazut", "madút", "madut")), ("dauhoa", ("hỏa", "hoả"))):
        if any(w in n for w in words):
            return key
    return n


def _same_cycle(a: dict, b: dict) -> bool:
    """Cùng một kỳ điều hành: cùng ngày, hoặc cách nhau dưới 6 ngày mà giá như nhau (báo làm tròn tới 10 đồng)."""
    if a["effective"][:10] == b["effective"][:10]:
        return True
    if a.get("official") and b.get("official"):
        return False
    gap = abs(datetime.fromisoformat(a["effective"]) - datetime.fromisoformat(b["effective"]))
    pa, pb = ({_key(x["name"]): x["price"] for x in e["items"]} for e in (a, b))
    common = pa.keys() & pb.keys()
    return gap < timedelta(days=6) and len(common) >= 2 and all(abs(pa[k] - pb[k]) <= 10 for k in common)


def _quality(e: dict) -> tuple:
    """Bản nào đáng tin hơn: thông báo của Bộ, rồi bản nhiều mặt hàng, rồi bản có giá lẻ (không làm tròn)."""
    return (bool(e.get("official")), len(e["items"]), sum(x["price"] % 10 != 0 for x in e["items"]))


def merge_history(entries: list[dict], keep: int = 60) -> list[dict]:
    """Gộp các bản tin về cùng một kỳ, mới nhất trước."""
    out: list[dict] = []
    for e in sorted(entries, key=_quality, reverse=True):
        old = next((h for h in out if _same_cycle(h, e)), None)
        if not old:
            out.append(dict(e))
        # báo viết hôm sau hay ghi 0 giờ ngày đăng bài: giờ sớm hơn, có giờ cụ thể mới là giờ áp dụng thật
        elif not old.get("official") and e["effective"] < old["effective"] and e["effective"][11:16] != "00:00":
            old["effective"] = e["effective"]
    out.sort(key=lambda h: h["effective"], reverse=True)
    return fill_world(out[:keep])


def add_cycles(entries: list[dict]) -> bool:
    """Thêm các kỳ giá vào market.json. Trả về True nếu dữ liệu thay đổi."""
    data = _read()
    before = data.get("retail_history") or []
    history = merge_history([*before, *entries])
    if history == before or not history:
        return False
    data["retail_history"], data["retail"] = history, history[0]
    _save(data)
    now = history[0]
    log.info("⛽ Giá bán lẻ: áp dụng từ %s (%d mặt hàng, theo %s)", now["effective"], len(now["items"]), now["source"])
    return True


def update_retail(articles: list[dict], sources_by_id: dict, settings: dict, now: datetime) -> bool:
    """Cập nhật giá bán lẻ từ các bài vừa tóm tắt có trường `_retail`. Trả về True nếu có giá mới."""
    tz = ZoneInfo(settings["timezone"])
    local = now.astimezone(tz)
    entries = []
    for a in articles:
        r = a.get("_retail")
        if not r:
            continue
        items = clean_retail(r.get("items"))
        eff = _parse_effective(r.get("effective", ""), tz)
        if len(items) < 2 or not eff:
            continue
        # giá áp dụng quá xa tương lai hoặc quá cũ (bài nhắc lại kỳ trước) thì bỏ qua
        if eff > local + timedelta(days=1) or eff < local - timedelta(days=21):
            continue
        entries.append({"effective": eff.isoformat(), "items": items, "article_id": a["id"],
                        "source": source_name(a, sources_by_id), "url": a["url"]})
    return add_cycles(entries) if entries else False


# ── Giá bán lẻ (thông báo của Bộ Công Thương) ──
_NOTICE_RE = re.compile(r'href="([^"]*dieu-han[hg]-gia-(?:ban-)?xang-dau-ngay-(\d{1,2})-(\d{1,2})(?:-(20\d\d))?\.html)"')
_OFFICIAL_ITEMS = (
    ("Xăng E5 RON 92", r"E5\s*RON\s*92"),
    ("Xăng E10 RON 95-III", r"E10\s*RON\s*95-III"),
    ("Xăng RON 95-III", r"(?<!E10)(?<!E10 )RON\s*95-III"),
    ("Dầu diesel 0,05S", r"điêzen\s*0[.,]05S"),
    ("Dầu hỏa", r"dầu h(?:ỏa|oả)"),
    ("Dầu mazut 180CST 3,5S", r"madút\s*180\s*CST\s*3[.,]5S"),
)
_EFF_RE = re.compile(r"từ (\d{1,2}) giờ\s*(\d{2})?\W*\s*(?:phút )?ngày (\d{1,2}) tháng (\d{1,2}) năm (20\d\d)", re.I)


def notice_links(page: str, today: date) -> list[tuple[date, str]]:
    """Link thông báo điều hành giá trong trang danh sách của Bộ, mới trước. Link không ghi năm → năm gần nhất đã qua."""
    out = {}
    for href, d, m, y in _NOTICE_RE.findall(page):
        try:
            day = date(int(y or today.year), int(m), int(d))
            if not y and day > today + timedelta(days=1):
                day = day.replace(year=today.year - 1)
        except ValueError:
            continue
        out.setdefault(day, href)
    return sorted(out.items(), reverse=True)


_WORLD_ITEMS = (
    ("Xăng RON 92", "USD/thùng", r"xăng RON\s*92"),
    ("Xăng RON 95", "USD/thùng", r"xăng RON\s*95"),
    ("Dầu diesel 0,05S", "USD/thùng", r"dầu điêzen 0[.,]05S"),
    ("Dầu mazut 180CST", "USD/tấn", r"dầu mazut 180\s*CST"),
)


def parse_world(text: str) -> list[dict]:
    """Giá thành phẩm thế giới bình quân giữa hai kỳ: "96,322 USD/thùng xăng RON92 dùng để … (tăng 3,424 USD/thùng, …)"."""
    start = re.search(r"Giá thành phẩm xăng dầu thế giới bình quân giữa", text)
    if not start:
        return []
    part, out = text[start.start():start.start() + 1200], []
    for name, unit, pat in _WORLD_ITEMS:
        m = re.search(r"(\d{2,4}[.,]\d{1,3}) " + re.escape(unit) + r"\s+" + pat + r"[^;(]*\((tăng|giảm) (\d{1,3}[.,]\d{1,3})", part, re.I)
        if not m:
            continue
        price, change = (float(x.replace(",", ".")) for x in (m[1], m[3]))
        if change < price:
            out.append({"name": name, "unit": unit, "price": price, "change": round(change if m[2].lower() == "tăng" else -change, 3)})
    return out


def fill_world(history: list[dict]) -> list[dict]:
    """Kỳ nào Bộ chỉ đăng công văn không ghi giá thế giới: tính ngược từ mức tăng giảm ghi ở kỳ kế tiếp. `history` mới trước."""
    for new, cur, old in zip(history, history[1:], history[2:]):
        if cur.get("world") or not cur.get("official") or not new.get("world") or not old.get("world"):
            continue
        before = {x["name"]: x["price"] for x in old["world"]}
        cur["world"] = [{**x, "price": (p := round(x["price"] - x["change"], 3)), "change": round(p - before[x["name"]], 3)}
                        for x in new["world"] if x["name"] in before]
    return history


def parse_notice(page: str, day: date, tz: ZoneInfo, previous: dict | None = None) -> dict | None:
    """Đọc giá tối đa trong thông báo của Bộ. Thông báo không ghi mức tăng giảm thì tính từ kỳ liền trước."""
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
    old = {_key(x["name"]): x["price"] for x in (previous or {}).get("items", [])}
    items = []
    for name, pat in _OFFICIAL_ITEMS:
        m = re.search(pat + r"\s*:?\s*không cao hơn (\d{1,2}\.\d{3}) đồng/(?:lít|kg)(?:\s*[,(]\s*(tăng|giảm) ([\d.]+) đồng)?", text, re.I)
        if not m:
            continue
        price = int(m[1].replace(".", ""))
        if m[2]:
            change = int(m[3].strip(".").replace(".", "")) * (1 if m[2].lower() == "tăng" else -1)
        elif _key(name) in old:
            change = price - old[_key(name)]
        else:
            change = 0
        if PRICE_MIN <= price <= PRICE_MAX and abs(change) < 10_000:
            items.append({"name": name, "price": price, "change": change})
    if len(items) < 2:
        return None
    eff = datetime(day.year, day.month, day.day, 15, tzinfo=tz)
    for h, mi, d, mo, y in _EFF_RE.findall(text):
        if (int(d), int(mo), int(y)) == (day.day, day.month, day.year) and int(h) < 24:
            eff = eff.replace(hour=int(h), minute=int(mi or 0))
            break
    entry = {"effective": eff.isoformat(), "items": items, "source": "Bộ Công Thương", "official": True}
    if world := parse_world(text):
        entry["world"] = world
    return entry


def update_official(client: httpx.Client, cfg: dict, local: datetime, days: int = 14) -> bool:
    """Đọc thông báo giá mới của Bộ Công Thương (chỉ mở thông báo chưa đọc). Lỗi thì thôi, còn giá đọc từ báo."""
    url = cfg.get("official_url")
    if not url:
        return False
    changed = False
    try:
        r = client.get(url)
        r.raise_for_status()
        done = {h["effective"][:10] for h in _read().get("retail_history") or [] if h.get("official")}
        for day, href in reversed(notice_links(r.text, local.date())):
            if day.isoformat() in done or (local.date() - day).days > days:
                continue
            link = str(httpx.URL(url).join(href))
            p = client.get(link)
            previous = next((h for h in _read().get("retail_history") or [] if h["effective"][:10] < day.isoformat()), None)
            entry = parse_notice(p.text, day, local.tzinfo, previous) if p.status_code == 200 else None
            if entry:
                changed |= add_cycles([{**entry, "url": link}])
            else:
                log.warning("⛽ Không đọc được giá trong thông báo %s", link)
    except (httpx.HTTPError, ValueError) as e:
        log.warning("⛽ Thông báo giá của Bộ Công Thương: không tải được (%s)", e)
    return changed


# ── Vàng trong nước ──
GOLD_MIN, GOLD_MAX = 20_000_000, 1_000_000_000   # đồng/lượng; ngoài khoảng này coi là đọc sai


def _gold_items(rows: list[tuple[str, float, float]]) -> list[dict]:
    return [{"name": n, "buy": round(b), "sell": round(s)} for n, b, s in rows if GOLD_MIN <= b <= s <= GOLD_MAX]


def parse_sjc(data: dict) -> dict | None:
    """Bảng giá của Công ty SJC (đồng/lượng): vàng miếng và nhẫn tại TP.HCM."""
    want = (("Vàng miếng SJC", r"^Vàng SJC 1L"), ("Vàng nhẫn SJC 99,99%", r"^Vàng nhẫn SJC 99,99% 1 chỉ"))
    rows = []
    for name, pat in want:
        x = next((r for r in data.get("data") or [] if r.get("BranchName") == "Hồ Chí Minh" and re.match(pat, r.get("TypeName", ""))), None)
        if x:
            rows.append((name, float(x.get("BuyValue") or 0), float(x.get("SellValue") or 0)))
    items = _gold_items(rows)
    return {"as_of": data.get("latestDate"), "items": items} if items else None


def parse_pnj(data: dict) -> dict | None:
    """Bảng giá của PNJ tại TP.HCM (nghìn đồng/chỉ → đồng/lượng)."""
    by = {r.get("masp"): r for r in data.get("data") or []}
    items = _gold_items([(name, float(by[k].get("giamua") or 0) * 10_000, float(by[k].get("giaban") or 0) * 10_000)
                         for k, name in (("SJC", "Vàng miếng SJC tại PNJ"), ("N24K", "Vàng nhẫn PNJ 999.9")) if k in by])
    return {"as_of": data.get("updateDate"), "items": items} if items else None


def fetch_gold(client: httpx.Client, cfg: dict) -> dict:
    out = {}
    for key, parse in (("sjc", parse_sjc), ("pnj", parse_pnj)):
        url = cfg.get(f"gold_{key}_url")
        if not url:
            continue
        try:
            r = client.get(url)
            r.raise_for_status()
            if g := parse(r.json()):
                out[key] = g
            else:
                log.warning("Giá vàng %s: không đọc được bảng giá", key.upper())
        except (httpx.HTTPError, ValueError, AttributeError, TypeError) as e:
            log.warning("Giá vàng %s: không tải được (%s)", key.upper(), e)
    return out


def add_gold(data: dict, gold: dict, day: str, keep: int = 90) -> None:
    """Ghi bảng giá mới và giá vàng miếng SJC cuối mỗi ngày (để biết tăng giảm so với hôm trước)."""
    data["gold"] = {**data.get("gold", {}), **gold}
    if bar := next((x for x in gold.get("sjc", {}).get("items", []) if x["name"] == "Vàng miếng SJC"), None):
        hist = [h for h in data.get("gold_history") or [] if h[0] != day]
        data["gold_history"] = sorted([*hist, [day, bar["buy"], bar["sell"]]])[-keep:]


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
    ua = cfg.get("user_agent") or settings.get("fetch", {}).get("user_agent", "TinMoiReader/0.1")
    with httpx.Client(timeout=cfg.get("timeout_seconds", 20), follow_redirects=True, headers={"User-Agent": ua}) as client:
        crude = fetch_crude(client, cfg, local.date())
        fx = fetch_fx(client, cfg)
        gold = fetch_gold(client, cfg)
        update_official(client, cfg, local)
    data = _read()
    if crude:
        data["crude"] = {**data.get("crude", {}), **crude}
    if fx:
        data["fx"] = fx
    if gold:
        add_gold(data, gold, local.date().isoformat())
    data["next_cycle"] = next_cycle((data.get("retail") or {}).get("effective"), local,
                                    cfg.get("cycle_weekday", 3), cfg.get("cycle_hour", 15))
    data["sources"] = {"crude": "FRED/EIA (giá giao ngay, chậm 1–3 ngày)", "fx": "Vietcombank",
                       "retail": "thông báo của Bộ Công Thương, hoặc bài báo về kỳ điều chỉnh giá"}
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
