"""Gọi Claude qua Claude Code CLI (`claude -p`), dùng hạn mức gói Pro/Max.

Xác thực:
- Trên máy cá nhân: đã đăng nhập Claude Code (`claude` → /login).
- Trên GitHub Actions: biến môi trường CLAUDE_CODE_OAUTH_TOKEN (tạo bằng `claude setup-token`).
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from .base import AIError, AIProvider, parse_json_text

log = logging.getLogger(__name__)


class ClaudeCLIProvider(AIProvider):
    name = "claude_cli"

    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self.bin = shutil.which("claude")
        if not self.bin:
            raise AIError("Không tìm thấy lệnh `claude`. Cài: npm install -g @anthropic-ai/claude-code")
        # chạy trong thư mục tạm để không nạp CLAUDE.md của dự án vào prompt
        self.workdir = tempfile.mkdtemp(prefix="tinmoi-claude-")

    def _run(self, task: str, system: str, prompt: str, schema: dict | None) -> dict:
        model = self.cfg.get(f"cli_model_{task}", "sonnet")
        effort = self.cfg.get(f"cli_effort_{task}")
        # system prompt qua file để tránh lỗi ký tự/xuống dòng khi truyền tham số trên Windows
        sys_file = Path(self.workdir) / f"system-{task}.md"
        sys_file.write_text(system, encoding="utf-8")
        cmd = [
            self.bin,
            "-p",
            "--model", model,
            *(["--effort", effort] if effort else []),
            "--output-format", "json",
            "--tools", "",
            "--system-prompt-file", str(sys_file),
            *(["--json-schema", json.dumps(schema, ensure_ascii=False)] if schema else []),
            *self.cfg.get("cli_extra_args", []),
        ]
        try:
            proc = subprocess.run(
                cmd,
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=self.cfg.get("timeout_seconds", 420),
                cwd=self.workdir,
            )
        except subprocess.TimeoutExpired as e:
            raise AIError(f"claude -p quá thời gian ({e.timeout}s)") from e

        out_text = (proc.stdout or "").strip()
        if not out_text:
            raise AIError(f"claude -p không trả kết quả (mã {proc.returncode}): {proc.stderr[:300]}")
        try:
            out = json.loads(out_text)
        except json.JSONDecodeError as e:
            raise AIError(f"Không đọc được kết quả claude -p: {out_text[:300]}") from e

        if out.get("is_error"):
            raise AIError(f"claude -p báo lỗi: {out.get('result') or out.get('terminal_reason')}")

        usage = out.get("usage") or {}
        models = ",".join(out.get("modelUsage") or {}) or model
        log.info(
            "  claude %s/%s: %ss, ra %s token",
            task, models, round((out.get("duration_ms") or 0) / 1000, 1), usage.get("output_tokens"),
        )
        return out

    def complete_json(self, task: str, system: str, prompt: str, schema: dict) -> dict:
        out = self._run(task, system, prompt, schema)
        structured = out.get("structured_output")
        if isinstance(structured, dict):
            return structured
        return parse_json_text(out.get("result") or "")

    def complete_text(self, task: str, system: str, prompt: str) -> str:
        return self._run(task, system, prompt, None).get("result") or ""
