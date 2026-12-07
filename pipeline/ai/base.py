from __future__ import annotations

import json
import re


class AIError(RuntimeError):
    """Lỗi khi gọi AI (xác thực, hạn mức, kết quả không hợp lệ...)."""


class AIProvider:
    """Giao diện chung.

    task: "rank" | "summarize" — provider tự chọn model phù hợp theo cấu hình.
    Trả về dict đúng theo JSON schema.
    """

    name = "base"

    def __init__(self, cfg: dict):
        self.cfg = cfg

    def complete_json(self, task: str, system: str, prompt: str, schema: dict) -> dict:
        raise NotImplementedError

    def complete_text(self, task: str, system: str, prompt: str) -> str:
        """Trả về văn bản thô (dùng cho định dạng gọn, ít token như bước chấm điểm)."""
        raise NotImplementedError


_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_json_text(text: str) -> dict:
    """Đọc JSON từ văn bản model trả về (bỏ ```json ... ``` nếu có)."""
    cleaned = _FENCE_RE.sub("", text.strip())
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise AIError(f"Kết quả không phải JSON: {text[:200]}")
