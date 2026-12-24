# Dùng giọng Hải Đăng trong dự án khác (hướng dẫn cho AI agent)

Bạn cần thêm giọng đọc tiếng Việt vào dự án của người dùng. Bộ giọng nằm trong **một file**:
<https://raw.githubusercontent.com/Carot-Boi/tin-moi/main/giong-doc/giong_hai_dang.py>. Đọc file đó trước khi chạy. Cách gọi chi tiết: `README.md` cùng thư mục.

## Mặc định: chạy trên máy chủ GitHub, không dùng máy của người dùng

Người dùng ít khi mở máy và không muốn cài gì lên máy. Vì vậy:

- Tạo giọng bằng **GitHub Actions**. Không cài thư viện, không tải mô hình, không tạo giọng trên máy người dùng, kể cả để thử.
- Cần nghe thử thì đẩy một lời đọc mẫu lên cho GitHub đọc, rồi đưa người dùng file MP3 hoặc link.
- Chỉ chạy trên máy khi người dùng nói rõ là muốn vậy (xem "Chạy trên máy" ở cuối).

## Bản chất

- Mô hình VieNeu-TTS v3 Turbo (Apache 2.0), chạy bằng CPU ngay trên máy đang chạy lệnh. "Hải Đăng" là một giọng có sẵn trong mô hình.
- Văn bản vào, file MP3 ra. Trình duyệt và điện thoại **không** tự chạy mô hình này: phải tạo file trước rồi phát.
- Không cần khoá API hay tài khoản nào ngoài GitHub.

## Cách 1: nội dung thêm dần (bài viết, bài học, thông báo, lời thoại)

Chép 3 file vào kho của dự án:

| Lấy từ | Đặt vào |
|---|---|
| `giong-doc/giong_hai_dang.py` | thư mục gốc |
| `giong-doc/mau-github/tao_giong.py` | thư mục gốc |
| `giong-doc/mau-github/doc-giong.yml` | `.github/workflows/doc-giong.yml` |

Địa chỉ tải: `https://raw.githubusercontent.com/Carot-Boi/tin-moi/main/` + đường dẫn ở cột trái.

Đẩy file `loi-doc/<mã>.txt` lên là GitHub tự đọc và lưu `giong/<mã>.mp3` vào kho, kèm `giong/index.json`. Sửa lời đọc thì đọc lại đúng file đó, xoá thì bỏ giọng. Đổi giọng: đặt biến môi trường `GIONG` ở bước "Đọc".

Web phát thẳng `giong/<mã>.mp3`. Nếu web đưa lên bằng một workflow khác thì cho workflow đó chạy sau "Tạo giọng đọc" (`workflow_run`), vì lần push của GitHub Actions không tự kích hoạt workflow khác.

## Cách 2: web có nội dung mới liên tục (cách của Tin Mới)

MP3 nhiều và đổi liên tục thì đừng lưu vào git, đưa thẳng lên GitHub Pages:
1. Có nội dung mới thì gọi ngay workflow đọc phần chưa có giọng. Đừng chỉ dựa vào lịch định kỳ, lịch GitHub hay trễ.
2. Mỗi mục một file `<mã>.mp3`, kèm `index.json` ghi mã nào đã có giọng và hash của lời đọc. Hash đổi thì đọc lại; giữ file cũ cho tới khi đọc xong.
3. Web chỉ phát file có trong `index.json`, chưa có thì dùng giọng máy (Web Speech API) và nói rõ cho người dùng.
4. Web đang mở phải nạp lại `index.json` định kỳ, nếu không sẽ không biết giọng vừa đọc xong.
5. Không tải được `index.json` hay đọc lỗi hàng loạt thì dừng, giữ bộ giọng đang có, báo đỏ.

Mẫu đang chạy thật: <https://github.com/Carot-Boi/tin-moi-giong> (`make_voices.py`, `.github/workflows/voices.yml`). Chép về kho riêng của dự án. Đừng đẩy file vào kho đó: mỗi lần chạy nó chỉ giữ giọng của Tin Mới.

## Dự án riêng tư

- Kho công khai và GitHub Pages thì ai cũng tải được lời đọc và file giọng. Dữ liệu riêng tư: dùng Cách 1 trong **kho riêng tư**, không đưa ra nơi công khai.
- GitHub Actions miễn phí không giới hạn với kho công khai; kho riêng tư có số phút miễn phí mỗi tháng, chung cho cả tài khoản. Chỉ chạy khi có lời đọc mới, không đặt lịch chạy dày.

## Giới hạn

- Khoảng 15 giây để đọc một tin 30 giây trên máy chủ GitHub miễn phí.
- Giữ nguyên các phiên bản thư viện đã ghim trong `giong_hai_dang.py`. Ngày 15/12/2026 `tokenizers` 1.0 bỏ hàm mà VieNeu cần, bản không ghim mất hết giọng.
- Số, chữ viết tắt, tên nước ngoài có thể đọc chưa đúng: viết lời đọc thành chữ và nghe thử trước khi giao.
- Có 25 giọng, ví dụ Ngọc Huyền, Mai Anh (nữ, Bắc), Thùy Dung (nữ, Nam), Thiện Minh (nam, Bắc), Minh Triết (nam, Nam), Quang Sơn (nam, Trung). Chỉ nhân bản giọng người thật khi người đó đồng ý.

## Chạy trên máy (chỉ khi người dùng yêu cầu)

Dùng Python 3.11 hoặc 3.12 trong môi trường riêng; file tự `pip install` vào Python đang chạy nó, nên đừng gọi bằng Python chung của máy. Tốn khoảng 650 MB thư viện cho mỗi môi trường và 600 MB mô hình (cả máy dùng chung một bản). Cách gọi: `README.md`.
