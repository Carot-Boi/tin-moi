# BÁO CÁO TIẾN ĐỘ: DỰ ÁN "TIN MỚI"

> Cập nhật 08/12/2026 · Người thực hiện: Claude · Trạng thái: **Đang chạy trên cloud**: GitHub Actions cập nhật mỗi 2 giờ, web công khai tại **https://bantinmoi.pages.dev**.

---

## 1. Tóm tắt nhanh

| Hạng mục | Kết quả |
|---|---|
| Nguồn tin | **26 báo** đã kiểm tra hoạt động: 6 Việt Nam, 15 quốc tế tiếng Anh, 5 tiếng Pháp/Tây Ban Nha/Đức/Trung/Nhật |
| Dịch + tóm tắt | Claude (gói Pro) dịch sang tiếng Việt tự nhiên, giữ đúng số liệu và tên riêng; tin chỉ có tiêu đề thì tóm tắt ngắn, không bịa thêm |
| Gộp tin trùng | Cùng một sự kiện ở nhiều báo → **1 thẻ** kèm "Cùng đưa tin: BBC · AP…". Lượt chạy thật đầu tiên gộp được 53 tin trùng |
| Bản tin để nghe | **Bản tin sáng/tối** viết kiểu phát thanh, 6–10 tin, dài khoảng 4–6 phút |
| Nghe đọc | Đọc tiếng Việt bằng giọng có sẵn của máy; đọc liên tục, tua, đổi tốc độ, giữ màn hình sáng |
| Thiết bị | Web PWA: máy tính + điện thoại, cài lên màn hình chính, xem offline |
| Tốc độ | Lượt đầu ~4 phút; **các lượt cập nhật ~1–2 phút** |
| Chi phí | **0 đồng** ngoài gói Pro (GitHub, Cloudflare đều miễn phí) |
| Kiểm thử | 8 unit test đạt; chạy thật 5 lượt với Claude; thử giao diện trên khung máy tính và điện thoại |

---

## 2. Những gì đã xây dựng

### 2.1 Pipeline lấy tin (Python, `pipeline/`)
```
① Đọc RSS 26 báo (song song, thử lại khi lỗi mạng hoặc 429)
② Chuẩn hoá URL, bỏ tin cũ hơn 24 giờ, bỏ tin đã xử lý, bỏ tiêu đề gần giống
④ Claude chấm điểm 1–10, phân chủ đề, đánh dấu tin trùng sự kiện
   (so cả với ~80 bài đã đăng trong 36 giờ qua)
   → mỗi sự kiện chọn 1 bài đại diện, tối đa 25 bài/lượt, tối đa 4 bài/báo
③ Lấy đoạn nội dung chính của bài (chỉ báo cho phép, tôn trọng robots.txt)
⑤ Claude dịch + tóm tắt tiếng Việt (văn phong đọc được thành tiếng)
⑥ Claude viết bản tin sáng/tối (theo khung giờ)
⑥ (bổ sung) Bản tin 2 bước: chọn 5–10 tin nóng + góc xăng dầu → đọc lại bài gốc → viết kỹ từng tin
⑥b Đọc bản tin thành podcast MP3 giọng Hải Đăng (VieNeu-TTS mã nguồn mở), có mục lục
⑦ Lưu JSON: tin theo ngày (90 ngày), latest.json cho web, tình trạng từng nguồn
⑧ Build web tĩnh → deploy Cloudflare Pages
```
- **Lớp AI đổi được bằng một dòng cấu hình:** `claude_cli` (gói Pro, đang dùng), `anthropic_api` (khi cần mua API), `mock` (chạy thử không tốn hạn mức).
- **Chịu lỗi:** một báo lỗi không ảnh hưởng báo khác; một lô AI lỗi được thử lại; tin được chọn mà dịch lỗi sẽ được làm lại ở lượt sau; web vẫn hiện tin cũ nếu pipeline lỗi.

### 2.2 Web app (`web/`, HTML/CSS/JS thuần, không cần build)
- **Tab ⛽ Xăng dầu**: gom tin thị trường xăng dầu và tin liên quan (Claude đánh dấu), có 3 nguồn chuyên đề.
- **Bản tin để nghe** ở đầu trang: **podcast MP3 giọng tự nhiên** (tua, tải MP3, nghe khi tắt màn hình), dự phòng giọng máy, xem nội dung, chọn bản tin trước.
- **Lọc:** chủ đề · ⭐ Theo dõi từ khoá · 🆕 Mới từ lần trước · 🔖 Đã lưu · tìm kiếm không dấu · chọn ngày (lưu trữ).
- **Sắp xếp "Nổi bật"** = điểm quan trọng + độ mới + số báo cùng đưa; hoặc "Mới nhất".
- **Thẻ tin:** tiêu đề Việt + tiêu đề gốc, nhãn Mới/⭐/Nổi bật, "Cùng đưa tin" có cờ và link từng báo, nút Nghe / Lưu / Chia sẻ / Bài gốc, tin đã xem nhạt màu.
- **Thanh đọc:** đổi tốc độ nhanh, ⏮ ⏯ ⏭ ⏹, tự cuộn tới tin đang đọc, giữ màn hình sáng, phím tắt.
- **Cài đặt:** chọn giọng, tốc độ, từ khoá theo dõi, cỡ chữ (4 mức), sáng/tối, **tình trạng 26 nguồn và lần chạy gần nhất**.
- **PWA:** cài lên màn hình chính, xem offline, tự nhận bản giao diện mới.

### 2.3 Tự động hoá (`.github/workflows/`)
- `update.yml`: chạy **mỗi 2 giờ** (và khi bấm chạy tay) → pipeline → commit dữ liệu → deploy Cloudflare Pages.
- `test.yml`: khi sửa code thì chạy unit test và thử pipeline ở chế độ mock.

### 2.4 Tài liệu
| File | Nội dung |
|---|---|
| [`docs/HUONG-DAN.md`](HUONG-DAN.md) | **Hướng dẫn sử dụng + đưa lên cloud từng bước + xử lý sự cố** |
| [`docs/PHUONG-AN.md`](PHUONG-AN.md) | Phương án tổng thể, kiến trúc, nhật ký quyết định, lộ trình |
| [`README.md`](../README.md) | Tóm tắt kỹ thuật cho người phát triển |
| [`CLAUDE.md`](../CLAUDE.md) | Ghi chú cho Claude ở các phiên làm việc sau |

Code đã được **commit vào git trên máy** (nhánh `main`), sẵn sàng đẩy lên GitHub.

---

## 3. Kết quả chạy thật (07/12/2026)

| Lượt | Tin mới | Chấm điểm | Tóm tắt | Thời gian |
|---|---|---|---|---|
| Lượt đầu (dữ liệu trống) | 362 | 2 lô, ~45 giây | 25 tin, 3 lô | 4 phút 22 giây |
| Lượt cập nhật 1 | 22 | ~7 giây | 5 tin (7 tin trùng bài đã đăng → gắn vào bài cũ) | 47 giây |
| Lượt cập nhật 2 + bản tin tối | 15 | ~9 giây | 5 tin + bản tin 10 tin | 2 phút 9 giây |

Ví dụ chất lượng:
- *"Tesla và SpaceX hủy đàm phán sáp nhập quy mô lớn"*: tóm tắt đầy đủ định giá, phản ứng cổ phiếu (−8,7% / +1,2%); gộp kèm 4 báo khác.
- *Bản tin tối 07/12*: mở đầu nêu 3 điểm nhấn, chuyển ý tự nhiên ("Chuyển qua tin trong nước…", "Sang tin công nghệ…"), số liệu viết để đọc ("1.000 tỷ đô la Mỹ", "8,7 phần trăm").

---

## 4. Vấn đề phát hiện & đã xử lý

| Vấn đề | Cách xử lý |
|---|---|
| Bước chấm điểm lúc đầu mất **6 phút, ~36.000 token** | Bí danh `haiku` của CLI là Haiku 4.5 (bỏ qua mức effort, suy nghĩ rất lâu). Chuyển sang Sonnet + effort thấp, trả lời dạng dòng gọn → **~20 giây, ~2.000 token** |
| Cùng sự kiện lặp ở nhiều thẻ | Claude đánh dấu tin trùng ngay khi chấm điểm (gần như không tốn thêm) + so với bài đã đăng |
| Tóm tắt thêm câu chung chung khi bài chỉ có tiêu đề | Siết prompt, giảm ưu tiên các nguồn chỉ có tiêu đề (qua Google News) |
| Dấu tiếng Việt bị lệch ở tiêu đề ("khiế n") | Font Georgia thiếu chữ Việt có dấu kép → đổi font; chuẩn hoá Unicode NFC |
| Trình duyệt giữ giao diện cũ sau cập nhật | Service worker tải bản mới khi cài, trang tự tải lại một lần |
| The Guardian chặn (403), CNN/NHK ngừng RSS, CafeF 404 | Loại khỏi danh sách; Reuters/AP/CNN/Kyodo lấy qua Google News RSS |
| Al Jazeera không cho lấy nội dung (robots.txt) | Tôn trọng: chỉ dùng tiêu đề + mô tả trong RSS |

---

## 5. Hạn chế còn lại & rủi ro

| Hạn chế | Mức độ | Ghi chú |
|---|---|---|
| ~~Chưa chạy trên cloud~~ | Xong 08/12 | Lần chạy cloud đầu tiên: 357 tin, tóm tắt 25, bản tin tối, 101 giây |
| Trang để công khai | Theo lựa chọn | Chỉ có tin tóm tắt; muốn khoá thì xem HUONG-DAN, Bước 4 |
| Mức tiêu hao hạn mức gói Pro chưa đo được | Trung bình | Khoảng 25–40 lần gọi Claude mỗi ngày. Theo dõi vài ngày đầu; nếu ảnh hưởng việc chat thì giãn lịch hoặc giảm số tin |
| Google News đôi khi trả 429 | Thấp | Đã có thử lại; nguồn lỗi được bỏ qua, lượt sau tự lấy lại |
| Giọng đọc từng tin phụ thuộc thiết bị | Thấp | Bản tin sáng/tối đã có podcast giọng tự nhiên (08/12); nút 🔊 từng tin vẫn dùng giọng máy |
| Nút loa giọng tự nhiên có độ trễ | Thấp | Tin mới có giọng Hải Đăng sau ~30–60 phút (kho tin-moi-giong đọc sẵn); trước đó dùng giọng máy |
| Điện thoại có thể dừng đọc khi tắt màn hình (giọng máy) | Thấp | Podcast MP3 nghe được khi tắt màn hình; giọng máy vẫn cần giữ màn hình sáng |
| Token `claude setup-token` có thời hạn | Thấp | Hết hạn thì tạo lại (HUONG-DAN, Phần E) |
| Từ khoá theo dõi, tin đã lưu lưu riêng trên từng thiết bị | Thấp | Muốn đồng bộ cần Cloudflare KV/D1 (giai đoạn sau) |
| Tin thiên về thế giới (17/25 ở lượt đầu) | Tuỳ sở thích | Chỉnh tiêu chí trong `pipeline/prompts/rank.md` hoặc trọng số nguồn |
| Dữ liệu ngày 07/12 còn 1 cặp tin Tesla/SpaceX trùng | Không đáng kể | Sinh ra trước khi có bản sửa; các lượt sau không còn |

---

## 6. Việc tiếp theo

**Việc của bạn (khi thức dậy):**
1. Đọc [HUONG-DAN.md, Phần B](HUONG-DAN.md#b-đưa-lên-cloud-làm-một-lần-khoảng-30-phút) → tạo repo GitHub `tin-moi` (Private) + tài khoản Cloudflare.
2. Báo Claude để đẩy code lên và kiểm tra lần chạy đầu trên cloud. Các token bạn tự dán vào GitHub Secrets.
3. Cài app lên điện thoại, thêm vài từ khoá theo dõi, nghe thử bản tin sáng.

**Đề xuất nâng cấp (theo thứ tự giá trị):**
1. ~~Podcast MP3 giọng tự nhiên~~ ✅ xong 08/12/2026.
2. **Bot Telegram**: gửi bản tin sáng và tin nóng theo từ khoá vào điện thoại.
3. **Trang sự kiện / đa góc nhìn**: với sự kiện nhiều báo đưa, so sánh báo Việt Nam, phương Tây, Trung Quốc… đưa tin khác nhau thế nào.
4. **Đồng bộ từ khoá & tin đã lưu** giữa điện thoại và máy tính (Cloudflare D1).
5. **Hỏi đáp với AI về tin tức** ngay trên web (cần Anthropic API, ước tính vài USD/tháng).
6. Báo cáo tuần (Chủ nhật), dòng thời gian sự kiện dài ngày.
