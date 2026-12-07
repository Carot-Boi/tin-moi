"""Gọi Claude qua Anthropic API (cần API key: biến môi trường ANTHROPIC_API_KEY
hoặc đăng nhập `ant auth login`). Dùng khi chuyển khỏi gói Pro.

Cài thêm: pip install anthropic
"""
from __future__ import annotations

import logging

from .base import AIError, AIProvider, parse_json_text

log = logging.getLogger(__name__)


class AnthropicAPIProvider(AIProvider):
    name = "anthropic_api"

    def __init__(self, cfg: dict):
        super().__init__(cfg)
        try:
            import anthropic
        except ImportError as e:
            raise AIError("Chưa cài thư viện anthropic: pip install anthropic") from e
        self.anthropic = anthropic
        self.client = anthropic.Anthropic()

    def _run(self, task: str, system: str, prompt: str, schema: dict | None) -> str:
        model = self.cfg.get(f"api_model_{task}", "claude-haiku-5-5")
        output_config = {"effort": "low"}
        if schema:
            output_config["format"] = {"type": "json_schema", "schema": schema}
        try:
            with self.client.messages.stream(
                model=model,
                max_tokens=32000,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config=output_config,
            ) as stream:
                response = stream.get_final_message()
        except self.anthropic.APIError as e:
            raise AIError(f"Anthropic API lỗi: {e}") from e

        if response.stop_reason == "refusal":
            raise AIError("Model từ chối xử lý lô này (refusal)")
        if response.stop_reason == "max_tokens":
            raise AIError("Kết quả bị cắt do max_tokens — giảm kích thước lô")
        log.info("  api %s/%s: vào %s, ra %s token", task, model,
                 response.usage.input_tokens, response.usage.output_tokens)
        return next((b.text for b in response.content if b.type == "text"), "")

    def complete_json(self, task: str, system: str, prompt: str, schema: dict) -> dict:
        return parse_json_text(self._run(task, system, prompt, schema))

    def complete_text(self, task: str, system: str, prompt: str) -> str:
        return self._run(task, system, prompt, None)
