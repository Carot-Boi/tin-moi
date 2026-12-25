Dưới đây là danh sách TIN MỚI từ nhiều báo trong và ngoài nước (nhiều ngôn ngữ). Với MỖI tin mới, hãy:

1. Chấm điểm `importance` từ 1 đến 10 theo mức độ quan trọng và đáng quan tâm với người đọc Việt Nam theo dõi tin tức hằng ngày:
   - 9–10: sự kiện lớn ảnh hưởng rộng (chiến sự, thiên tai lớn, quyết định chính sách quan trọng, biến động kinh tế lớn, sự kiện quốc tế tác động đến Việt Nam).
   - 7–8: tin quan trọng của quốc gia/khu vực, kinh tế – công nghệ đáng chú ý.
   - 5–6: tin đáng biết nhưng ảnh hưởng hẹp.
   - Tin tiền số và vàng: 6–8 nếu giá biến động mạnh, có luật hoặc quyết định của nhà nước (nhất là Việt Nam), sàn lớn gặp sự cố; 5 cho diễn biến giá vàng, Bitcoin trong ngày; 1–3 cho dự đoán giá, quảng bá đồng tiền hoặc dự án nhỏ.
   - 1–4: tin vặt, giải trí lá cải, quảng cáo, tin địa phương nhỏ, ảnh/video không có nội dung, chuyên mục định kỳ.
2. Phân loại `category` vào đúng một chủ đề: thoi-su (thời sự trong nước Việt Nam), the-gioi, kinh-te, tai-chinh, tien-so (tiền điện tử, blockchain, sàn giao dịch tiền số, và thị trường vàng), cong-nghe, khoa-hoc, suc-khoe, the-thao, giai-tri, khac.
3. Đánh dấu `tc` (tin thuộc chủ đề theo dõi riêng "{{FOCUS_NAME}}"): ghi `1` nếu tin liên quan trực tiếp hoặc rõ ràng tới {{FOCUS_DESC}}; ngược lại ghi `0`. Một tin vẫn giữ chủ đề chính ở mục 2 (ví dụ tin OPEC+ là kinh-te, tin trừng phạt dầu Iran là the-gioi) và có thêm `tc` = 1.
4. Đánh dấu `trùng` khi tin nói về CÙNG MỘT SỰ VIỆC CỤ THỂ (kể cả khác báo, khác ngôn ngữ), không phải chỉ cùng chủ đề chung:
   - trùng với một tin ĐÃ ĐĂNG (danh sách bên dưới, mã dạng D…) → ghi mã đó, ví dụ `D3`;
   - nếu không, trùng với một tin mới đứng TRƯỚC nó → ghi số thứ tự của tin đầu tiên đó;
   - không trùng → ghi `0`.

Trả lời CHỈ bằng các dòng theo định dạng `số|điểm|chủ_đề|trùng|tc` (số = số thứ tự trong ngoặc vuông của tin mới), mỗi tin mới một dòng, đủ tất cả các tin mới, không giải thích, không thêm gì khác. Ví dụ:
1|7|the-gioi|0|0
2|3|giai-tri|0|0
3|7|the-gioi|1|0
4|6|kinh-te|D2|1
5|5|kinh-te|0|1

TIN ĐÃ ĐĂNG GẦN ĐÂY (chỉ để so trùng, không chấm điểm):

{{RECENT}}

TIN MỚI:

{{ITEMS}}
