# Dùng giọng Hải Đăng trong dự án khác (hướng dẫn cho AI agent)

Bạn cần thêm giọng đọc tiếng Việt vào dự án của người dùng. Bộ giọng nằm trong **một file**:
<https://raw.githubusercontent.com/Carot-Boi/tin-moi/main/giong-doc/giong_hai_dang.py>. Đọc file đó trước khi chạy. Cách gọi chi tiết: `README.md` cùng thư mục.

## Bản chất

- Mô hình VieNeu-TTS v3 Turbo (Apache 2.0), chạy bằng CPU ngay trên máy đang chạy lệnh. "Hải Đăng" là một giọng có sẵn trong mô hình.
- Văn bản không gửi đi đâu. Mạng chỉ cần để cài thư viện và tải mô hình lần đầu (khoảng 600 MB, lưu ở `~/.cache/huggingface`). Sau đó đặt `HF_HUB_OFFLINE=1` là chạy được không cần mạng.
- Văn bản vào, file MP3/WAV ra. Trình duyệt và điện thoại **không** tự chạy mô hình này: phải tạo file âm thanh trước rồi phát.

## Cài

Dùng Python 3.11 hoặc 3.12 (đã thử) và một môi trường riêng; file tự `pip install` vào Python đang chạy nó, nên đừng gọi bằng Python chung của máy.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install vieneu==3.8.7 lameenc==1.9.0 tokenizers==0.23.3 sea-g2p==0.11.0 onnxruntime==1.32.0 huggingface_hub==2.7.0 soxr==1.2.0 "numpy>=2,<3"
.venv\Scripts\python -X utf8 giong_hai_dang.py "Xin chào" -o thu.mp3
```

Ghim đúng các phiên bản trên. Ngày 15/12/2026 `tokenizers` 1.0 bỏ hàm mà VieNeu cần, bản không ghim mất hết giọng.

## Chọn cách ghép

**A. Nội dung cố định hoặc tạo theo lần** (video, bài học, thông báo): gọi `doc(van_ban, "ra.mp3")` lúc tạo sản phẩm rồi dùng file. Nhiều câu thì gọi trong cùng một tiến trình để chỉ nạp mô hình một lần (10–25 giây).

**B. Web/app có nội dung mới liên tục** (cách của Tin Mới): đọc sẵn, không đọc lúc người dùng bấm.
1. Có nội dung mới thì gọi ngay một việc chạy nền đọc phần chưa có giọng. Đừng chỉ dựa vào lịch định kỳ.
2. Mỗi mục một file `<mã>.mp3`, kèm `index.json` ghi mã nào đã có giọng và hash của lời đọc. Hash đổi thì đọc lại; giữ file cũ cho tới khi đọc xong.
3. Web chỉ phát file có trong `index.json`, chưa có thì dùng giọng máy (Web Speech API) và nói rõ cho người dùng.
4. Web đang mở phải nạp lại `index.json` định kỳ, nếu không sẽ không biết giọng vừa đọc xong.
5. Không tải được `index.json` hay đọc lỗi hàng loạt thì dừng, giữ bộ giọng đang có, báo đỏ.

Mẫu đang chạy thật: <https://github.com/Carot-Boi/tin-moi-giong> (`make_voices.py`, `.github/workflows/voices.yml`). Đừng đẩy file vào kho đó, nó chỉ phục vụ Tin Mới.

**C. Đọc theo yêu cầu lúc người dùng bấm**: cần máy chủ Python luôn bật, một câu mất vài giây trên CPU. Chỉ chọn khi A và B không được.

## Dự án riêng tư

GitHub Pages và kho công khai thì ai cũng tải được file giọng và lời đọc. Dữ liệu riêng tư: tạo giọng trên máy hoặc máy chủ của dự án, lưu cùng chỗ và cùng quyền truy cập với dữ liệu gốc.

## Giới hạn

- Khoảng 15 giây để đọc một tin 30 giây trên máy chủ GitHub miễn phí.
- Windows cần Visual C++ Redistributable 14.40 trở lên (file tự kiểm tra và báo).
- Số, chữ viết tắt, tên nước ngoài có thể đọc chưa đúng: viết lời đọc thành chữ và nghe thử trước khi giao.
- Có 25 giọng: `_mo_hinh().list_preset_voices()`. Chỉ nhân bản giọng người thật khi người đó đồng ý.
