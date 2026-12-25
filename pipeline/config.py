"""Đọc cấu hình và khai báo đường dẫn dùng chung."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
ARTICLES_DIR = DATA_DIR / "articles"
PROMPTS_DIR = ROOT / "pipeline" / "prompts"
WEB_DIR = ROOT / "web"
DIST_DIR = ROOT / "dist"

CATEGORIES = {
    "thoi-su": "Thời sự",
    "the-gioi": "Thế giới",
    "kinh-te": "Kinh tế",
    "tai-chinh": "Tài chính",
    "tien-so": "Tiền số & Vàng",
    "cong-nghe": "Công nghệ",
    "khoa-hoc": "Khoa học",
    "suc-khoe": "Sức khoẻ",
    "the-thao": "Thể thao",
    "giai-tri": "Giải trí",
    "khac": "Khác",
}


def load_settings() -> dict:
    with open(CONFIG_DIR / "settings.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_sources() -> list[dict]:
    with open(CONFIG_DIR / "sources.yaml", encoding="utf-8") as f:
        sources = yaml.safe_load(f) or []
    ids = [s["id"] for s in sources]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"Trùng id nguồn trong sources.yaml: {sorted(dupes)}")
    return [s for s in sources if s.get("enabled", True)]


def source_name(x: dict, sources_by_id: dict) -> str:
    """Tên báo của một tin: báo thật do Google News ghi kèm (`publisher`), không có thì tên nguồn."""
    return x.get("publisher") or sources_by_id.get(x["source_id"], {}).get("name", x["source_id"])


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
