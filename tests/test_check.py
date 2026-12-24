from datetime import datetime, timedelta, timezone

from pipeline.check import expected_digests, find_problems, report
from pipeline.config import load_settings

S = load_settings()
NOW = datetime(2026, 12, 24, 1, 45, tzinfo=timezone.utc)   # thứ Năm 8:45 giờ VN


def iso(hours):
    return (NOW - timedelta(hours=hours)).isoformat()


def healthy():
    ids = [g for g, _ in expected_digests(S, NOW)]
    return {
        "updated_at": iso(1), "last_new_at": iso(1),
        "source_status": {str(i): {"count": 9, "error": None} for i in range(10)}, "sources": {},
        "tts": {"server": "https://x"},
        "articles": [{"id": f"a{i}", "fetched_at": iso(1 if i < 5 else 9)} for i in range(25)],
        "digests": [{"id": g, "audio": {"file": "audio/x.mp3"}} for g in ids],
        "market": {"crude": {"brent": {"date": "2026-12-22"}}, "retail": {"effective": "2026-12-17T15:00:00+07:00"}},
    }, {f"a{i}": {} for i in range(5, 25)}


def test_healthy_site_has_no_problem():
    latest, voices = healthy()
    bad, ok = find_problems(latest, voices, S, NOW)
    assert bad == [] and any("20/20" in x for x in ok)   # 5 tin vừa lên chưa cần có giọng


def test_expected_digests():
    assert [g for g, _ in expected_digests(S, NOW)] == ["2026-12-24-sang", "2026-12-23-toi"]
    # 6:30 sáng: bản tin sáng còn trong thời gian chờ
    assert "2026-12-24-sang" not in dict(expected_digests(S, NOW - timedelta(hours=2, minutes=15)))
    # sáng thứ Hai phải có báo cáo tuần của Chủ nhật
    assert "2026-12-20-tuan" in dict(expected_digests(S, datetime(2026, 12, 21, 1, 45, tzinfo=timezone.utc)))


def test_each_failure_is_reported():
    def problems(change, voices=None):
        latest, v = healthy()
        change(latest)
        return find_problems(latest, v if voices is None else voices, S, NOW)[0]

    assert len(problems(lambda d: None, voices={})) == 1                      # giọng mất hết (lỗi 16–23/12)
    assert len(problems(lambda d: d.update(updated_at=iso(5)))) == 1
    assert len(problems(lambda d: d.update(last_new_at=iso(12)))) == 1
    assert len(problems(lambda d: d["digests"][0].pop("audio"))) == 1         # thiếu podcast
    assert len(problems(lambda d: d["digests"].pop())) == 1
    assert len(problems(lambda d: d.update(market={}))) == 2
    assert len(problems(lambda d: [v.update(error="x") for v in list(d["source_status"].values())[:4]])) == 1
    latest, _ = healthy()
    assert len(find_problems(latest, None, S, NOW)[0]) == 1


def test_report_lists_problems_first():
    text = report(["hỏng A"], ["tốt B"], "08:45")
    assert text.index("hỏng A") < text.index("tốt B")
    assert "Đang hỏng" not in report([], ["tốt B"], "08:45")
