"""Bước ③: lấy đoạn nội dung chính của bài (chỉ nguồn cho phép, tôn trọng robots.txt)."""
from __future__ import annotations

import logging
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib import robotparser
from urllib.parse import urlsplit

import httpx
import trafilatura

log = logging.getLogger(__name__)


class RobotsCache:
    def __init__(self, client: httpx.Client, user_agent: str):
        self.client = client
        self.ua = user_agent
        self.cache: dict[str, robotparser.RobotFileParser | None] = {}

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self.cache:
            rp = robotparser.RobotFileParser()
            try:
                r = self.client.get(base + "/robots.txt")
                if r.status_code >= 400:
                    rp = None  # không có robots.txt → cho phép
                else:
                    rp.parse(r.text.splitlines())
            except httpx.HTTPError:
                rp = None
            self.cache[base] = rp
        rp = self.cache[base]
        return True if rp is None else rp.can_fetch(self.ua, url)


def _extract_one(item: dict, client: httpx.Client, robots: RobotsCache | None, max_chars: int) -> None:
    url = item["url"]
    try:
        if robots and not robots.allowed(url):
            log.info("  robots.txt không cho phép: %s", url)
            return
        r = client.get(url)
        r.raise_for_status()
        text = trafilatura.extract(r.text, include_comments=False, include_tables=False, favor_precision=True)
        if text:
            item["content"] = unicodedata.normalize("NFC", text)[:max_chars]
    except Exception as e:  # một bài lỗi không ảnh hưởng bài khác
        log.info("  không lấy được nội dung %s: %s", url, e)


def _extract_with_related(item: dict, sources_by_id: dict, client, robots, max_chars: int) -> None:
    """Đọc bài chính; không đọc được thì đọc bài của báo khác cùng đưa tin (nếu báo đó cho phép)."""
    for c in [item, *(item.get("related") or [])]:
        if not sources_by_id.get(c["source_id"], {}).get("fulltext"):
            continue
        got = {"url": c["url"]}
        _extract_one(got, client, robots, max_chars)
        if got.get("content"):
            item["content"] = got["content"]
            if c is not item:
                item["content_from"] = c["source_id"]
            return


def extract_all(items: list[dict], sources_by_id: dict, settings: dict) -> None:
    cfg = settings["extract"]
    if not cfg.get("enabled"):
        return
    targets = [it for it in items if any(sources_by_id.get(c["source_id"], {}).get("fulltext")
                                         for c in [it, *(it.get("related") or [])])]
    if not targets:
        return
    ua = settings["fetch"]["user_agent"]
    with httpx.Client(headers={"User-Agent": ua}, timeout=cfg.get("timeout_seconds", 10), follow_redirects=True) as client:
        robots = RobotsCache(client, ua) if cfg.get("respect_robots_txt", True) else None
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(lambda it: _extract_with_related(it, sources_by_id, client, robots, cfg["max_chars"]), targets))
    got = sum(1 for it in targets if it.get("content"))
    log.info("Lấy nội dung: %d/%d bài", got, len(targets))
