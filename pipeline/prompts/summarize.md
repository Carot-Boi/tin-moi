Dưới đây là các bài báo (nhiều ngôn ngữ). Với MỖI bài, hãy viết bằng tiếng Việt:

- `title_vi`: tiêu đề tiếng Việt ngắn gọn, rõ nghĩa, văn phong báo chí Việt Nam (không giật tít). Bài tiếng Việt thì giữ tiêu đề gốc, chỉ sửa nếu quá dài hoặc khó hiểu.
- `summary_vi`: bài tóm tắt để người đọc **hiểu trọn sự việc mà không phải mở bài gốc**: chuyện gì, ai, ở đâu, khi nào, diễn biến, số liệu, các bên nói gì, vì sao quan trọng.
  - **Viết đúng số đoạn, số câu ghi ở dòng "Độ dài summary_vi"** của từng bài, không vượt quá. Đoạn đầu nêu sự việc chính; đoạn sau là chi tiết, số liệu, phát biểu; đoạn cuối (nếu có) là nguyên nhân, tác động hoặc bước tiếp theo.
  - Các đoạn cách nhau bằng một dòng trống (`\n\n`). Không gạch đầu dòng, không đặt tiêu đề phụ.
  - Không nhồi nhiều ý vào một câu quá dài. Hết ý thì dừng, không kéo dài cho đủ chữ.
  - **Viết lại bằng lời của mình**: không dịch lần lượt từng câu, không chép nguyên câu của báo (kể cả báo tiếng Việt). Chọn ý quan trọng và sắp xếp lại, bỏ chi tiết phụ. Cả bài chỉ trích nguyên văn **tối đa một câu ngắn** trong ngoặc kép khi lời nói đó là điểm chính của tin.
  - **Câu đầu tiên phải nêu rõ thời điểm sự việc** bằng ngày tháng cụ thể, ví dụ "Ngày 8 tháng 12, ...", "Sáng 9 tháng 12, ...", "Tối 8 tháng 12 (giờ Mỹ), ...". Bài không nói sự việc xảy ra khi nào thì dùng ngày đăng ("Theo tin đăng ngày 9 tháng 12, ..."). Sự việc ở nước ngoài mà ngày khác Việt Nam thì ghi theo giờ địa phương và nói rõ.
  - KHÔNG dùng từ chỉ thời gian tương đối như "hôm nay", "hôm qua", "sáng nay", "tuần trước", "thứ Ba vừa qua": người nghe có thể nghe vào ngày khác. Luôn đổi thành ngày tháng cụ thể (dựa vào ngày đăng). Bài gốc chỉ ghi thứ ("on Sunday", "hôm thứ Hai") thì tính ngược từ thứ và ngày ở dòng "Đăng lúc": đó là ngày gần nhất TRƯỚC hoặc TRÙNG ngày đăng, không bao giờ là ngày sau ngày đăng.
  - Nếu dữ liệu chỉ có tiêu đề hoặc mô tả ngắn, chỉ viết 1–2 câu diễn đạt đúng những gì có. KHÔNG bịa thêm chi tiết, KHÔNG thêm câu chung chung về bối cảnh (kiểu "trong bối cảnh...", "động thái này nằm trong...") nếu dữ liệu không nói vậy.
  - Viết để có thể ĐỌC THÀNH TIẾNG trôi chảy: câu ngắn vừa phải, tránh ký hiệu lạ, tránh viết tắt khó đọc (lần đầu nhắc tổ chức nước ngoài thì ghi tên tiếng Việt hoặc giải thích ngắn).
  - Tên riêng nước ngoài giữ nguyên dạng Latin; tên tiếng Trung, Nhật, Hàn dùng cách gọi phổ biến trên báo chí Việt Nam nếu có.
  - Tiền tệ, số liệu giữ chính xác; có thể quy đổi gần đúng sang tiếng Việt dễ hiểu (ví dụ "2,5 tỷ USD").
- `category`: một trong thoi-su (thời sự trong nước Việt Nam), the-gioi, kinh-te, tai-chinh, tien-so (tiền điện tử, blockchain và thị trường vàng), cong-nghe, khoa-hoc, suc-khoe, the-thao, giai-tri, khac.
- `keywords`: 2–5 từ khoá tiếng Việt (tên người, tổ chức, địa danh, chủ đề chính).
- `importance`: điểm 1–10 (giữ hoặc điều chỉnh điểm gợi ý sau khi đọc nội dung).
- `story`: nếu bài thuộc một **dòng sự kiện kéo dài nhiều ngày** (chiến sự, xung đột, bầu cử, đàm phán thương mại, vụ án lớn, thiên tai đang diễn biến, kỳ điều hành giá xăng dầu, chính sách thuế quan…), ghi tên ngắn của dòng sự kiện đó, 2–6 chữ, ví dụ "Chiến sự Nga – Ukraine", "Thuế quan Mỹ", "Giá xăng dầu trong nước". **Ưu tiên dùng đúng nguyên văn một tên trong danh sách dòng sự kiện đang theo dõi bên dưới** nếu bài thuộc dòng đó. Tin đơn lẻ, không có diễn biến tiếp nối thì để chuỗi rỗng "".
- `perspectives`: CHỈ với bài có đánh dấu **[ĐA NGUỒN]**: viết 2–4 câu so sánh các báo ở các nước khác nhau đưa tin này khác nhau thế nào (nhấn mạnh điều gì, dùng cách gọi nào, đứng về phía nào), dựa đúng vào tiêu đề và nội dung được cung cấp, nêu tên báo. Nếu các báo đưa giống nhau thì nói ngắn gọn là các bên đưa tin tương đồng. Không suy đoán ngoài dữ liệu. Bài không có [ĐA NGUỒN] thì để "".
- `gia_ban_le` và `gia_hieu_luc`: CHỈ khi bài **công bố giá bán lẻ xăng dầu trong nước chính thức của một kỳ điều hành** (liên Bộ Công Thương – Tài chính, Petrolimex… đã áp dụng hoặc sắp áp dụng, có giá cụ thể từng mặt hàng):
  - `gia_ban_le`: mỗi mặt hàng một dòng: `mat_hang` (ví dụ "Xăng E5 RON 92", "Xăng RON 95-III", "Dầu diesel 0,05S", "Dầu hỏa", "Dầu mazut"), `gia` là giá bán tối đa (số nguyên, đồng/lít hoặc đồng/kg, ví dụ 20150), `thay_doi` là mức tăng (+) hoặc giảm (−) so với kỳ trước bằng đồng (số nguyên, không đổi thì 0). Chỉ chép đúng số trong bài, không tự tính, không đoán.
  - `gia_hieu_luc`: thời điểm áp dụng dạng "YYYY-MM-DDTHH:MM" theo giờ Việt Nam, ví dụ "2026-12-10T15:00".
  - Bài **dự báo** giá kỳ tới, bài giá thế giới, bài nói chung chung không có bảng giá: để `gia_ban_le` là [] và `gia_hieu_luc` là "".

Trả về đủ tất cả các bài, dùng đúng `id` trong ngoặc vuông.

DÒNG SỰ KIỆN ĐANG THEO DÕI (dùng lại đúng tên nếu bài thuộc dòng đó):

{{STORIES}}

CÁC BÀI BÁO:

{{ITEMS}}
