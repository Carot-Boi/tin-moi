"""Kiểm thử bảng giá xăng dầu, góc nhìn đa nguồn, dòng thời gian, báo cáo tuần."""
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from pipeline import digest, market, store
from pipeline.summarize import multi_source

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
SETTINGS = {"timezone": "Asia/Ho_Chi_Minh"}


def test_parse_fred_csv_skips_missing_days():
    text = "observation_date,DCOILBRENTEU\n2026-12-04,96.89\n2026-12-05,.\n2026-12-07,95.19\n2026-12-08,101.36\n"
    assert market.parse_fred_csv(text) == [("2026-12-04", 96.89), ("2026-12-07", 95.19), ("2026-12-08", 101.36)]


def test_crude_summary_changes():
    series = [("2026-12-01", 90.0), ("2026-12-04", 96.0), ("2026-12-07", 95.0), ("2026-12-08", 100.0)]
    s = market.crude_summary("Brent", series)
    assert s["value"] == 100.0 and s["change"] == 5.0 and s["change_pct"] == 5.26
    assert s["week_change_pct"] == 11.11      # so với 01/12 (ngày gần nhất cách ≥ 7 ngày)
    assert market.crude_summary("Brent", series[:1]) is None


def test_parse_vcb_xml():
    xml = ('<ExrateList><DateTime>12/10/2026 9:15:00 AM</DateTime>'
           '<Exrate CurrencyCode="USD" CurrencyName="US DOLLAR" Buy="25,770.00" Transfer="25,800.00" Sell="26,180.00" />'
           '</ExrateList>')
    assert market.parse_vcb_xml(xml) == {"buy": 25770.0, "transfer": 25800.0, "sell": 26180.0,
                                         "as_of": "12/10/2026 9:15:00 AM"}
    assert market.parse_vcb_xml("<x/>") is None


def test_clean_retail_drops_nonsense():
    items = market.clean_retail([
        {"mat_hang": "Xăng E5 RON 92", "gia": 20150, "thay_doi": -320},
        {"mat_hang": "Xăng RON 95-III", "gia": 21000, "thay_doi": 0},
        {"mat_hang": "Sai số", "gia": 201, "thay_doi": 0},          # giá vô lý
        {"mat_hang": "", "gia": 20000, "thay_doi": 0},              # thiếu tên
    ])
    assert [x["name"] for x in items] == ["Xăng E5 RON 92", "Xăng RON 95-III"]


def test_update_retail_keeps_newest_and_history(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "MARKET_FILE", tmp_path / "market.json")
    now = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)   # 16 giờ VN
    srcs = {"vnexpress": {"name": "VnExpress"}}
    good = [{"mat_hang": "Xăng E5 RON 92", "gia": 20150, "thay_doi": -320},
            {"mat_hang": "Dầu diesel", "gia": 19000, "thay_doi": 100}]
    arts = [
        {"id": "a1", "source_id": "vnexpress", "url": "u1", "_retail": {"effective": "2026-12-03T15:00", "items": good}},
        {"id": "a2", "source_id": "vnexpress", "url": "u2", "_retail": {"effective": "2026-12-10T15:00", "items": good}},
        {"id": "a3", "source_id": "vnexpress", "url": "u3", "_retail": {"effective": "2027-01-30T15:00", "items": good}},  # tương lai xa
        {"id": "a4", "source_id": "vnexpress", "url": "u4"},
    ]
    assert market.update_retail(arts, srcs, SETTINGS, now)
    data = json.loads((tmp_path / "market.json").read_text(encoding="utf-8"))
    assert data["retail"]["article_id"] == "a2"
    assert [h["article_id"] for h in data["retail_history"]] == ["a2", "a1"]
    assert not market.update_retail(arts[:2], srcs, SETTINGS, now)   # chạy lại không đổi gì


def test_next_cycle_is_thursday_after_last():
    wed = datetime(2026, 12, 9, 10, 0, tzinfo=TZ)
    assert market.next_cycle(None, wed) == "2026-12-10"
    thu_after = datetime(2026, 12, 10, 16, 0, tzinfo=TZ)
    assert market.next_cycle(None, thu_after) == "2026-12-17"
    thu_before = datetime(2026, 12, 10, 10, 0, tzinfo=TZ)
    assert market.next_cycle("2026-12-10T15:00", thu_before) == "2026-12-17"   # kỳ hôm nay đã có giá


def test_multi_source_needs_three_sources_two_countries():
    srcs = {"a": {"country": "VN"}, "b": {"country": "VN"}, "c": {"country": "US"}}
    it = {"source_id": "a", "related": [{"source_id": "b"}, {"source_id": "c"}]}
    assert multi_source(it, srcs)
    assert not multi_source({"source_id": "a", "related": [{"source_id": "b"}]}, srcs)
    assert not multi_source({"source_id": "a", "related": [{"source_id": "b"}, {"source_id": "b"}]}, srcs)


def test_build_stories_groups_long_running(tmp_path, monkeypatch):
    arts_dir = tmp_path / "articles"
    arts_dir.mkdir()
    monkeypatch.setattr(store, "ARTICLES_DIR", arts_dir)
    monkeypatch.setattr(store, "STORIES_FILE", tmp_path / "stories.json")

    def art(i, day, story):
        return {"id": f"{i:016x}", "published_at": f"2026-12-{day:02d}T08:00:00+00:00", "title_vi": f"T{i}",
                "summary_vi": "S", "source_id": "x", "url": "u", "importance": 6, "story": story}
    (arts_dir / "2026-12-08.json").write_text(json.dumps([art(1, 8, "Thuế quan Mỹ"), art(2, 8, "Vụ lẻ")]), encoding="utf-8")
    (arts_dir / "2026-12-09.json").write_text(json.dumps([art(3, 9, "thuế quan  Mỹ"), art(4, 9, "Vụ lẻ"),
                                                          art(5, 9, "Thuế quan Mỹ")]), encoding="utf-8")
    stories = store.build_stories()
    assert [s["name"] for s in stories] == ["Thuế quan Mỹ"]      # "Vụ lẻ" chỉ 2 bài → không đủ
    assert stories[0]["count"] == 3 and stories[0]["days"] == 2
    assert [x["title_vi"] for x in stories[0]["items"]][0] == "T1"   # cũ trước, mới sau
    monkeypatch.setattr(store, "_recent_day_articles", lambda n: json.loads((arts_dir / "2026-12-09.json").read_text("utf-8")))
    assert store.open_stories()[0] == "thuế quan  Mỹ" or store.open_stories()[0] == "Thuế quan Mỹ"


def test_active_digest_paths_keeps_recent_weekly(tmp_path):
    for stem in ["2026-12-13-tuan", "2026-12-13-toi", "2026-12-14-sang", "2026-12-14-toi", "2026-12-15-sang",
                 "2026-12-06-tuan"]:
        (tmp_path / f"{stem}.json").write_text("{}", encoding="utf-8")
    got = [p.stem for p in digest.active_digest_paths(3, tmp_path)]
    assert got == ["2026-12-15-sang", "2026-12-14-toi", "2026-12-14-sang", "2026-12-13-tuan"]
    for stem in ["2026-12-21-sang", "2026-12-21-toi"]:
        (tmp_path / f"{stem}.json").write_text("{}", encoding="utf-8")
    assert "2026-12-13-tuan" not in [p.stem for p in digest.active_digest_paths(3, tmp_path)]   # quá 7 ngày


def test_due_weekly_only_sunday_evening(tmp_path, monkeypatch):
    monkeypatch.setattr(digest, "DIGESTS_DIR", tmp_path)
    s = {"timezone": "Asia/Ho_Chi_Minh", "digest": {"weekly": {"enabled": True, "weekday": 6, "hour_from": 17, "hour_to": 23}}}
    sun_evening = datetime(2026, 12, 13, 11, 0, tzinfo=timezone.utc)   # 18 giờ VN Chủ nhật
    assert digest.due_weekly(s, sun_evening)
    assert not digest.due_weekly(s, datetime(2026, 12, 13, 3, 0, tzinfo=timezone.utc))   # 10 giờ sáng
    assert not digest.due_weekly(s, datetime(2026, 12, 12, 11, 0, tzinfo=timezone.utc))  # thứ Bảy
    (tmp_path / "2026-12-13-tuan.json").write_text("{}", encoding="utf-8")
    assert not digest.due_weekly(s, sun_evening)


def test_search_index_groups_by_week(tmp_path, monkeypatch):
    import json

    from pipeline import store

    monkeypatch.setattr(store, "ARTICLES_DIR", tmp_path)
    art = {"id": "x1", "title_vi": "Giá xăng giảm", "source_id": "vtv", "published_at": "2026-12-20T01:00:00+00:00",
           "category": "kinh-te", "keywords": ["giá xăng", "RON 95"],
           "summary_vi": "Theo Bộ Công Thương, Petrolimex giảm giá. Đơn vị PVOIL cũng giảm."}
    for day in ("2026-12-20", "2026-12-21"):   # Chủ nhật và thứ Hai: hai tuần khác nhau
        (tmp_path / f"{day}.json").write_text(json.dumps([art]), encoding="utf-8")
    idx = store.search_index()
    assert list(idx) == ["2026-12-21", "2026-12-14"]
    row = idx["2026-12-14"]["2026-12-20"][0]
    assert row[0] == "x1" and row[6] == "giá xăng, RON 95"
    for name in ("Bộ Công Thương", "Petrolimex", "PVOIL"):
        assert name in row[7]
    assert "giảm" not in row[7]
