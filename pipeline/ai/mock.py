"""Provider giả để chạy thử pipeline + giao diện mà không tốn hạn mức AI."""
from __future__ import annotations

import random
import re

from .base import AIProvider

_ID_RE = re.compile(r"\[id:([0-9a-f]{16})\]")
_CATS = ["thoi-su", "the-gioi", "kinh-te", "cong-nghe", "khoa-hoc", "suc-khoe", "the-thao", "giai-tri"]


class MockProvider(AIProvider):
    name = "mock"

    def complete_json(self, task: str, system: str, prompt: str, schema: dict) -> dict:
        rnd = random.Random(prompt[:200])
        if task == "digest" and "BÁO CÁO TUẦN" in prompt:
            return {
                "intro": "Chào bạn, đây là báo cáo tuần thử nghiệm.",
                "items": [{"article_id": f"w{k}", "headline": h, "text": f"Nội dung thử của phần {h.lower()}."}
                          for k, h in enumerate(["Giá dầu thế giới", "Giá bán lẻ trong nước", "Sự kiện chính",
                                                 "Tuần tới cần theo dõi"], 1)],
                "focus_items": [],
                "outro": "Hẹn gặp lại tuần sau.",
            }
        if task == "digest":
            ids = re.findall(r"^\[([0-9a-f]{16})\]", prompt, re.MULTILINE)[:8]
            return {
                "intro": "Chào bạn, đây là bản tin thử nghiệm của Tin Mới.",
                "items": [{"article_id": i, "headline": f"Tin thử số {k}", "text": "Nội dung bản tin thử nghiệm."}
                          for k, i in enumerate(ids, 1)],
                "focus_items": [],
                "outro": "Cảm ơn bạn đã lắng nghe.",
            }
        ids = _ID_RE.findall(prompt)
        items = []
        for i in ids:
            m = re.search(rf"\[id:{i}\][^\n]*\n(?:.*\n)*?Tiêu đề: (.+)", prompt)
            title = m.group(1).strip() if m else "Tin thử nghiệm"
            items.append(
                {
                    "id": i,
                    "title_vi": f"[Thử] {title}",
                    "summary_vi": "Đây là bản tóm tắt thử nghiệm do chế độ mock tạo ra. "
                    "Khi chạy thật, Claude sẽ dịch và tóm tắt nội dung bài báo sang tiếng Việt. "
                    "Bạn có thể bấm nút nghe để thử giọng đọc.",
                    "category": rnd.choice(_CATS),
                    "keywords": ["thử nghiệm", "mock"],
                    "importance": rnd.randint(5, 10),
                    "story": rnd.choice(["", "", "Chiến sự Nga – Ukraine", "Thuế quan Mỹ", "Giá xăng dầu trong nước"]),
                    "perspectives": "Thử: các báo đưa tin với cách nhấn mạnh khác nhau." if "[ĐA NGUỒN]" in prompt else "",
                    "gia_hieu_luc": "",
                    "gia_ban_le": [],
                }
            )
        return {"items": items}

    def complete_text(self, task: str, system: str, prompt: str) -> str:
        if task == "digest":  # bước chọn tin của bản tin: lấy 6 tin đầu danh sách A, 2 tin đầu danh sách B
            a, _, b = prompt.partition("B. TIN ")
            pick = lambda txt, n: re.findall(r"^\[([0-9a-f]{16})\]", txt, re.MULTILINE)[:n]
            return "\n".join([f"H|{i}" for i in pick(a, 6)] + [f"X|{i}" for i in pick(b, 2)])
        rnd = random.Random(prompt[:200])
        nums = re.findall(r"^\[(\d+)\]", prompt, re.MULTILINE)
        return "\n".join(
            f"{n}|{rnd.randint(3, 10)}|{rnd.choice(_CATS)}|{rnd.choice([0, 0, 0, max(0, int(n) - 1)])}|{rnd.choice([0, 0, 0, 1])}"
            for n in nums
        )
