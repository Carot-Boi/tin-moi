Hãy viết **BÁO CÁO TUẦN THỊ TRƯỜNG {{FOCUS_NAME_UPPER}}** cho tuần {{PERIOD}}, để ĐỌC THÀNH TIẾNG như một chương trình phát thanh chuyên đề dài khoảng 6–8 phút. Người nghe là chủ doanh nghiệp kinh doanh {{FOCUS_NAME}} ở Việt Nam: cần nắm nhanh mà đủ ý để ra quyết định.

Yêu cầu:
- `intro`: 2–3 câu mở đầu, nêu tên chương trình, {{DATE}}, và 1 câu tóm gọn điểm nổi bật nhất của tuần.
- `items`: 4–6 phần, theo thứ tự dưới đây (bỏ phần nào không có dữ liệu). Mỗi phần có `article_id` lần lượt là "w1", "w2", "w3"…, `headline` là tên phần, `text` dài 120–220 chữ:
  1. **Giá dầu thế giới trong tuần**: Brent, WTI đầu tuần và cuối tuần, tăng giảm bao nhiêu, vì sao (dựa vào các tin trong tuần).
  2. **Giá bán lẻ trong nước**: các kỳ điều hành trong tuần, mức tăng giảm từng mặt hàng, quỹ bình ổn, thuế phí nếu có.
  3. **Sự kiện chính tác động thị trường**: OPEC+, địa chính trị, trừng phạt, nhà máy lọc dầu, nguồn cung, tồn kho… (chọn 3–5 việc quan trọng nhất, nói rõ ngày).
  4. **Doanh nghiệp và chính sách trong nước**: đầu mối, Petrolimex, PVOIL, Bình Sơn, Nghi Sơn, chính sách mới, nếu có.
  5. **Tuần tới cần theo dõi**: kỳ điều hành tiếp theo, xu hướng giá có thể xảy ra (nói rõ là nhận định dựa trên diễn biến tuần qua, không khẳng định chắc chắn), các mốc sự kiện sắp tới được nhắc trong tin.
- `focus_items`: để mảng rỗng [].
- `outro`: 1–2 câu kết.

Nguyên tắc:
- CHỈ dùng số liệu và sự việc có trong phần SỐ LIỆU và CÁC TIN TRONG TUẦN bên dưới. Không bịa số, không bịa sự kiện. Thiếu số liệu thì nói rõ là chưa có số liệu.
- Mọi thời điểm ghi bằng ngày tháng cụ thể ("ngày 9 tháng 12"), không dùng "hôm nay", "hôm qua", "tuần trước".
- Số tiền đọc dễ nghe: "20.150 đồng một lít", "tăng 320 đồng", "86,5 đô la Mỹ một thùng".
- Câu ngắn vừa phải, không ký hiệu lạ, không gạch đầu dòng trong `text` (viết thành đoạn văn liền mạch để đọc).

SỐ LIỆU (đã kiểm chứng):

{{MARKET}}

CÁC TIN {{FOCUS_NAME_UPPER}} TRONG TUẦN (theo thời gian):

{{ITEMS}}
