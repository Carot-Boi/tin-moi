"""Kiểm thử ảnh xem trước: đọc thẻ og:image, bỏ ảnh của hãng ảnh, tôn trọng báo không cho hiện ảnh."""
from datetime import datetime, timezone

import httpx

from pipeline import extract, fetch, images
from pipeline.config import source_name

CFG = {"enabled": True, "skip_credits": ["Reuters", "AFP", "AP", "Getty Images"], "skip_url": ["logo"]}
SETTINGS = {"images": CFG, "fetch": {"user_agent": "test"}, "site_url": "https://bantinmoi.pages.dev"}


def test_page_image_reads_og_tag_in_any_attribute_order():
    assert images.page_image('<meta content="/a.jpg?x=1&amp;y=2" property="og:image">', "https://b.vn/tin") == "https://b.vn/a.jpg?x=1&y=2"
    assert images.page_image("<meta name='twitter:image' content='https://b.vn/t.jpg'>", "https://b.vn") == "https://b.vn/t.jpg"
    assert images.page_image("<title>x</title>", "https://b.vn") is None


def test_agency_credit():
    names = CFG["skip_credits"]
    assert images.agency_credit("<figcaption>Cảng dầu <b>Reuters</b></figcaption>", names) == "Reuters"
    assert images.agency_credit("<figcaption><span>Scott Bessent</span> <span>Ann (Reuters)</span></figcaption>", names) == "Reuters"
    assert images.agency_credit('<div class="pic-credit"><b>x</b><i>AP</i></div>', names) == "AP"
    assert images.agency_credit("<p>Hiện trường. Ảnh: AFP</p>", names) == "AFP"
    assert images.agency_credit("<p>(Photo by A. B./Getty Images)</p>", names) == "Getty Images"
    assert images.agency_credit("<figcaption>Ảnh: Minh An</figcaption><p>Theo Reuters, giá dầu giảm.</p>", names) is None
    # ảnh chính của báo, ảnh phụ của hãng ảnh → vẫn dùng ảnh chính
    assert images.agency_credit("<figcaption>(Ảnh: X/TTXVN)</figcaption><figcaption>Ảnh: AFP</figcaption>", names) is None
    assert images.agency_credit("<figcaption>(Ảnh: AFP/TTXVN)</figcaption>", names) == "AFP"


def test_usable_url():
    assert images.usable_url("https://b.vn/a.jpg", CFG)
    assert not images.usable_url("http://b.vn/a.jpg", CFG)
    assert not images.usable_url("https://b.vn/Logo-share.png", CFG)
    assert not images.usable_url(None, CFG)


def _run(monkeypatch, items, sources, used=None):
    def handler(req):
        path = req.url.path
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /cam/")
        if path.endswith(".jpg"):
            if "chan" in path:
                return httpx.Response(403)
            return httpx.Response(200, headers={"content-type": "image/jpeg"}, content=b"x")
        name = path.rsplit("/", 1)[-1]
        return httpx.Response(200, text=f'<meta property="og:image" content="https://b.vn/{"chung" if name.startswith("lap") else name}.jpg">')

    real = httpx.Client
    monkeypatch.setattr(images.httpx, "Client", lambda **k: real(transport=httpx.MockTransport(handler), **k))
    return images.find_images(items, sources, SETTINGS, used)


def test_find_images_filters(monkeypatch):
    mk = lambda i, src="b", url=None: {"id": i, "source_id": src, "url": url or f"https://b.vn/{i}"}
    items = [mk("tot"), mk("chan"), mk("lap1"), mk("lap2"), mk("cu"), mk("tat", "off"),
             mk("robots", url="https://b.vn/cam/robots"), mk("gn", url="https://news.google.com/rss/x")]
    out = _run(monkeypatch, items, {"b": {}, "off": {"image": False}}, {"https://b.vn/cu.jpg"})
    assert {k: v["image"] for k, v in out.items()} == {"tot": "https://b.vn/tot.jpg"}   # chặn, lặp lại (logo), đã dùng, nguồn tắt, robots, Google News → bỏ


def test_falls_back_to_related_paper(monkeypatch):
    item = {"id": "chan", "source_id": "b", "url": "https://b.vn/chan",
            "related": [{"source_id": "off", "url": "https://b.vn/x"}, {"source_id": "c", "url": "https://b.vn/khac"}]}
    out = _run(monkeypatch, [item], {"b": {}, "off": {"image": False}, "c": {}})
    assert out == {"chan": {"image": "https://b.vn/khac.jpg", "image_by": {"source_id": "c", "url": "https://b.vn/khac"},
                            "image_small": None}}   # ảnh thử chỉ 1 byte nên không coi là ảnh nhỏ dùng được


def test_small_image_prefers_light_version():
    size = {"/zoom/320_200/a.jpg": 30_000, "/zoom/1200_630/a.jpg": 200_000, "/rss.jpg": 50_000, "/nhe.jpg": 40_000}

    def handler(req):
        n = size.get(req.url.path)
        return httpx.Response(200, headers={"content-type": "image/jpeg"}, content=b"x" * n) if n else httpx.Response(404)

    cfg = {"small_max_kb": 90, "small_rules": [["/zoom/1200_630/", "/zoom/320_200/"]]}
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        f = lambda img, rss=None: images.small_image(img, rss, c, cfg, "https://s.dev")
        assert f("https://b.vn/zoom/1200_630/a.jpg") == "https://b.vn/zoom/320_200/a.jpg"
        assert f("https://b.vn/nang.jpg", "https://b.vn/rss.jpg") == "https://b.vn/rss.jpg"
        assert f("https://b.vn/nhe.jpg") == "https://b.vn/nhe.jpg"
        assert f("https://b.vn/khong-co.jpg") is None


def test_odd_dates_of_vietnamese_papers():
    want = datetime(2026, 12, 24, 3, 34, tzinfo=timezone.utc)
    assert fetch._entry_time({"published": "Thu, 24 Dec 2026 10:34:00 +07"}) == want          # VTV
    assert fetch._entry_time({"published": "12/24/2026 10:34:00\u202fAM"}) == want             # Tuổi Trẻ
    assert fetch._entry_time({"published": "Thu, 24 Dec 2026 10:34:00 +0700"}) == want


def test_publisher_name():
    src = {"gn": {"name": "Báo Việt Nam"}}
    assert source_name({"source_id": "gn", "publisher": "Lao Động"}, src) == "Lao Động"
    assert source_name({"source_id": "gn"}, src) == "Báo Việt Nam"


def test_disabled_makes_no_request(monkeypatch):
    monkeypatch.setattr(extract, "RobotsCache", None)
    assert images.find_images([{"id": "1", "source_id": "b", "url": "https://b.vn/1"}], {}, {"images": {"enabled": False}}) == {}
