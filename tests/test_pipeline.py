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
    text = "1|7|the-gioi|0|0\n[2] | 3 | giai-tri\n3|11|lung-tung|1\n4|6|kinh-te|D2|1\n5|5|khac|9|0\nrác"
    r = parse_rank_lines(text)
    assert r[1] == (7, "the-gioi", 0, 0, False)
    assert r[2] == (3, "giai-tri", 0, 0, False)
    assert r[3] == (10, "khac", 1, 0, False)        # điểm bị chặn 10, chủ đề lạ → khac
    assert r[4] == (6, "kinh-te", 0, 2, True)      # trùng bài đã đăng D2
    assert r[5] == (5, "khac", 0, 0, False)         # trỏ về tin phía sau → bỏ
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


def test_select_focus_items_get_extra_slots_and_lower_threshold():
    settings = dict(SETTINGS, select=dict(SETTINGS["select"], max_items_per_run=2),
                    focus={"min_importance": 3, "bonus": 2, "max_per_run": 2})
    general = [item(i, source=s, importance=8) for i, s in [(1, "bbc"), (2, "npr"), (3, "gn")]]
    oil_low = item(10, source="gn", importance=3, focus=True)       # dưới ngưỡng chung nhưng là tin xăng dầu
    oil_noise = item(11, source="npr", importance=2, focus=True)    # quá thấp
    chosen, _ = select_items(general + [oil_low, oil_noise], SOURCES, settings)
    ids = [c["id"] for c in chosen]
    assert oil_low["id"] in ids and oil_noise["id"] not in ids
    assert sum(1 for c in chosen if not c.get("focus")) == 2       # tin thường vẫn đủ 2 chỗ
    assert next(c for c in chosen if c["id"] == oil_low["id"])["focus"] is True


def test_title_only_events_are_skipped_unless_very_hot():
    settings = dict(SETTINGS, select=dict(SETTINGS["select"], min_material_chars=150, title_only_min=9))
    bare = item(1, source="gn", importance=8)                              # chỉ có tiêu đề
    hot = item(2, source="gn", importance=9)                               # chỉ có tiêu đề nhưng rất nóng
    described = item(3, source="gn", importance=6, description="x" * 200)
    shared = item(4, source="gn", importance=8)
    readable = item(5, source="npr", importance=5, dup_of=shared["id"])    # báo khác đọc được bài
    chosen, _ = select_items([bare, hot, described, shared, readable], SOURCES, settings)
    assert {c["id"] for c in chosen} == {hot["id"], described["id"], readable["id"]}


def test_brief_article_is_rewritten_from_a_readable_source(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ARTICLES_DIR", tmp_path)
    now = datetime.now(timezone.utc).isoformat()
    base = {"published_at": now, "fetched_at": now, "category": "the-gioi", "keywords": [], "image": None}
    brief = {**base, "id": "a" * 16, "url": "https://gn/1", "source_id": "gn", "title_orig": "Reuters title", "title_vi": "T",
             "summary_vi": "Một câu ngắn.", "importance": 9, "brief": True,
             "related": [{"source_id": "npr", "url": "https://npr/1", "title_orig": "NPR"}, {"source_id": "x", "url": "https://x/1", "title_orig": "X"}]}
    full = {**brief, "id": "b" * 16, "source_id": "bbc", "brief": False, "summary_vi": "từ " * 80}
    store._write(tmp_path / "2026-12-28.json", [brief, full])
    npr = item(1, source="npr", importance=7, url="https://npr/1")
    gn = item(2, source="gn", importance=9)
    out = store.rewrites({"a" * 16: [gn, npr], "b" * 16: [npr]}, SOURCES)
    assert [(a["id"], a["source_id"], a["url"], a["importance"]) for a in out] == [("a" * 16, "npr", "https://npr/1", 9)]
    assert [r["source_id"] for r in out[0]["related"]] == ["gn", "x"]      # báo đầu tiên chuyển xuống "cùng đưa tin"
    assert out[0]["fetched_at"] == now
    assert store.rewrites({"a" * 16: [gn]}, SOURCES) == []                 # chưa có báo đọc được → chờ


def test_summary_length_follows_score_and_material():
    from pipeline.summarize import _format_items, _length, _posted
    from zoneinfo import ZoneInfo
    assert _length({"importance": 9, "content": "x" * 4000}).startswith("3 đoạn")
    assert _length({"importance": 9, "content": "x" * 2600}).startswith("2 đoạn")    # bài gốc ngắn thì viết ngắn
    assert _length({"importance": 6, "content": "x" * 5000}).startswith("2 đoạn")
    assert _length({"importance": 9}) == "1 đoạn, 1–3 câu"
    assert "Độ dài summary_vi: 1 đoạn" in _format_items([item(1)], {"bbc": {**SOURCES["bbc"], "lang": "en"}})
    # có thứ trong tuần để Claude đổi đúng "on Sunday" sang ngày
    assert "thứ Hai ngày 28 tháng 12" in _posted("2026-12-28T04:54:59+00:00", ZoneInfo("Asia/Ho_Chi_Minh"))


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



def test_rebuild_latest_works_without_previous_latest(tmp_path, monkeypatch):
    """latest.json không lưu trong git: phải tạo lại được chỉ từ file theo ngày + status.json."""
    from pipeline import digest
    arts = tmp_path / "articles"
    monkeypatch.setattr(store, "ARTICLES_DIR", arts)
    monkeypatch.setattr(store, "STATUS_FILE", tmp_path / "status.json")
    monkeypatch.setattr(store, "LATEST_FILE", tmp_path / "latest.json")
    monkeypatch.setattr(digest, "DIGESTS_DIR", tmp_path / "digests")
    a1 = {"id": "a" * 16, "published_at": "2026-12-07T10:00:00+00:00", "fetched_at": "2026-12-07T11:00:00+00:00"}
    a2 = {"id": "b" * 16, "published_at": "2026-12-08T09:00:00+00:00", "fetched_at": "2026-12-08T09:30:00+00:00"}
    store._write(arts / "2026-12-07.json", [a1])
    store._write(arts / "2026-12-08.json", [a2])
    settings = {"timezone": "Asia/Ho_Chi_Minh", "retention": {"latest_days": 3}}
    sources = [{"id": "bbc", "name": "BBC", "country": "GB", "lang": "en"}]

    latest = store.rebuild_latest(sources, settings)            # chưa có status.json
    assert [a["id"] for a in latest["articles"]] == [a2["id"], a1["id"]]
    assert latest["updated_at"] == a2["fetched_at"] and latest["last_new_at"] == a2["fetched_at"]
    assert latest["days"] == ["2026-12-08", "2026-12-07"]

    store.build_latest(sources, settings, NOW, {"summarized": 3}, {"bbc": {"count": 5, "error": None}})
    latest = store._read(tmp_path / "latest.json", {})
    assert latest["updated_at"] == NOW.isoformat()
    assert latest["run"] == {"summarized": 3} and latest["source_status"]["bbc"]["count"] == 5


def test_digest_parse_picks_filters_and_limits():
    from pipeline.digest import parse_picks
    a, b, c, x, y = ("a" * 16, "b" * 16, "c" * 16, "d" * 16, "e" * 16)
    lines = [f"H|{a}", f"H | {b}", f"H|{a}", f"H|{'f' * 16}", f"X|{x}", f"X|{y}", f"X|{b}", f"H|{c}", "linh tinh"]
    text = "\n".join(lines)
    hot, focus = parse_picks(text, {a, b, c}, {x, y, b}, max_hot=2, max_focus=1)
    assert hot == [a, b]          # bỏ trùng, bỏ mã lạ, tối đa 2
    assert focus == [x]           # tối đa 1; b đã chọn ở tin nóng thì không lặp


def _home(articles, cats):
    """Bản rút gọn của viewHome (web/app.js): các tin trang nhất sẽ chọn, theo thứ tự."""
    from pipeline.store import _hot_score, _story_key
    hot, used = sorted(articles, key=_hot_score, reverse=True), set()

    def take(items, n, per):
        out, count = [], {}
        for a in items:
            k = _story_key(a.get("story") or "")
            if len(out) >= n:
                break
            if a["id"] in used or (k and count.get(k, 0) >= per):
                continue
            count[k] = count.get(k, 0) + 1
            used.add(a["id"])
            out.append(a["id"])
        return out

    picked = take(hot, 7, 1) + take(hot, 4, 1) + take([a for a in hot if a.get("focus")], 6, 3)
    for c in cats:
        picked += take([a for a in hot if a["category"] == c], 4, 2)
    return picked + [a["id"] for a in sorted(articles, key=lambda a: a["published_at"], reverse=True)[:15]]


def test_first_load_gives_the_same_home_page():
    import random
    from pipeline.config import CATEGORIES
    rnd, cats = random.Random(7), list(CATEGORIES)
    for _ in range(40):
        arts = [{"id": f"{i:016d}", "published_at": (NOW - timedelta(minutes=rnd.randrange(4000))).isoformat(),
                 "fetched_at": "2026-12-08T09:00:00+00:00", "importance": rnd.randint(3, 10), "related": [{}] * rnd.randrange(6),
                 "category": rnd.choice(cats[:3] * 5 + cats), "focus": rnd.random() < .15,
                 "story": rnd.choice(["Xung đột A", "Giá xăng – dầu", "Vụ B", None])} for i in range(900)]
        small = store.first_load({"articles": arts, "categories": CATEGORIES, "updated_at": "x"})
        order = rnd.sample(cats, len(cats))   # người đọc đổi thứ tự chuyên mục yêu thích
        assert _home(small["articles"], order) == _home(arts, order)
        assert small["partial"] and len(small["articles"]) < 400 and sum(n for _, n in small["fetched"]) == 900


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
