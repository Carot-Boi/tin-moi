# HƯỚNG DẪN SỬ DỤNG & TRIỂN KHAI "TIN MỚI"

> Dành cho chủ dự án. Đọc theo thứ tự: **Phần A** để dùng app, **Phần B** để đưa app lên cloud (chạy tự động, không cần bật máy), **Phần C–E** khi cần chỉnh sửa hoặc gặp sự cố.

---

## Mục lục
- [A. Dùng app hằng ngày](#a-dùng-app-hằng-ngày)
- [B. Đưa lên cloud: làm một lần, khoảng 30 phút](#b-đưa-lên-cloud-làm-một-lần-khoảng-30-phút)
- [C. Chạy trên máy tính của bạn](#c-chạy-trên-máy-tính-của-bạn)
- [D. Tuỳ chỉnh](#d-tuỳ-chỉnh)
- [E. Xử lý sự cố](#e-xử-lý-sự-cố)
- [F. Chi phí & hạn mức](#f-chi-phí--hạn-mức)

---

## A. Dùng app hằng ngày

### Màn hình chính
| Phần | Ý nghĩa |
|---|---|
| **Tin Mới** + ngày giờ | "Cập nhật hh:mm" = lần cuối hệ thống lấy tin |
| Nút đỏ **"N tin mới"** (góc trên) | Số tin xuất hiện từ lần bạn mở app trước. Bấm để xem riêng các tin đó |
| ⚙ | Cài đặt: giọng đọc, tốc độ, từ khoá theo dõi, cỡ chữ, giao diện, tình trạng hệ thống |
| Hàng chip | **Tất cả**, **⭐ Theo dõi** (tin khớp từ khoá), **🆕 Mới**, **🔖 Đã lưu**, và các chủ đề (Thời sự, Thế giới, Kinh tế...) |
| Ô tìm kiếm | Tìm không cần gõ dấu ("gia vang" vẫn ra "giá vàng") |
| **Nổi bật / Mới nhất** | Nổi bật = điểm quan trọng + độ mới + số báo cùng đưa; Mới nhất = theo giờ đăng |
| **3 ngày gần nhất / chọn ngày** | Xem lại tin của một ngày cụ thể (lưu 90 ngày) |

### 🎧 Bản tin sáng / tối
- Khung **"Bản tin để nghe"** ở đầu trang: Claude chọn 6–10 tin quan trọng nhất và viết lại thành bản tin kiểu phát thanh, dài khoảng 4–6 phút.
- **Bản tin sáng** được tạo ở lần cập nhật đầu tiên trong khoảng 5h–11h, **bản tin tối** trong khoảng 17h–23h (giờ Việt Nam).
- Bấm **▶ Nghe podcast** để nghe bản tin bằng **giọng người đọc tự nhiên** (file MP3, giọng nữ Hoài My). Có thanh tua, và nghe được khi tắt màn hình điện thoại.
- **⬇ Tải MP3** để lưu về máy, nghe offline hoặc gửi cho người khác.
- **Nghe bằng giọng máy**: đọc bằng giọng có sẵn của điện thoại/máy tính (dùng khi podcast chưa có hoặc lỗi; app tự chuyển sang giọng máy nếu không tải được MP3).
- Podcast được tạo vài phút sau khi bản tin được viết. Nếu bản tin chưa có podcast, nút sẽ là **▶ Nghe bản tin** (giọng máy).
- "Xem nội dung bản tin" để đọc chữ. Các nút bên dưới để nghe lại bản tin trước (podcast giữ cho 6 bản tin gần nhất).

### Thẻ tin
- **Tiêu đề tiếng Việt**, kèm tiêu đề gốc in nghiêng nếu bài viết bằng tiếng nước ngoài.
- Nhãn: **Mới** (từ lần trước), **⭐ từ khoá** (khớp theo dõi), **Nổi bật** (điểm ≥ 8).
- **"Cùng đưa tin: 🇬🇧 BBC · 🇺🇸 AP…"**: các báo khác cùng đưa sự kiện này. Bấm tên báo để mở bài của báo đó.
- Nút: **🔊 Nghe** (đọc từ tin này trở xuống), **🔖** (lưu/bỏ lưu), **↗** (chia sẻ qua Zalo, Messenger... hoặc chép), **Bài gốc** (mở báo gốc).
- Tin đã nghe hoặc đã mở bài gốc sẽ có tiêu đề nhạt màu hơn.

### Nghe đọc
- Từng tin và "Nghe các tin đang hiển thị" dùng giọng có sẵn của trình duyệt. App tự chọn giọng tự nhiên nhất có trên máy.
- **Trên máy tính, mở trang bằng trình duyệt Microsoft Edge** sẽ có giọng **Hoài My tự nhiên, giống hệt podcast**, cho mọi tin. Android dùng giọng Google, iPhone dùng giọng Linh.
- **▶ Nghe các tin đang hiển thị**: đọc lần lượt các tin theo bộ lọc hiện tại (ví dụ chỉ "Kinh tế").
- Thanh điều khiển dưới cùng: **1.0×** (bấm để đổi tốc độ), ⏮ ⏯ ⏭ ⏹.
- Mặc định app **giữ màn hình sáng** khi đang đọc, vì phần lớn điện thoại sẽ dừng đọc khi tắt màn hình. Có thể tắt trong Cài đặt.
- **Chưa có giọng tiếng Việt?** Mở ⚙ để xem hướng dẫn cài theo từng loại máy:
  - Android: Cài đặt → Hệ thống → Ngôn ngữ → Chuyển văn bản thành giọng nói → cài dữ liệu Tiếng Việt.
  - iPhone: Cài đặt → Trợ năng → Nội dung được đọc → Giọng nói → Tiếng Việt (tải giọng "Linh").
  - Windows: dùng trình duyệt **Edge** (có giọng tiếng Việt online), hoặc Cài đặt → Thời gian & ngôn ngữ → Giọng nói → thêm Tiếng Việt.

### Theo dõi từ khoá
⚙ → **Theo dõi từ khoá** → gõ ví dụ `giá vàng, Fed, AI, Biển Đông` → **Thêm**. Tin nào chứa từ khoá sẽ có viền vàng, nhãn ⭐, và chip **⭐ Theo dõi** để lọc riêng.

> Từ khoá, tin đã lưu và cài đặt được lưu **trên từng thiết bị** (điện thoại và máy tính lưu riêng).

### Cài lên màn hình chính điện thoại
- **Android (Chrome):** mở trang → menu ⋮ → **Thêm vào màn hình chính** / **Cài đặt ứng dụng**.
- **iPhone (Safari):** mở trang → nút **Chia sẻ** → **Thêm vào MH chính**.

Sau khi cài, app mở toàn màn hình như ứng dụng thật và **xem được tin đã tải cả khi mất mạng**.

### Phím tắt (máy tính)
`Space` đọc / tạm dừng · `←` `→` tin trước / sau · `/` tìm kiếm · `Esc` dừng đọc.

---

## B. Đưa lên cloud: làm một lần, khoảng 30 phút

Sau khi làm xong, hệ thống **tự chạy mỗi 2 giờ trên máy chủ của GitHub**. Máy tính của bạn có thể tắt; bạn chỉ cần mở trang web trên điện thoại.

```
GitHub Actions (mỗi 2 giờ) → lấy tin → Claude (gói Pro) dịch/tóm tắt → Cloudflare Pages → điện thoại của bạn
```

### Bước 1: Kho code trên GitHub ✅ (đã xong)
Claude đã tạo repo **riêng tư** https://github.com/Carot-Boi/tin-moi và đẩy code lên (08/12/2026).
Workflow **Cập nhật tin** đang **tạm tắt** cho tới khi có đủ secret (tránh email báo lỗi mỗi 2 giờ).

### Bước 2: Token Claude cho máy chủ (gói Pro)
Mở PowerShell, chạy lệnh dưới. Trình duyệt mở ra, bạn đăng nhập tài khoản Claude rồi cho phép. Terminal sẽ in ra một **token dài**, copy lại.

```powershell
claude setup-token
```

Lưu token vào GitHub bằng lệnh dưới. Khi lệnh hỏi `Paste your secret`, dán token rồi Enter (token không hiện ra màn hình, đó là bình thường):

```powershell
gh secret set CLAUDE_CODE_OAUTH_TOKEN --repo Carot-Boi/tin-moi
```

> ⚠️ Token này như mật khẩu: **không** dán vào chat, không gửi cho ai, không đưa vào code.

### Bước 3: Cloudflare (dùng tài khoản bạn đã có)

> ✅ Đã xong (08/12/2026). Địa chỉ trang: **https://bantinmoi.pages.dev** (dự án Cloudflare Pages tên `bantinmoi`; các tên `tin-moi`, `tinmoi` đã có người khác dùng).
Dự án Pages `bantinmoi` đã được tạo (08/12/2026). Muốn tạo dự án với tên khác hoặc deploy lại web mà không tốn hạn mức Claude: GitHub → Actions → **Tạo / deploy lại trang (không gọi AI)** → Run workflow (nhớ đổi `--project-name` trong `update.yml` cho khớp). Cần 2 thông tin:

1. **Account ID**: vào https://dash.cloudflare.com → menu trái **Workers & Pages** → cột bên phải có **Account ID** → copy, rồi chạy lệnh dưới và dán khi được hỏi:

```powershell
gh secret set CLOUDFLARE_ACCOUNT_ID --repo Carot-Boi/tin-moi
```

2. **API Token**: ảnh đại diện (góc trên phải) → **My Profile** → **API Tokens** → **Create Token** → **Create Custom Token**:
   - Token name: `tin-moi-deploy`
   - Permissions: **Account** · **Cloudflare Pages** · **Edit**
   - **Continue to summary** → **Create Token** → copy, rồi chạy lệnh dưới và dán:

```powershell
gh secret set CLOUDFLARE_API_TOKEN --repo Carot-Boi/tin-moi
```

Kiểm tra đủ 3 secret:

```powershell
gh secret list --repo Carot-Boi/tin-moi
```

### Bước 4 (tuỳ chọn, hiện KHÔNG dùng): Khoá trang chỉ mình bạn xem (Cloudflare Access)

> Theo lựa chọn ngày 08/12/2026, trang để **công khai** (chỉ có tin tóm tắt, không có dữ liệu cá nhân). Làm bước này nếu sau này muốn khoá lại.
1. Cloudflare → menu trái **Zero Trust** → chọn gói **Free** (có thể phải nhập thẻ để xác minh; gói Free không mất phí).
2. **Access** → **Applications** → **Add an application** → **Self-hosted**.
3. **Application name:** `Tin Mới` · **Domain:** `bantinmoi.pages.dev` (thêm một dòng nữa `*.bantinmoi.pages.dev` để khoá cả các bản xem trước).
4. **Policy:** tên `Chỉ tôi` · Action **Allow** · Include → **Emails** → nhập email của bạn.
5. **Login methods:** để **One-time PIN** (mã gửi về email) → lưu.

Từ giờ mở trang sẽ được hỏi email, nhập email rồi nhập mã 6 số gửi về hộp thư. Mỗi lần đăng nhập giữ được khoảng 24 giờ (chỉnh được trong cài đặt Access).

### Bước 5: Chạy lần đầu
Báo Claude "đã thêm secret" để Claude bật lại workflow và theo dõi lần chạy đầu. Hoặc tự làm:
1. Repo GitHub → tab **Actions** → **Cập nhật tin** → **Enable workflow** (nếu đang tắt).
2. **Run workflow** → **Run workflow**.
3. Chờ 3–5 phút đến khi có dấu ✅ xanh.
4. Mở **https://bantinmoi.pages.dev** trên điện thoại → xem tin → cài lên màn hình chính (Phần A).

Xong. Từ giờ hệ thống **tự chạy mỗi 2 giờ**. Nếu một lần chạy lỗi, GitHub sẽ gửi email báo cho bạn.

---

## C. Chạy trên máy tính của bạn

Dùng khi muốn thử nghiệm hoặc chỉnh sửa. Mở PowerShell trong `G:\tin moi`:

| Việc | Lệnh |
|---|---|
| Cài thư viện (lần đầu) | `python -m venv .venv` rồi `.venv\Scripts\pip install -r requirements-dev.txt` |
| Lấy tin + dịch thật (5 tin) | `.venv\Scripts\python -X utf8 -m pipeline.main --max-items 5` |
| Chạy thử không gọi AI | `.venv\Scripts\python -X utf8 -m pipeline.main --provider mock --max-items 10` |
| Ép tạo bản tin sáng | `.venv\Scripts\python -X utf8 -m pipeline.main --digest sang` |
| Build web | `.venv\Scripts\python -m pipeline.build` |
| Xem web | `.venv\Scripts\python -m http.server -d dist 8000` → mở http://localhost:8000 |
| Chạy kiểm thử | `.venv\Scripts\python -m pytest -q` |

Chạy thật trên máy cần đăng nhập Claude Code (gõ `claude` → `/login` → chọn **Claude account with subscription**).

> Chạy trên máy và chạy trên GitHub dùng **hai bộ dữ liệu riêng**. Muốn đồng bộ, dùng `git pull` để lấy dữ liệu mới nhất từ GitHub về.

---

## D. Tuỳ chỉnh

| Muốn… | Sửa ở đâu |
|---|---|
| Thêm/bớt báo | `config/sources.yaml` (mỗi báo một khối; `enabled: false` để tạm tắt) |
| Đổi tần suất cập nhật | `.github/workflows/update.yml`, dòng `cron: "7 */2 * * *"` (giờ UTC). Ví dụ mỗi 3 giờ: `"7 */3 * * *"` |
| Tóm tắt nhiều/ít tin mỗi lần | `config/settings.yaml` → `select.max_items_per_run` |
| Ngưỡng điểm để được tóm tắt | `select.min_importance` (1–10) |
| Giờ bản tin sáng/tối, số tin | `config/settings.yaml` → `digest` |
| Giọng podcast | `config/settings.yaml` → `podcast.voice`: `vi-VN-HoaiMyNeural` (nữ) hoặc `vi-VN-NamMinhNeural` (nam); `podcast.rate` là tốc độ (ví dụ `"+10%"`) |
| Tắt podcast | `podcast.provider: off` (web quay về giọng máy) |
| Đổi sang Azure Speech (chính thức) | Xem mục "Podcast: edge hay Azure" bên dưới |
| Văn phong dịch / tóm tắt / bản tin | `pipeline/prompts/summarize.md`, `digest.md`; tiêu chí chấm điểm: `rank.md` |
| Model / mức suy nghĩ | `ai.cli_model_*` (sonnet/opus), `ai.cli_effort_*` (low/medium/high) |
| Chuyển sang API (khi hết hạn mức Pro) | `ai.provider: anthropic_api`, thêm `anthropic` vào `requirements.txt`, thêm secret `ANTHROPIC_API_KEY` và truyền vào bước "Chạy pipeline" trong `update.yml` |

Sửa xong thì commit và push lên GitHub; lần chạy kế tiếp sẽ dùng cấu hình mới. Bạn cũng có thể nhờ Claude sửa.

### Podcast: edge hay Azure
- **edge** (đang dùng): dịch vụ "Đọc to" của trình duyệt Microsoft Edge. Miễn phí, không cần tài khoản. Nhược điểm: **không chính thức**, Microsoft có thể chặn bất cứ lúc nào. Khi bị chặn, web tự dùng giọng máy, tin tức vẫn chạy bình thường.
- **azure**: Azure AI Speech, dịch vụ chính thức, **cùng giọng đọc**. Gói miễn phí F0 cho 500.000 ký tự/tháng (app dùng khoảng 250.000). Cần tài khoản Azure (phải xác minh bằng thẻ, không bị trừ tiền nếu chọn gói F0). Cách chuyển:
  1. portal.azure.com → tạo tài nguyên **Speech** → Pricing tier **Free F0**, Region ví dụ `southeastasia`.
  2. Mở tài nguyên → **Keys and Endpoint** → sao chép KEY 1.
  3. Chạy trong PowerShell (dán khoá khi được hỏi):
     ```powershell
     gh secret set AZURE_SPEECH_KEY --repo Carot-Boi/tin-moi
     ```
     ```powershell
     gh secret set AZURE_SPEECH_REGION --repo Carot-Boi/tin-moi --body southeastasia
     ```
  4. Nhờ Claude đổi `podcast.provider: azure` và thêm hai secret này vào bước "Chạy pipeline" trong `update.yml`.

---

## E. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Web báo "Đã N giờ chưa có lần cập nhật mới" | Lần chạy trên GitHub bị lỗi | GitHub → Actions → mở lần chạy đỏ → xem log bước "Chạy pipeline" |
| Log: `Failed to authenticate` / `OAuth` | Token Claude hết hạn hoặc bị thu hồi | Chạy lại `claude setup-token`, cập nhật secret `CLAUDE_CODE_OAUTH_TOKEN` |
| Log: lỗi giới hạn / rate limit | Chạm hạn mức gói Pro (dùng chung với việc chat) | Tự hồi sau vài giờ. Giảm `max_items_per_run`, giãn `cron` (3–4 giờ/lần), hoặc chuyển sang API |
| Một báo không có tin | Báo đổi RSS hoặc chặn truy cập | ⚙ → Tình trạng nguồn tin để xem báo nào lỗi; sửa URL trong `sources.yaml` hoặc tắt nguồn đó |
| Reuters/AP/CNN/Kyodo thỉnh thoảng lỗi `HTTP 429` | Google News tạm giới hạn | Không cần làm gì, lần sau tự lấy lại |
| Bước Deploy lỗi | Sai `CLOUDFLARE_*` secret, hoặc tên dự án Pages khác `bantinmoi` | Kiểm tra lại Bước 3 |
| Không nghe được / giọng nước ngoài | Máy chưa có giọng tiếng Việt | Phần A → Nghe đọc |
| Bản tin không có podcast (chỉ có giọng máy) | Dịch vụ giọng edge tạm chặn hoặc lỗi | Lần chạy sau (2 giờ) tự tạo lại. Nếu nhiều ngày liền không có, xem log dòng `Podcast ... lỗi` và cân nhắc chuyển sang Azure (Phần D) |
| Điện thoại dừng đọc khi tắt màn hình | Giới hạn của trình duyệt điện thoại | Bật "Giữ màn hình sáng" (mặc định đã bật) |
| Giao diện chưa đổi sau khi cập nhật | Trình duyệt giữ bản cũ | Đóng app mở lại (app tự tải bản mới); hoặc kéo để tải lại |

---

## F. Chi phí & hạn mức

| Khoản | Chi phí |
|---|---|
| Claude | Dùng gói **Pro** đang có (không trả thêm), nhưng **dùng chung hạn mức** với việc chat |
| GitHub (repo riêng tư, Actions) | Miễn phí 2.000 phút/tháng; app ước tính dùng 1.100–1.600 phút/tháng (khoảng 3 phút mỗi lần × 12 lần/ngày, cộng podcast). Nếu sát giới hạn, giãn lịch chạy thành 3 giờ/lần |
| Cloudflare Pages + Access | Miễn phí |
| Giọng đọc | Miễn phí: giọng có sẵn của máy + podcast giọng edge. Mỗi podcast mất khoảng 3–4 phút chạy trên GitHub (thêm ~250 phút/tháng) |

**Mức dùng AI đo được (07/12/2026):**
- Lần chạy cập nhật (2 giờ/lần): 1 lần chấm điểm (~10 giây) và 1–3 lần dịch/tóm tắt (~30–60 giây mỗi lần).
- Bản tin: 2 lần mỗi ngày (~50 giây mỗi lần).
- Tổng cộng khoảng 25–40 lần gọi Claude mỗi ngày.

Gói Pro không công bố con số hạn mức cụ thể. Theo dõi vài ngày đầu: nếu thấy việc chat với Claude bị giới hạn sớm hơn bình thường, hãy giãn lịch chạy hoặc giảm số tin (Phần D).
