Bạn đang chọn tin cho **{{TITLE}}** ({{DATE}}), một bản tin podcast cho người nghe Việt Nam, tổng hợp các tin nóng và đáng chú ý nhất trong khoảng {{HOURS}} giờ qua.

Dưới đây là các tin ứng viên (đã dịch và tóm tắt), mỗi tin có mã trong ngoặc vuông.

1. Chọn từ {{MIN}} đến {{MAX}} tin NÓNG nhất từ danh sách A. Số lượng tuỳ tình hình: ngày nhiều sự kiện lớn thì chọn nhiều (đến {{MAX}}), ngày ít tin lớn thì chọn ít (không dưới {{MIN}}), không chọn tin vặt cho đủ số.
   - Ưu tiên: tin có tác động lớn, tin ảnh hưởng tới Việt Nam, tin quốc tế lớn, tin nhiều báo cùng đưa.
   - Cân đối trong nước và quốc tế nếu có. Không chọn hai tin cùng một sự việc.
   - Sắp xếp theo thứ tự đọc: tin lớn nhất trước, các tin cùng chủ đề hoặc cùng khu vực đứng gần nhau.
2. Chọn tối đa {{FOCUS_MAX}} tin cho mục riêng "{{FOCUS_NAME}}" từ danh sách B (tin quan trọng nhất về chủ đề này, không trùng với tin đã chọn ở bước 1). Không có tin đáng kể thì không chọn.

Trả lời CHỈ bằng các dòng `H|mã` (tin nóng, theo thứ tự đọc) và `X|mã` (mục {{FOCUS_NAME}}), không giải thích. Ví dụ:
H|1a2b3c4d5e6f7a8b
H|9f8e7d6c5b4a3f2e
X|0a1b2c3d4e5f6a7b

A. TIN ỨNG VIÊN:

{{ITEMS}}

B. TIN {{FOCUS_NAME_UPPER}}:

{{FOCUS_ITEMS}}
