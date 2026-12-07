"""Kiểm thử các hàm thuần của pipeline (không gọi mạng, không gọi AI).

Chạy: .venv\\Scripts\\python -m pytest -q
"""
from datetime import datetime, timedelta, timezone

import pytest

from pipeline import store
from pipeline.fetch import _strip_gn_suffix, clean_text
from pipeline.normalize import canonical_url, make_id, normalize
from pipeline.rank import parse_rank_lines, select_items

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
SETTINGS = {
    "fetch": {"max_age_hours": 24},
    "select": {"title_similarity": 90, "min_importance": 5, "max_items_per_run": 10, "max_per_source": 2},
}
SOURCES = {
    "bbc": {"id": "bbc", "name": "BBC", "fulltext": True, "weight": 1.0},
    "npr": {"id": "npr", "name": "NPR", "fulltext": True, "weight": 1.0},
    "gn": {"id": "gn", "name": "Reuters", "fulltext": False, "weight": 0.9},
}


def item(i, source="bbc", importance=7, title=None, **kw):
    d = {
        "id": f"{i:016x}",
        "url": f"https://example.com/{i}",
        "source_id": source,
        "title_orig": title or f"Title {i}",
        "description": "desc",
        "published_at": (NOW - timedelta(hours=1)).isoformat(),
        "importance": importance,
        "category": "the-gioi",
        "dup_of": None,
        "dup_existing": None,
    }
    d.update(kw)
    return d


# ── fetch ──
def test_clean_text_strips_html_and_normalizes_unicode():
    nfd = "khiến"  # "khiến" dạng tổ hợp
    assert clean_text(f"<p>Vụ nổ &amp; {nfd}</p>") == "Vụ nổ & khiến"


def test_strip_google_news_suffix():
    assert _strip_gn_suffix("Big news today - Reuters", "Reuters") == "Big news today"
    assert _strip_gn_suffix("No suffix here", "Reuters") == "No suffix here"


# ── normalize ──
def test_canonical_url_drops_tracking_params():
    a = canonical_url("https://Example.com/a/?utm_source=rss&id=5&at_medium=RSS#top")
    assert a == "https://example.com/a?id=5"
    assert make_id("https://example.com/a?id=5&utm_campaign=x") == make_id("https://example.com/a/?id=5")


def test_normalize_filters_seen_old_and_similar_titles():
    raw = [
        {"url": "https://a.com/1", "title_orig": "Tesla and SpaceX call off merger talks", "published_at": NOW.isoformat()},
        {"url": "https://b.com/2", "title_orig": "Tesla and SpaceX call off merger talks!", "published_at": NOW.isoformat()},
        {"url": "https://c.com/3", "title_orig": "Old story", "published_at": (NOW - timedelta(days=3)).isoformat()},
        {"url": "https://d.com/4", "title_orig": "Already seen", "published_at": NOW.isoformat()},
        {"url": "https://e.com/5", "title_orig": "No date", "published_at": None},
    ]
    seen = {make_id("https://d.com/4"): "2026-12-07"}
    out = normalize([dict(r, source_id="bbc") for r in raw], seen, SETTINGS, NOW)
    assert [o["title_orig"] for o in out] == ["Tesla and SpaceX call off merger talks", "No date"]
    assert out[1]["published_at"] == NOW.isoformat()


# ── rank ──
def test_parse_rank_lines_formats():
    text = "1|7|the-gioi|0\n[2] | 3 | giai-tri\n3|11|lung-tung|1\n4|6|kinh-te|D2\n5|5|khac|9\nrác"
    r = parse_rank_lines(text)
    assert r[1] == (7, "the-gioi", 0, 0)
    assert r[2] == (3, "giai-tri", 0, 0)
    assert r[3] == (10, "khac", 1, 0)        # điểm bị chặn 10, chủ đề lạ → khac
    assert r[4] == (6, "kinh-te", 0, 2)      # trùng bài đã đăng D2
    assert r[5] == (5, "khac", 0, 0)         # trỏ về tin phía sau → bỏ
    assert 6 not in r


def test_select_groups_duplicates_and_prefers_fulltext_source():
    a = item(1, source="gn", importance=8)
    b = item(2, source="bbc", importance=7, dup_of=a["id"])
    c = item(3, source="npr", importance=6, dup_of=b["id"])
    d = item(4, source="npr", importance=4)          # dưới ngưỡng
    chosen, existing = select_items([a, b, c, d], SOURCES, SETTINGS)
    assert len(chosen) == 1 and not existing
    rep = chosen[0]
    assert rep["source_id"] == "bbc"                  # nguồn lấy được nội dung được ưu tiên
    assert rep["importance"] == 8                     # lấy điểm cao nhất của nhóm
    assert {r["source_id"] for r in rep["related"]} == {"gn", "npr"}


def test_select_respects_per_source_cap_and_existing_events():
    items = [item(i, source="bbc", importance=9 - i % 3) for i in range(5)]
    dup_old = item(10, source="npr", dup_existing="aaaaaaaaaaaaaaaa")
    chosen, existing = select_items(items + [dup_old], SOURCES, SETTINGS)
    assert sum(1 for c in chosen if c["source_id"] == "bbc") == 2
    assert list(existing) == ["aaaaaaaaaaaaaaaa"]


# ── store ──
def test_add_related_skips_same_source_and_duplicates(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ARTICLES_DIR", tmp_path)
    art = {"id": "x" * 16, "url": "https://bbc.com/1", "source_id": "bbc", "related": []}
    store._write(tmp_path / "2026-12-07.json", [art])
    new = [
        {"source_id": "npr", "url": "https://npr.org/1", "title_orig": "A"},
        {"source_id": "npr", "url": "https://npr.org/2", "title_orig": "B"},   # cùng nguồn npr → bỏ
        {"source_id": "bbc", "url": "https://bbc.com/2", "title_orig": "C"},   # cùng nguồn bài gốc → bỏ
    ]
    assert store.add_related({art["id"]: new}) == 1
    saved = store._read(tmp_path / "2026-12-07.json", [])
    assert [r["url"] for r in saved[0]["related"]] == ["https://npr.org/1"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
