from datetime import datetime, timezone

from pipeline.config import load_settings
from pipeline.notify import build_events

S = load_settings()
NOW = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)   # 16:00 giờ VN
LATEST = {
    "market": {"retail": {"effective": "2026-12-17T15:00:00+07:00", "items": [
        {"name": "Xăng E5 RON 92", "price": 17342, "change": -586}, {"name": "Xăng E10 RON 95-III", "price": 18044, "change": -689},
        {"name": "Dầu diesel 0,05S", "price": 22188, "change": -1617}, {"name": "Dầu mazut 180CST 3,5S", "price": 17408, "change": 955}]}},
    "articles": [
        {"id": "a", "importance": 9, "fetched_at": "2026-12-16T18:00:00+00:00", "title_vi": "Nóng", "summary_vi": "Chữ " * 80, "story": "X"},
        {"id": "b", "importance": 8, "fetched_at": "2026-12-17T08:00:00+00:00", "title_vi": "Thường", "summary_vi": "."}],
    "digests": [{"id": "2026-12-17-sang", "created_at": "2026-12-16T22:30:00+00:00", "title": "Bản tin sáng 17/12/2026",
                 "items": [{"headline": "Một"}, {"headline": "Hai"}], "audio": {"file": "x"}},
                {"id": "2026-12-16-toi", "created_at": "2026-12-16T10:30:00+00:00", "title": "Thiếu podcast", "items": []}],
}


def test_events():
    ev = {e["topic"]: e for e in build_events(LATEST, S, NOW)}
    assert len(build_events(LATEST, S, NOW)) == 3
    assert ev["gia"]["title"] == "Giá xăng dầu giảm từ 15:00 ngày 17/12"
    assert ev["gia"]["body"] == "E5 17.342 (−586) · E10 18.044 (−689) · Diesel 22.188 (−1.617)"
    assert ev["nong"]["url"] == "/#/tin/a?d=2026-12-17" and len(ev["nong"]["body"]) <= 161   # 1:00 sáng 17/12 giờ VN
    assert ev["bantin"]["body"] == "Một; Hai"


def test_old_price_and_disabled():
    later = datetime(2026, 12, 19, tzinfo=timezone.utc)
    assert build_events(LATEST, S, later) == []
    assert build_events(LATEST, {**S, "notify": {"enabled": False}}, NOW) == []
