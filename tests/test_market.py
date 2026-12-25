from datetime import date, datetime
from zoneinfo import ZoneInfo

from pipeline import market

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
NOTICE = """<p>Giá thành phẩm xăng dầu thế giới bình quân giữa kỳ điều hành giá ngày 17/12/2026 và kỳ điều hành ngày 24/12/2026 là:
96,322 USD/thùng xăng RON92 dùng để pha chế xăng E5RON92 (tăng 3,424 USD/thùng, tương đương tăng 3,69%); 99,972 USD/thùng xăng RON95
dùng để pha chế xăng E10RON95-III (tăng 3,792 USD/thùng, tương đương tăng 3,94%); 122,928 USD/thùng dầu điêzen 0,05S (giảm 1,988 USD/thùng,
tương đương giảm 1,64%); 524,522 USD/tấn dầu mazut 180CST 3,5S (tăng 4,032 USD/tấn, tương đương tăng 0,77%). Thái Lan: 29.253 VNĐ/lít.</p>
<p>- Xăng E5RON92: không cao hơn 17.903 đồng/lít (tăng 561 đồng/lít); - Xăng E10RON95-III: không cao hơn 18.631 đồng/lít (tăng 587 đồng/lít)</p>"""


def test_notice_has_world_product_prices():
    e = market.parse_notice(NOTICE, date(2026, 12, 24), TZ)
    assert [(x["price"], x["change"]) for x in e["world"]] == [(96.322, 3.424), (99.972, 3.792), (122.928, -1.988), (524.522, 4.032)]
    assert e["world"][3]["unit"] == "USD/tấn" and e["items"][0]["price"] == 17903
    assert market.parse_world("Thông báo không ghi giá thế giới") == []


def test_missing_cycle_is_worked_out_from_the_next_one():
    w = lambda p, c: [{"name": "Xăng RON 92", "unit": "USD/thùng", "price": p, "change": c}]
    h = [{"official": True, "world": w(96.322, 3.424)}, {"official": True}, {"official": True, "world": w(96.502, 3.89)}]
    assert market.fill_world(h)[1]["world"] == w(92.898, -3.604)   # đúng số Bộ công bố ngày 17/12/2026
    alone = [{"official": True}, {"official": True, "world": w(1.0, .1)}]
    assert "world" not in market.fill_world(alone)[0]


def test_gold_tables():
    row = lambda t, b, s, br="Hồ Chí Minh": {"TypeName": t, "BranchName": br, "BuyValue": b, "SellValue": s}
    sjc = market.parse_sjc({"latestDate": "08:39 25/12/2026", "data": [
        row("Vàng SJC 1L, 10L, 1KG", 1, 2, "Huế"), row("Vàng SJC 1L, 10L, 1KG", 131_500_000.0, 135_500_000.0),
        row("Vàng nhẫn SJC 99,99% 1 chỉ, 2 chỉ, 5 chỉ", 131_300_000.0, 135_300_000.0)]})
    assert [(x["buy"], x["sell"]) for x in sjc["items"]] == [(131_500_000, 135_500_000), (131_300_000, 135_300_000)]
    pnj = market.parse_pnj({"updateDate": "25/12/2026 08:43:08", "data": [
        {"masp": "SJC", "giaban": 13550, "giamua": 13150}, {"masp": "N24K", "giaban": "", "giamua": 12600}]})
    assert pnj["items"] == [{"name": "Vàng miếng SJC tại PNJ", "buy": 131_500_000, "sell": 135_500_000}]   # dòng thiếu giá bán thì bỏ
    assert market.parse_sjc({}) is None and market.parse_pnj({"data": []}) is None

    data = {"gold": {"pnj": pnj}, "gold_history": [["2026-12-24", 130_000_000, 134_000_000], ["2026-12-25", 1, 2]]}
    market.add_gold(data, {"sjc": sjc}, "2026-12-25")
    assert data["gold"].keys() == {"sjc", "pnj"}                    # nguồn tải hỏng thì giữ số cũ
    assert data["gold_history"] == [["2026-12-24", 130_000_000, 134_000_000], ["2026-12-25", 131_500_000, 135_500_000]]
