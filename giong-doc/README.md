# Giọng đọc "Hải Đăng" cho dự án khác

Bộ giọng đọc tiếng Việt mà Tin Mới đang dùng, gói trong **một file**: `giong_hai_dang.py`.
Chép file này vào dự án nào cũng dùng được, không cần tài khoản, không tốn phí.

Nhờ AI agent thêm vào dự án: đưa cho nó file [CHO-AGENT.md](CHO-AGENT.md). Mặc định trong đó là máy chủ GitHub tự tạo giọng (mẫu ở `mau-github/`), không cần mở máy tính.

- Mô hình: **VieNeu-TTS** (mã nguồn mở, giấy phép Apache 2.0, dùng thương mại được), chạy trên CPU, không cần card đồ hoạ.
- Giọng mặc định: **Hải Đăng** (nam). Giọng khác: Ngọc Huyền, Mai Anh, Thùy Dung...
- Kết quả: file **MP3** (nhỏ, 48 kbps) hoặc **WAV** (chất lượng gốc 48 kHz).
- Cần: Python 3.11 hoặc 3.12 (đã thử), mạng Internet ở lần chạy đầu (tự cài thư viện và tải mô hình vài trăm MB, các lần sau không tải lại).

## 1. Tải về

Trên Windows (PowerShell), đứng trong thư mục dự án:

```powershell
Invoke-WebRequest https://raw.githubusercontent.com/Carot-Boi/tin-moi/main/giong-doc/giong_hai_dang.py -OutFile giong_hai_dang.py
```

Trên Linux / macOS / GitHub Actions:

```bash
curl -fsSLO https://raw.githubusercontent.com/Carot-Boi/tin-moi/main/giong-doc/giong_hai_dang.py
```

## 2. Dùng ở dòng lệnh

```powershell
python -X utf8 giong_hai_dang.py "Xin chào, đây là bản tin sáng." -o chao.mp3
python -X utf8 giong_hai_dang.py --file van-ban.txt -o ban-tin.mp3
python -X utf8 giong_hai_dang.py "Xin chào" -o chao.wav --giong "Ngọc Huyền"
```

(`-X utf8` chỉ cần trên Windows để in được tiếng Việt.)

## 3. Dùng trong code Python

```python
from giong_hai_dang import doc

doc("Giá xăng E5 RON 92 hôm nay là 17.928 đồng một lít.", "gia-xang.mp3")
doc(van_ban_dai, "ban-tin.mp3", giong="Hải Đăng", nghi_giay=0.6)
```

Cần mảng âm thanh để tự xử lý (ghép nhạc, phát trực tiếp...):

```python
from giong_hai_dang import doc_am_thanh, MODEL_SR

wav = doc_am_thanh("Xin chào")   # numpy float32, tần số MODEL_SR = 48000 Hz
```

Văn bản dài được tự chia theo dòng và theo câu, nghỉ `nghi_giay` giây giữa các đoạn.

## 4. Lưu ý

- **Máy Windows**: cần bộ **Microsoft Visual C++ Redistributable 14.40 trở lên** (miễn phí của Microsoft). Máy cũ hơn thì file tự báo và dừng, không chạy tiếp (nếu cố chạy, thư viện sẽ sập). Cài một lần là xong:

  ```powershell
  winget install Microsoft.VCRedist.2015+.x64
  ```

  hoặc tải trực tiếp: https://aka.ms/vs/17/release/vc_redist.x64.exe

- Trên Windows có thể hiện dòng cảnh báo "To support symlinks on Windows..." khi tải mô hình: vô hại, bỏ qua được.
- Tốc độ tham khảo: laptop Core i5 đời 3 (2012) mất khoảng 40 giây cho một câu, gồm cả nạp mô hình; máy chủ GitHub nhanh hơn. Đọc nhiều câu thì nên gọi `doc()` trong cùng một lần chạy Python để chỉ nạp mô hình một lần.

- Lần đầu chạy chậm (cài thư viện + tải mô hình, vài phút). Các lần sau nạp mô hình khoảng 10 giây, mỗi câu ngắn đọc vài giây trên CPU.
- Muốn cài sẵn thay vì để file tự cài: `pip install vieneu==3.8.7 lameenc==1.9.0 tokenizers==0.23.3 sea-g2p==0.11.0 onnxruntime==1.32.0 huggingface_hub==2.7.0 soxr==1.2.0 "numpy>=2,<3"`.
- Trên GitHub Actions nên lưu bộ nhớ đệm thư mục `~/.cache/huggingface` để không tải lại mô hình mỗi lần chạy.
- Gặp lỗi `'tokenizers.Tokenizer' object has no attribute 'encode'`: máy đang có tokenizers 1.0 trở lên, chạy `pip install tokenizers==0.23.3`.
- Phiên bản thư viện được ghim (`vieneu==3.8.7`) để không bị vỡ khi thư viện ra bản mới; muốn nâng cấp thì sửa dòng `THU_VIEN` trong file.
