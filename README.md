# Tin Mới

Tự động lấy tin từ các báo lớn trong và ngoài nước, dịch và tóm tắt sang tiếng Việt bằng Claude, hiển thị trên web (điện thoại + máy tính), có nút **🔊 nghe đọc**.

- **Hướng dẫn sử dụng & đưa lên cloud (cho người dùng): [`docs/HUONG-DAN.md`](docs/HUONG-DAN.md)**
- Báo cáo tiến độ: [`docs/BAO-CAO.md`](docs/BAO-CAO.md)
- Phương án chi tiết, kiến trúc, lộ trình: [`docs/PHUONG-AN.md`](docs/PHUONG-AN.md)

Tính năng: 26 báo trong và ngoài nước · Claude chấm điểm, gộp tin trùng sự kiện, dịch/tóm tắt · bản tin sáng/tối kèm **podcast MP3 giọng tự nhiên** (VieNeu-TTS) · nút loa từng tin giọng tự nhiên (đọc sẵn bởi kho công khai [tin-moi-giong](https://github.com/Carot-Boi/tin-moi-giong)) · lọc chủ đề, theo dõi từ khoá, lưu tin, tìm kiếm, lưu trữ 90 ngày · mục ⛽ Xăng dầu có bảng giá (bán lẻ, Brent/WTI, tỷ giá) và báo cáo tuần · dòng thời gian sự kiện · góc nhìn các bên · PWA xem offline · cập nhật tự động mỗi giờ.

Dùng giọng đọc Hải Đăng cho dự án khác: xem [giong-doc/](giong-doc/README.md) (một file Python, tải về là dùng).
- Nguồn tin: [`config/sources.yaml`](config/sources.yaml) · Cấu hình: [`config/settings.yaml`](config/settings.yaml)

---

## 1. Chạy thử trên máy (Windows)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Chạy thử KHÔNG gọi AI (tóm tắt giả) để xem giao diện
.venv\Scripts\python -X utf8 -m pipeline.main --provider mock --max-items 15

# Gom web + dữ liệu vào dist/ rồi mở http://localhost:8000
.venv\Scripts\python -m pipeline.build
.venv\Scripts\python -m http.server -d dist 8000
```

Chạy thật với Claude (gói Pro): cần đăng nhập Claude Code trên máy một lần (gõ `claude` trong terminal → làm theo hướng dẫn đăng nhập), sau đó:

```powershell
.venv\Scripts\python -X utf8 -m pipeline.main --max-items 5
```

> Dữ liệu chạy thử ở chế độ mock nằm trong `data/`. Xoá thư mục `data/` trước khi chạy thật để không lẫn tin giả.

Tham số hữu ích:

| Tham số | Ý nghĩa |
|---|---|
| `--provider mock` | Không gọi AI, tạo tóm tắt giả |
| `--max-items 5` | Chỉ tóm tắt tối đa 5 tin (tiết kiệm hạn mức khi thử) |
| `--sources bbc,vnexpress` | Chỉ chạy vài nguồn |
| `--no-extract` | Không tải nội dung bài, chỉ dùng tiêu đề + mô tả RSS |
| `--digest sang` / `toi` / `off` | Ép tạo bản tin sáng/tối, hoặc tắt (mặc định: theo khung giờ) |

Kiểm thử: `.venv\Scripts\python -m pytest -q`

---

## 2. Đưa lên cloud (chạy tự động, không cần bật máy)

Làm **một lần**. Tất cả đều miễn phí.

### Bước 1: GitHub
1. Tạo tài khoản tại https://github.com (nếu chưa có).
2. Tạo repository mới, đặt tên `tin-moi`, chọn **Private**.
3. Đẩy code này lên repo (Claude có thể làm giúp bước này khi bạn đã tạo repo).

### Bước 2: Token Claude (gói Pro)
1. Trên máy, mở terminal và chạy: `claude setup-token`
2. Làm theo hướng dẫn, đăng nhập tài khoản Claude → nhận được một token.
3. Vào repo GitHub → **Settings → Secrets and variables → Actions → New repository secret**
   - Name: `CLAUDE_CODE_OAUTH_TOKEN` · Secret: dán token.

> Không dán token vào chat, vào code hay gửi cho ai.

### Bước 3: Cloudflare Pages
1. Tạo tài khoản tại https://dash.cloudflare.com.
2. **Workers & Pages → Create → Pages → Upload assets** → đặt tên dự án đúng là `tin-moi` → tải lên tạm một file bất kỳ để tạo dự án.
3. Lấy **Account ID**: ở trang tổng quan tài khoản (cột bên phải) → thêm secret GitHub `CLOUDFLARE_ACCOUNT_ID`.
4. Tạo **API Token**: My Profile → API Tokens → Create Token → dùng mẫu **"Edit Cloudflare Workers"** (hoặc tạo token tuỳ chỉnh có quyền *Account → Cloudflare Pages → Edit*) → thêm secret GitHub `CLOUDFLARE_API_TOKEN`.

### Bước 4: Khoá trang bằng đăng nhập (Cloudflare Access)
1. Cloudflare → **Zero Trust** (chọn gói Free).
2. **Access → Applications → Add an application → Self-hosted**.
3. Domain: `bantinmoi.pages.dev` (và thêm `*.bantinmoi.pages.dev` để khoá cả các bản xem trước).
4. Policy: **Allow** · Include → **Emails** → nhập email của bạn.
5. Đăng nhập bằng **One-time PIN** (mã gửi về email).

### Bước 5: Chạy lần đầu
- Repo GitHub → tab **Actions** → **Cập nhật tin** → **Run workflow**.
- Sau vài phút, mở `https://bantinmoi.pages.dev` → nhập email → nhập mã → xem tin.
- Từ đó, hệ thống tự chạy **mỗi giờ**.

### Cài lên điện thoại
- **Android (Chrome):** mở trang → menu ⋮ → *Thêm vào màn hình chính*.
- **iPhone (Safari):** mở trang → nút Chia sẻ → *Thêm vào MH chính*.

---

## 3. Vận hành

| Việc | Cách làm |
|---|---|
| Thêm/bớt nguồn tin | Sửa `config/sources.yaml` |
| Đổi tần suất cập nhật | Sửa dòng `cron` trong `.github/workflows/update.yml` |
| Tóm tắt nhiều/ít tin hơn | Sửa `select.max_items_per_run` trong `config/settings.yaml` |
| Đổi model | `ai.cli_model_*` (sonnet / opus) và `ai.cli_effort_*` (low / medium / high). Không nên dùng `haiku` cho bước chấm điểm (chậm, tốn token) |
| Chuyển sang API | `ai.provider: anthropic_api`, cài `anthropic`, thêm secret `ANTHROPIC_API_KEY` và truyền vào bước chạy pipeline trong workflow |
| Token Claude hết hạn | Chạy lại `claude setup-token`, cập nhật secret `CLAUDE_CODE_OAUTH_TOKEN` |
| Pipeline lỗi | GitHub gửi email; xem log ở tab Actions. Web vẫn hiện tin cũ, có dòng cảnh báo khi quá 6 giờ chưa cập nhật |

## 4. Cấu trúc

```
config/      cấu hình + danh sách nguồn
pipeline/    code Python: fetch → normalize → rank → extract → summarize → store → build
  ai/        lớp gọi AI: claude_cli (gói Pro) | anthropic_api | mock
  prompts/   prompt cho Claude (sửa văn phong dịch ở đây)
data/        dữ liệu tin (GitHub Actions tự commit; data/audio MP3 không lưu git, tải lại từ web)
web/         giao diện PWA (HTML/CSS/JS thuần)
scripts/     tiện ích (tạo icon)
.github/     lịch chạy tự động
```
