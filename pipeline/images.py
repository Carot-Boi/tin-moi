"""Ảnh xem trước của bài gốc (thẻ og:image, loại ảnh báo công khai để hiện khi chia sẻ link).

Chỉ lưu ĐỊA CHỈ ảnh, không tải ảnh về: trình duyệt của người đọc lấy ảnh thẳng từ trang báo, có ghi tên báo
và link bài gốc. Bỏ qua khi: nguồn đặt `image: false`, báo không cho trang khác hiện ảnh (không tìm cách lách),
robots.txt không cho đọc bài, ảnh ghi nguồn hãng ảnh (Reuters, AP, AFP, Getty...), hoặc là logo dùng chung.
Tin không có ảnh → web tự dùng hình minh hoạ theo chủ đề (web/minh-hoa.svg).

    python -m pipeline.images --out anh.json     # tìm ảnh cho các tin 3 ngày gần nhất chưa có, ghi ra file
    python -m pipeline.images --apply anh.json   # ghi kết quả vào data/articles
"""
from __future__ import annotations

import html
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

import httpx

log = logging.getLogger(__name__)

_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
# cả khối chú thích, kể cả tên hãng ảnh nằm trong thẻ con: <figcaption>…<span>Tên (REUTERS)</span></figcaption>
_CAPTION = re.compile(r"<figcaption\b[^>]*>(.{0,2000}?)</figcaption>|<[a-z]+[^>]*\bclass=[\"'][^\"']*(?:caption|credit|copyright|photo-?info|media-?info)[^\"']*[\"'][^>]*>(.{0,800}?)</(?:div|p|figure|section|li|td)>", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")
_CREDIT = re.compile(r"\b(?:Ảnh|Nguồn|Photo|Image|Foto)\s*:", re.I)   # "Ảnh: Minh An", "Ảnh minh họa. (Nguồn: ...)"


def page_image(page: str, base_url: str) -> str | None:
    """Địa chỉ ảnh trong thẻ og:image (hoặc twitter:image) của trang."""
    found: dict[str, str] = {}
    for tag in _META.findall(page[:400_000]):
        attrs = {k.lower(): (a or b) for k, a, b in _ATTR.findall(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key in ("og:image", "og:image:url", "twitter:image") and attrs.get("content"):
            found.setdefault(key, attrs["content"])
    for key in ("og:image", "og:image:url", "twitter:image"):
        if key in found:
            return urljoin(base_url, html.unescape(found[key]).strip())
    return None


def agency_credit(page: str, agencies: list[str]) -> str | None:
    """Tên hãng ảnh được ghi trong chú thích ảnh của bài, None nếu không thấy."""
    names = "|".join(re.escape(a) for a in agencies)
    if not names:
        return None
    word = re.compile(rf"(?<!\w)({names})(?!\w)")   # phân biệt hoa thường: "AP" khác "ap"
    captions = [t for t in (html.unescape(_TAG.sub(" ", x or y)).strip() for x, y in _CAPTION.findall(page)) if t]
    # ảnh đầu bài (chính là ảnh xem trước) ghi rõ nguồn khác → dùng được, dù ảnh sau đó là của hãng ảnh
    if captions and _CREDIT.search(captions[0]) and not word.search(captions[0]):
        return None
    for text in captions:
        if m := word.search(text):
            return m.group(1)
    # chú thích viết thẳng trong bài: "Ảnh: AFP", "(Photo by X/Getty Images)"
    plain = re.compile(rf"(?i:Ảnh|Photo|Photograph|Foto|Credit|©)\s*(?i:by|:|von)?[^<\n]{{0,60}}?(?<!\w)({names})(?!\w)")
    m = plain.search(html.unescape(page))
    return m.group(1) if m else None


def usable_url(url: str | None, cfg: dict) -> bool:
    if not url or urlsplit(url).scheme != "https" or len(url) > 600:   # trang https không hiện được ảnh http
        return False
    low = url.lower()
    return not any(s in low for s in cfg.get("skip_url", []))


def _embeddable(url: str, client: httpx.Client, site_url: str) -> bool:
    """Báo có cho trang khác hiện ảnh này không (hỏi đúng như trình duyệt của người đọc sẽ hỏi)."""
    try:
        with client.stream("GET", url, headers={"Referer": site_url.rstrip("/") + "/", "Accept": "image/*"}) as r:
            return (r.status_code == 200 and r.headers.get("content-type", "").startswith("image/")
                    and r.headers.get("cross-origin-resource-policy", "").lower() not in ("same-origin", "same-site"))
    except httpx.HTTPError:
        return False


def _find(item: dict, client: httpx.Client, robots, cfg: dict, site_url: str) -> str | None:
    url = item["url"]
    try:
        if robots and not robots.allowed(url):
            return None
        r = client.get(url)
        if r.status_code != 200:
            return None
        img = page_image(r.text, str(r.url))
        if not usable_url(img, cfg):
            return None
        if who := agency_credit(r.text, cfg.get("skip_credits", [])):
            log.debug("  ảnh của %s, bỏ qua: %s", who, url)
            return None
        return img if _embeddable(img, client, site_url) else None
    except Exception as e:  # một bài lỗi không được làm hỏng cả lượt
        log.debug("  không lấy được ảnh %s: %s", url, e)
        return None


def small_image(img: str, feed_image: str | None, client: httpx.Client, cfg: dict, site_url: str) -> str | None:
    """Bản nhẹ của ảnh để hiện trong danh sách: bản nhỏ báo có sẵn, ảnh trong RSS, hoặc chính ảnh đó nếu đã nhẹ."""
    tries = [img.replace(a, b) for a, b in cfg.get("small_rules", []) if a in img]
    if usable_url(feed_image, cfg):
        tries.append(feed_image)
    limit = cfg.get("small_max_kb", 90) * 1024
    for url in dict.fromkeys([*tries, img]):
        try:
            with client.stream("GET", url, headers={"Referer": site_url.rstrip("/") + "/", "Accept": "image/*"}) as r:
                if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
                    continue
                size = 0
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > limit:
                        break
                if 1024 < size <= limit:
                    return url
        except httpx.HTTPError:
            continue
    return None


def find_images(items: list[dict], sources_by_id: dict, settings: dict, used: set[str] | None = None) -> dict[str, dict]:
    """{mã tin: {"image": địa chỉ ảnh, "image_small": bản nhẹ, "image_by": None hoặc báo khác có ảnh {source_id, url}}}.

    Bài chính không có ảnh dùng được thì thử các báo cùng đưa tin (`related`).
    `used`: ảnh đã gặp ở tin khác; ảnh lặp lại thường là logo của báo nên bỏ."""
    cfg = settings.get("images") or {}
    if not cfg.get("enabled"):
        return {}
    from .extract import RobotsCache

    def allowed(c: dict) -> bool:
        return sources_by_id.get(c["source_id"], {}).get("image", True) and urlsplit(c["url"]).hostname != "news.google.com"

    todo = [(it, [c for c in [it, *(it.get("related") or [])] if allowed(c)][: 1 + cfg.get("try_related", 3)]) for it in items]
    todo = [(it, cands) for it, cands in todo if cands]
    if not todo:
        return {}
    ua, used = settings["fetch"]["user_agent"], used or set()

    site = settings.get("site_url", "")

    def one(cands: list[dict]) -> tuple[str, dict, str | None] | None:
        for c in cands:
            img = _find(c, client, robots, cfg, site)
            if img and img not in used:
                return img, c, small_image(img, c.get("feed_image"), client, cfg, site)
        return None

    with httpx.Client(headers={"User-Agent": ua}, timeout=cfg.get("timeout_seconds", 10), follow_redirects=True) as client:
        robots = RobotsCache(client, ua)
        with ThreadPoolExecutor(max_workers=6) as pool:
            found = list(pool.map(lambda t: one(t[1]), todo))
    count: dict[str, int] = {}
    for hit in found:
        if hit:
            count[hit[0]] = count.get(hit[0], 0) + 1
    out = {}
    for (it, _), hit in zip(todo, found):
        if hit and count[hit[0]] == 1:
            img, c, small = hit
            by = {k: c[k] for k in ("source_id", "url", "publisher") if c.get(k)}
            out[it["id"]] = {"image": img, "image_by": None if c is it else by, "image_small": small}
    log.info("  %d/%d tin có ảnh dùng được", len(out), len(items))
    return out


def main() -> None:
    import argparse

    from . import store
    from .config import ARTICLES_DIR, load_settings, load_sources

    p = argparse.ArgumentParser()
    p.add_argument("--out")
    p.add_argument("--apply")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if args.out:
        arts = [a for a in store._recent_day_articles(3) if not a.get("image")]
        found = find_images(arts, {s["id"]: s for s in load_sources()}, load_settings())
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(found, f)
    if args.apply:
        with open(args.apply, encoding="utf-8") as f:
            found = json.load(f)
        n = 0
        for path in sorted(ARTICLES_DIR.glob("*.json"), reverse=True)[:4]:
            arts = store._read(path, [])
            hit = [a for a in arts if a["id"] in found and not a.get("image")]
            for a in hit:
                a.update(found[a["id"]])
            if hit:
                store._write(path, arts)
                n += len(hit)
        print(f"Đã ghi {n} ảnh")


if __name__ == "__main__":
    main()
