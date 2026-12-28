# Tin Mới: tổng hợp & dịch tin tức hằng ngày

**Đọc `docs/PHUONG-AN.md` trước khi làm bất cứ việc gì** (tiến độ mới nhất: `docs/BAO-CAO.md`; hướng dẫn cho người dùng: `docs/HUONG-DAN.md` — cập nhật khi thêm tính năng). File đó chứa mục tiêu, kiến trúc, các quyết định đã chốt, cấu trúc thư mục, data model và lộ trình.

## Tóm tắt nhanh
- Web PWA tĩnh trên Cloudflare Pages, dự án `bantinmoi` → https://bantinmoi.pages.dev (công khai, không khoá). Repo: github.com/Carot-Boi/tin-moi (**công khai** từ 09/12/2026 để Actions chạy miễn phí không giới hạn, không ăn phút của các kho riêng tư cây xăng; không bao giờ đưa thông tin dự án cây xăng hay email người dùng vào kho này, commit bằng email noreply đã đặt trong git config). Bộ hẹn giờ dự phòng: Cloudflare Worker `tin-moi-hen-gio` (`worker/`) bấm chạy workflow khi lịch GitHub trễ, cần secret `DISPATCH_TOKEN`.
- Pipeline Python chạy theo lịch trên GitHub Actions: RSS → loại trùng → Claude chấm điểm, dịch, tóm tắt tiếng Việt → JSON trong `data/` → deploy.
- AI gọi qua gói Claude Pro (`claude -p`, token `CLAUDE_CODE_OAUTH_TOKEN`); lớp `pipeline/ai/` phải giữ khả năng đổi sang Anthropic API bằng cấu hình.
- Đọc tiếng Việt bằng Web Speech API của trình duyệt; giọng tự nhiên là VieNeu-TTS (`pipeline/voice.py`, giọng "Hải Đăng", thư viện trong `requirements-tts.txt` chỉ cài khi cần): podcast bản tin sáng/tối (`pipeline/podcast.py`) và giọng từng tin do kho công khai `Carot-Boi/tin-moi-giong` đọc sẵn ngay sau mỗi lượt lấy tin (Worker `tin-moi-hen-gio` xem 2 phút/lần rồi bấm chạy, dự phòng 30 phút/lần; chia tối đa 6 máy; bản sao voice.py + make_voices.py → GitHub Pages, địa chỉ ở `tts.server`; commit ở đó bằng tin-moi-bot, không dùng email người dùng). Hugging Face Space cần gói PRO nên không dùng. Không dùng edge-tts (giả làm trình duyệt Edge). MP3 podcast không lưu git: tải lại từ site_url mỗi lần chạy.
- Mục theo dõi riêng `focus` (đang là Xăng dầu) trong `config/settings.yaml`: Claude gắn cờ khi chấm điểm (`số|điểm|chủ_đề|trùng|tc`), bài lưu trường `focus`. Bản tin chọn 5–10 tin nóng + góc xăng dầu, đọc lại bài gốc để viết kỹ (pipeline/digest.py, prompts digest_pick.md + digest.md).
- Mục ⛽ có bảng giá (`pipeline/market.py` → `data/market.json`: Brent/WTI FRED, tỷ giá Vietcombank, giá bán lẻ đọc từ thông báo của Bộ Công Thương moit.gov.vn, dự phòng là Claude đọc từ bài báo qua trường `gia_ban_le` khi tóm tắt) và báo cáo tuần Chủ nhật (`digest.make_weekly`, prompt weekly.md, file `<ngày>-tuan`). Bước tóm tắt còn ghi `story` (dòng thời gian, `data/stories.json` không lưu git) và `perspectives` (tin ≥3 báo ở ≥2 nước). Cập nhật mỗi giờ (phút 07).
- Giá trực tiếp do trình duyệt tự hỏi sàn (`web/gia.js`: Binance → OKX → Bybit; dầu BZ/CL, vàng XAU, 12 đồng tiền số; vàng SJC/PNJ; SJC chặn máy chủ GitHub nên pipeline chỉ lấy PNJ, có cả giá vàng miếng SJC), app.js chỉ đặt `[data-q]` vào trang. Mục `tien-so` (Tiền số & Vàng) lọc bằng `moneyHit`. Giá thành phẩm thế giới lấy từ thông báo của Bộ Công Thương (`market.parse_world`, trường `world` mỗi kỳ); không lấy Platts (dữ liệu bản quyền). Màu: xanh tăng, đỏ giảm. Thử: `node --test tests/gia.test.mjs`.
- Tự kiểm tra web ngày 2 lần: `pipeline/check.py` + workflow `kiem-tra.yml`, hỏng thì mở Issue nhãn `web-hong` (GitHub gửi email). Người dùng nói "web báo lỗi" → đọc Issue đó trước. Tìm tin cũ dùng `data/tim/<thứ Hai>.json` tạo khi build.
- Thông báo điện thoại: `pipeline/notify.py` → `data/thong-bao.json` → Worker `push/` (Web Push, Durable Object; thử bằng `node --test tests/push.test.mjs`; bộ hẹn giờ: `tests/hen-gio.test.mjs`). `wrangler.toml` ở thư mục gốc là cấu hình của Pages; deploy `push/` trước khi đổi binding.
- Mở web nhanh: `store.first_load` → `data/dau.json` (chỉ các tin trang nhất cần, ~1/6 dung lượng), hiện ngay rồi web tải ngầm `latest.json`. Đổi số tin trong `viewHome` (web/app.js) thì đổi số trong `first_load`; kiểm thử `test_first_load_gives_the_same_home_page`.
- Tin chỉ có tiêu đề (Google News: Reuters, AP, CNN…) bị bỏ, trừ điểm ≥ `select.title_only_min` (ghi `brief`, web hiện "Tin nhanh"); khi có báo `fulltext` đưa cùng sự kiện thì `store.rewrites` viết lại đầy đủ, giữ nguyên mã tin. `summary_vi` nhiều đoạn, cách nhau `\n\n`, viết lại bằng lời của mình, không chép bài.
- Ảnh trong tin (`pipeline/images.py`, trường `image` + `image_by`): chỉ lưu địa chỉ ảnh xem trước (og:image), không bao giờ tải ảnh báo về kho; không lách khi báo chặn (giữ Referer mặc định); bỏ ảnh của hãng ảnh. Không có ảnh thì web dùng `web/minh-hoa.svg`.
- Build trên Windows cũng cần `-X utf8`. Chạy `--provider mock` không tạo podcast (thêm `--podcast on` để thử). Tạo podcast thử trên máy sẽ ghi trường `audio` vào `data/digests/*.json`: phải `git checkout -- data/digests` trước khi commit.

## Lệnh thường dùng (Windows)
- Chạy thử không gọi AI: `.venv\Scripts\python -X utf8 -m pipeline.main --provider mock --max-items 15`
- Chạy thật ít tin: `.venv\Scripts\python -X utf8 -m pipeline.main --max-items 5`
- Build + xem web: `.venv\Scripts\python -X utf8 -m pipeline.build` rồi preview `tin-moi-web` (http://localhost:8000)
- Trên Windows phải có `-X utf8` (console mặc định không in được tiếng Việt).
- Kiểm thử: `.venv\Scripts\python -m pytest -q` (chạy sau mỗi thay đổi pipeline).
- Chạy thật tốn hạn mức gói Pro của người dùng: thử bằng `--provider mock` trước, chạy thật với `--max-items` nhỏ.

## Quy ước
- Giao tiếp với người dùng bằng **tiếng Việt**.
- Cấu hình (nguồn tin, model, tần suất) nằm trong `config/`, prompt nằm trong `pipeline/prompts/`. Không viết cứng trong code.
- Chỉ lưu tóm tắt + link gốc, không lưu toàn văn, không vượt paywall.
- Không đưa token/khoá vào code hay commit; chỉ dùng GitHub Secrets.
- Có quyết định mới → cập nhật mục "Nhật ký quyết định" và roadmap trong `docs/PHUONG-AN.md`.
