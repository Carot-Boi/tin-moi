# PHƯƠNG ÁN DỰ ÁN "TIN MỚI" — Tổng hợp & dịch tin tức hằng ngày

> Tài liệu gốc của dự án. Đọc file này trước khi phát triển tiếp.
> Lập ngày: 2026-12-07 · Trạng thái: **Giai đoạn 1 xong + một phần giai đoạn 2 (bản tin, gom sự kiện, theo dõi từ khoá, lưu trữ). Chạy thật OK trên máy với gói Pro; chưa đưa lên GitHub/Cloudflare.** Báo cáo: [`BAO-CAO.md`](BAO-CAO.md) · Hướng dẫn: [`HUONG-DAN.md`](HUONG-DAN.md)

---

## Mục lục

1. [Mục tiêu](#1-mục-tiêu)
2. [Các quyết định đã chốt](#2-các-quyết-định-đã-chốt)
3. [Kiến trúc tổng thể](#3-kiến-trúc-tổng-thể)
4. [Cấu trúc thư mục](#4-cấu-trúc-thư-mục)
5. [Luồng xử lý chi tiết (pipeline)](#5-luồng-xử-lý-chi-tiết-pipeline)
6. [Nguồn tin](#6-nguồn-tin)
7. [Lớp AI: gọi Claude](#7-lớp-ai-gọi-claude)
8. [Dữ liệu (data model)](#8-dữ-liệu-data-model)
9. [Giao diện web (PWA)](#9-giao-diện-web-pwa)
10. [Triển khai: GitHub Actions + Cloudflare](#10-triển-khai-github-actions--cloudflare)
11. [Quản lý hạn mức & chi phí](#11-quản-lý-hạn-mức--chi-phí)
12. [Bảo mật & pháp lý](#12-bảo-mật--pháp-lý)
13. [Vận hành & xử lý sự cố](#13-vận-hành--xử-lý-sự-cố)
14. [Lộ trình phát triển (roadmap)](#14-lộ-trình-phát-triển-roadmap)
15. [Các hướng nâng cấp chi tiết](#15-các-hướng-nâng-cấp-chi-tiết)
16. [Câu hỏi còn mở](#16-câu-hỏi-còn-mở)
17. [Nhật ký quyết định](#17-nhật-ký-quyết-định)

---

## 1. Mục tiêu

| # | Mục tiêu | Tiêu chí đạt |
|---|---|---|
| 1 | Tự động lấy tin hằng ngày từ các báo lớn, uy tín trong và ngoài nước, **bất kỳ ngôn ngữ nào** | Tối thiểu 15–20 nguồn, cập nhật ~2 giờ/lần, không cần thao tác tay |
| 2 | Dịch và tóm tắt sang **tiếng Việt** | Mỗi tin có tiêu đề + tóm tắt 3–5 câu tiếng Việt, kèm link bài gốc |
| 3 | Tổng hợp để dễ theo dõi | Phân chủ đề, chấm điểm quan trọng, bản tin tổng hợp sáng/tối |
| 4 | **Nghe đọc** tiếng Việt | Nút 🔊 từng tin + nghe liên tục cả bản tin |
| 5 | Xem trên **máy tính và điện thoại** | Web PWA, cài được lên màn hình chính điện thoại |
| 6 | Chi phí thấp nhất | Giai đoạn đầu **0đ** ngoài gói Claude Pro đang có |
| 7 | **Không cần bật máy tính** | Mọi thứ chạy trên cloud |

**Phạm vi:** dùng **cá nhân**, một người dùng. Không phải dịch vụ công khai.

---

## 2. Các quyết định đã chốt

| Hạng mục | Lựa chọn | Lý do | Phương án thay thế (khi cần) |
|---|---|---|---|
| Hình thức app | **Web PWA** | Một code chạy mọi thiết bị, cài lên màn hình chính, không cần App Store | App native (đắt, chậm) |
| Kiểu web | **Web tĩnh** (HTML/CSS/JS + file JSON) | Không cần máy chủ, host miễn phí, khó hỏng | Next.js / SvelteKit khi giao diện phức tạp |
| Nơi chạy pipeline | **GitHub Actions** (lịch cron) | Miễn phí, chạy trên cloud, **không cần bật máy** | Máy ở nhà + Task Scheduler (A), VPS (C) |
| AI dịch/tóm tắt | **Claude qua gói Pro** — lệnh `claude -p` (Claude Code chế độ không giao diện) | Không mua API riêng | Anthropic API (~5 USD/tháng với Haiku) — đổi bằng 1 dòng cấu hình |
| Lưu trữ | **File JSON trong chính repo GitHub** | Đơn giản, có lịch sử, không cần database | SQLite / Supabase khi dữ liệu lớn |
| Host web | **Cloudflare Pages** | Miễn phí, nhanh, toàn cầu | GitHub Pages, Vercel |
| Đăng nhập | **Cloudflare Access** (mã OTP gửi email) | Miễn phí, không phải tự viết đăng nhập | — |
| Đọc tiếng Việt (TTS) | **Web Speech API** có sẵn của trình duyệt | Miễn phí, không cần máy chủ | Azure / Google / FPT.AI TTS tạo MP3 (giai đoạn 2) |
| Ngôn ngữ code | **Python 3.12** cho pipeline, **JS thuần** cho web | Thư viện tin tức Python mạnh; JS thuần không cần build | — |

**Nguyên tắc thiết kế quan trọng:**
1. **Lớp AI tách riêng, đổi được** (`claude_cli` ↔ `anthropic_api`), để khi hạn mức Pro không đủ thì chuyển sang API mà không sửa phần khác.
2. **Web không phụ thuộc pipeline lúc chạy**: web chỉ đọc file JSON đã tạo sẵn. Pipeline lỗi thì web vẫn hiện tin cũ.
3. **Mọi cấu hình nằm trong file** (`config/`), không viết cứng trong code: thêm/bớt nguồn tin không cần sửa code.
4. **Chỉ lưu tóm tắt + link gốc**, không lưu/đăng lại toàn văn.

---

## 3. Kiến trúc tổng thể

```
┌─────────────────────────── GitHub (repo công khai) ───────────────────────────┐
│                                                                              │
│  GitHub Actions — chạy theo lịch (mỗi giờ, phút 07)                          │
│                                                                              │
│   ① Đọc RSS các nguồn (config/sources.yaml)                                  │
│   ② Chuẩn hoá + loại tin trùng (so với data/seen.json)                       │
│   ③ Lấy đoạn nội dung chính (khi được phép)                                  │
│   ④ Claude: lọc & chấm điểm quan trọng  ──┐                                  │
│   ⑤ Claude: dịch + tóm tắt tiếng Việt    ├── claude -p (gói Pro, qua token)  │
│   ⑥ Claude: viết bản tin sáng/tối        ──┘                                 │
│   ⑦ Ghi data/*.json → commit lại vào repo (lưu trạng thái)                   │
│   ⑧ Build thư mục web/ + data → deploy lên Cloudflare Pages                  │
│                                                                              │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       ▼
┌────────────────────────── Cloudflare ────────────────────────────────────────┐
│  Cloudflare Access (đăng nhập bằng email + mã OTP)                           │
│        ▼                                                                     │
│  Cloudflare Pages — web tĩnh PWA: tin theo chủ đề, bản tin, nút 🔊 nghe      │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       ▼
                    📱 Điện thoại / 💻 Máy tính của bạn
              (đọc tin + nghe bằng giọng tiếng Việt của trình duyệt)
```

**Máy tính cá nhân không tham gia vận hành.** Chỉ dùng để phát triển code.

---

## 4. Cấu trúc thư mục

```
tin moi/
├── CLAUDE.md                     # Hướng dẫn ngắn cho Claude ở các phiên sau
├── README.md                     # Hướng dẫn cài đặt & chạy (viết khi code)
├── docs/
│   └── PHUONG-AN.md              # ← tài liệu này
├── config/
│   ├── sources.yaml              # Danh sách nguồn tin
│   └── settings.yaml             # Cấu hình: tần suất, số tin tối đa, provider AI, model...
├── pipeline/                     # Code Python
│   ├── main.py                   # Điểm chạy chính: chạy lần lượt các bước
│   ├── fetch.py                  # ① Đọc RSS
│   ├── normalize.py              # ② Chuẩn hoá, tạo id, loại trùng
│   ├── extract.py                # ③ Lấy nội dung chính (trafilatura)
│   ├── rank.py                   # ④ Lọc & chấm điểm
│   ├── summarize.py              # ⑤ Dịch + tóm tắt
│   ├── digest.py                 # ⑥ Bản tin tổng hợp
│   ├── build.py                  # ⑧ Ghi JSON cho web, dọn dữ liệu cũ
│   ├── ai/
│   │   ├── base.py               # Giao diện chung: complete_json(prompt, schema)
│   │   ├── claude_cli.py         # Gọi `claude -p` (gói Pro)
│   │   └── anthropic_api.py      # Gọi Anthropic API (khi chuyển sang API)
│   └── prompts/
│       ├── rank.md
│       ├── summarize.md
│       └── digest.md
├── data/                         # Dữ liệu (được Actions commit lại)
│   ├── seen.json                 # id các tin đã xử lý (chống trùng)
│   ├── articles/2026-12-07.json  # Tin đã dịch theo ngày
│   ├── digests/2026-12-07-sang.json
│   └── latest.json               # Tin mới nhất cho trang chủ (web đọc file này)
├── web/                          # Web tĩnh PWA
│   ├── index.html
│   ├── app.js
│   ├── tts.js                    # Đọc tiếng Việt (Web Speech API)
│   ├── style.css
│   ├── sw.js                     # Service worker: cache, xem offline
│   ├── manifest.webmanifest
│   └── icons/
├── .github/workflows/
│   └── update.yml                # Lịch chạy pipeline + deploy
├── requirements.txt
└── tests/
```

---

## 5. Luồng xử lý chi tiết (pipeline)

Mỗi lần chạy (`python -m pipeline.main`):

| Bước | Việc làm | Công cụ | Ghi chú |
|---|---|---|---|
| ① Fetch | Đọc RSS từng nguồn, lấy tin trong ~24h | `feedparser`, `httpx` | Timeout 15s/nguồn; một nguồn lỗi **không làm dừng** cả pipeline |
| ② Normalize | Chuẩn hoá URL (bỏ `utm_*`), tạo `id = sha1(url)`; bỏ tin đã có trong `seen.json`; gộp tin trùng tiêu đề gần giống | `rapidfuzz` | Ngưỡng giống nhau ~90% |
| ③ Extract | Lấy 1–3 đoạn nội dung chính để AI tóm tắt tốt hơn | `trafilatura` | Chỉ với nguồn không paywall; tôn trọng `robots.txt`; nếu lỗi thì dùng mô tả trong RSS |
| ④ Rank | Gửi danh sách tiêu đề + mô tả (gộp 40–60 tin/lần) cho Claude chấm điểm 1–10 và phân chủ đề | Claude | Chỉ giữ tin điểm ≥ ngưỡng, tối đa N tin/lần chạy (mặc định 25) — **tiết kiệm hạn mức** |
| ⑤ Summarize | Gộp 10–20 tin/lần, Claude trả JSON: tiêu đề VI, tóm tắt VI, chủ đề, từ khoá, điểm | Claude | Ép định dạng JSON; kiểm tra JSON hợp lệ, lỗi thì thử lại 1 lần |
| ⑥ Digest | Lần chạy ~6h và ~18h (giờ VN): viết bản tin tổng hợp 8–12 tin quan trọng nhất, văn phong để **đọc thành tiếng** | Claude | Lưu `data/digests/` |
| ⑦ Save | Ghi `articles/<ngày>.json`, cập nhật `latest.json`, `seen.json`; dọn tin > 30 ngày khỏi `latest` | Python | Actions commit lại repo |
| ⑧ Deploy | Copy `web/` + `data/` ra thư mục build, deploy lên Cloudflare Pages | `wrangler` | |

**Chủ đề chuẩn** (cố định để giao diện lọc được): `thoi-su`, `the-gioi`, `kinh-te`, `tai-chinh`, `tien-so`, `cong-nghe`, `khoa-hoc`, `suc-khoe`, `the-thao`, `giai-tri`, `khac`.

**Múi giờ:** mọi thời gian lưu dạng ISO 8601 UTC; giao diện hiển thị giờ Việt Nam (UTC+7). Lưu ý cron của GitHub Actions dùng **UTC**.

---

## 6. Nguồn tin

Cấu hình trong `config/sources.yaml`. Mẫu:

```yaml
- id: bbc-world
  name: BBC News
  country: GB
  lang: en
  type: rss
  url: "<URL RSS — kiểm tra khi triển khai>"
  categories: [the-gioi]
  fulltext: true        # cho phép lấy nội dung chính
  weight: 1.0           # độ ưu tiên khi chấm điểm
  enabled: true
```

**Danh sách đề xuất ban đầu** (URL RSS cụ thể phải kiểm tra lại khi triển khai vì các báo hay đổi):

| Khu vực | Nguồn | Ngôn ngữ | Ghi chú |
|---|---|---|---|
| Việt Nam | VnExpress, Tuổi Trẻ, Thanh Niên, VietnamPlus (TTXVN), VTV, Dân Trí | vi | Không cần dịch, chỉ tóm tắt |
| Quốc tế (Anh/Mỹ) | Reuters, AP, BBC, The Guardian, CNN | en | Reuters không còn RSS công khai → dùng Google News RSS `site:reuters.com` |
| Trung Đông | Al Jazeera | en | |
| Nhật | NHK, Nikkei Asia | ja / en | Nikkei có paywall → chỉ dùng tiêu đề + mô tả |
| Hàn | Yonhap | ko / en | |
| Trung Quốc | SCMP, Tân Hoa Xã (Xinhua) | en / zh | Gắn nhãn truyền thông nhà nước cho Xinhua |
| Đức | DW | de / en | |
| Pháp | Le Monde, France24 | fr / en | |
| Tây Ban Nha | El País | es | |
| Tài chính | Bloomberg, FT, WSJ | en | **Paywall** → chỉ tiêu đề + mô tả RSS, không vượt paywall |

Thêm nguồn = thêm một khối trong `sources.yaml`, không sửa code.

---

## 7. Lớp AI: gọi Claude

### 7.1 Giao diện chung

```python
# pipeline/ai/base.py
class AIProvider:
    def complete_json(self, prompt: str, schema: dict, model: str) -> dict: ...
```

Chọn provider trong `config/settings.yaml`:

```yaml
ai:
  provider: claude_cli        # claude_cli (gói Pro) | anthropic_api
  model_bulk: haiku           # dùng cho rank + summarize (nhiều, cần rẻ)
  model_digest: sonnet        # dùng cho bản tin tổng hợp (cần viết hay)
  max_items_per_run: 25
  batch_size: 15
```

### 7.2 Gọi qua gói Pro (`claude_cli`)

- Trên GitHub Actions: cài Claude Code (`npm install -g @anthropic-ai/claude-code`).
- Xác thực: chạy **một lần** trên máy cá nhân lệnh `claude setup-token` → được token dài hạn gắn với gói Pro → lưu vào **GitHub Secrets** tên `CLAUDE_CODE_OAUTH_TOKEN`.
- Gọi: `claude -p "<prompt>" --output-format json --model <model>`; prompt đưa qua stdin nếu dài.
- Token có thời hạn → khi hết hạn chạy lại `claude setup-token` và cập nhật secret.
- *(Kiểm tra lại cú pháp lệnh/tham số theo phiên bản Claude Code tại thời điểm triển khai.)*

### 7.3 Gọi qua API (`anthropic_api`) — dùng khi cần

- Dùng thư viện chính thức `anthropic` (Python), API key lưu trong secret `ANTHROPIC_API_KEY`.
- Model gợi ý: `claude-haiku-5-5` cho hàng loạt, `claude-opus-5-5` cho bản tin.
- Có thể dùng Batch API (giảm 50%) vì không cần kết quả tức thì.

### 7.4 Nguyên tắc viết prompt

- Prompt nằm trong `pipeline/prompts/*.md`, **không viết cứng trong code**.
- Yêu cầu: dịch **trung thực**, không thêm ý; giữ nguyên tên riêng (kèm phiên âm/nghĩa nếu cần); số liệu, ngày tháng chính xác; văn phong báo chí tiếng Việt tự nhiên.
- Bản tin (`digest.md`): viết để **đọc thành tiếng**: câu ngắn, không ký hiệu lạ, đọc số theo kiểu tiếng Việt.
- Luôn trả JSON theo schema, kiểm tra hợp lệ trước khi lưu.

---

## 8. Dữ liệu (data model)

### 8.1 Một tin (`articles/<ngày>.json` là mảng các object này)

```json
{
  "id": "a1b2c3...",                 
  "url": "https://...",
  "source_id": "bbc-world",
  "source_name": "BBC News",
  "lang": "en",
  "published_at": "2026-12-07T03:15:00Z",
  "fetched_at": "2026-12-07T04:00:12Z",
  "title_orig": "Original title",
  "title_vi": "Tiêu đề tiếng Việt",
  "summary_vi": "Tóm tắt 3–5 câu...",
  "category": "the-gioi",
  "keywords": ["...", "..."],
  "importance": 8,
  "cluster_id": null
}
```

### 8.2 Bản tin (`digests/<ngày>-<sang|toi>.json`)

```json
{
  "id": "2026-12-07-sang",
  "created_at": "2026-12-06T23:05:00Z",
  "title": "Bản tin sáng 07/12/2026",
  "intro": "Câu mở đầu...",
  "items": [
    { "article_id": "a1b2c3...", "headline": "...", "text": "Đoạn đọc 2–4 câu..." }
  ],
  "outro": "Câu kết..."
}
```

### 8.3 `latest.json`

Gộp tin 3 ngày gần nhất + danh sách bản tin gần nhất, để trang chủ chỉ cần tải **một file**.

---

## 9. Giao diện web (PWA)

### Màn hình

| Màn hình | Nội dung |
|---|---|
| **Trang chủ** | Bản tin mới nhất (nút ▶ nghe cả bản tin) + tin nổi bật xếp theo điểm quan trọng |
| **Theo chủ đề** | Thanh tab chủ đề; danh sách thẻ tin |
| **Thẻ tin** | Tiêu đề VI, nguồn + cờ quốc gia, thời gian ("2 giờ trước"), tóm tắt, nút 🔊, nút "Đọc bài gốc ↗" |
| **Lưu trữ** | Chọn ngày xem lại tin cũ |
| **Cài đặt** | Giọng đọc, tốc độ đọc, cỡ chữ, chế độ tối, chủ đề quan tâm |

### Đọc tiếng Việt (`tts.js`)

- Dùng `speechSynthesis` với giọng `vi-VN`. Android có giọng Google tiếng Việt, iPhone có giọng "Linh".
- Tính năng: đọc 1 tin, **đọc liên tục danh sách** (hàng đợi), tạm dừng/tiếp tục, bỏ qua tin, chỉnh tốc độ 0.75×–2×.
- Chia văn bản dài thành từng câu để tránh lỗi bị cắt giữa chừng trên một số trình duyệt.
- Nếu máy không có giọng `vi-VN` → hiện hướng dẫn cài giọng.

### PWA

- `manifest.webmanifest` + icon → "Thêm vào màn hình chính".
- `sw.js` cache giao diện + `latest.json` gần nhất → **mở được khi mất mạng**.
- Giao diện ưu tiên điện thoại (mobile-first), chữ to dễ đọc, có chế độ tối.

---

## 10. Triển khai: GitHub Actions + Cloudflare

### 10.1 Việc người dùng tự làm (một lần)

1. Tạo tài khoản **GitHub** → tạo repo **riêng tư** (private).
2. Tạo tài khoản **Cloudflare** → tạo dự án **Pages**; lấy `CLOUDFLARE_API_TOKEN` và `CLOUDFLARE_ACCOUNT_ID`.
3. Bật **Cloudflare Access** cho trang, chỉ cho phép email của mình (đăng nhập bằng mã OTP).
4. Trên máy cá nhân: chạy `claude setup-token`, lấy token.
5. Vào repo GitHub → Settings → Secrets → thêm: `CLAUDE_CODE_OAUTH_TOKEN`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`.

> Không dán token/mật khẩu vào chat hay vào code. Chỉ lưu trong GitHub Secrets.

### 10.2 Workflow `update.yml` (phác thảo)

```yaml
on:
  schedule:
    - cron: "5 */2 * * *"      # mỗi 2 giờ (giờ UTC)
  workflow_dispatch: {}        # cho phép bấm chạy tay
concurrency: update            # không cho 2 lần chạy chồng nhau
jobs:
  update:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - checkout
      - cài Python + requirements, cài Claude Code
      - python -m pipeline.main         # env: CLAUDE_CODE_OAUTH_TOKEN
      - commit data/ lại repo (nếu có thay đổi)
      - wrangler pages deploy           # env: CLOUDFLARE_*
```

### 10.3 Lưu ý giới hạn miễn phí

- GitHub Actions với repo riêng tư có **giới hạn phút chạy miễn phí mỗi tháng**. Mỗi lần chạy cần giữ ngắn (mục tiêu < 3–4 phút). Chạy 2 giờ/lần là mức an toàn; muốn dày hơn phải tính lại hoặc chuyển repo công khai (không khuyến khích vì lộ dữ liệu).
- Cron của GitHub có thể **trễ vài phút đến vài chục phút** lúc cao điểm. Chấp nhận được với tin tức tổng hợp.

---

## 11. Quản lý hạn mức & chi phí

| Khoản | Chi phí |
|---|---|
| Claude (gói Pro đang có) | 0đ thêm, nhưng **dùng chung hạn mức** với việc chat |
| GitHub, Cloudflare Pages, Cloudflare Access | 0đ (gói miễn phí) |
| TTS trình duyệt | 0đ |
| **Tổng giai đoạn 1** | **0đ** |

**Cách tiết kiệm hạn mức Pro:**
- Lọc trước bằng bước ④ (chỉ gửi tiêu đề, rất ít token), chỉ tóm tắt tin quan trọng.
- Gộp nhiều tin trong một lần gọi.
- Dùng model nhẹ cho việc hàng loạt.
- Giới hạn `max_items_per_run`.
- Ghi log số tin xử lý mỗi lần để theo dõi.

**Khi nào chuyển sang API:** khi thấy hay bị chạm hạn mức (chat bị giới hạn sớm), muốn cập nhật dày hơn, hoặc cần tính năng AI trả lời trực tiếp trên web (xem mục 15). Ước tính với Haiku 5.5: ~500 tin/ngày ≈ **5 USD/tháng**.

---

## 12. Bảo mật & pháp lý

- Repo **công khai** (từ 09/12/2026); mọi khoá/token chỉ để trong GitHub Secrets; không đưa email hay thông tin cá nhân, dự án khác vào kho.
- Trang web khoá bằng Cloudflare Access, chỉ email chủ sở hữu.
- **Bản quyền:** chỉ lưu tóm tắt do AI viết + link gốc; không lưu/đăng toàn văn; không vượt paywall; tôn trọng `robots.txt`; tần suất truy cập mỗi nguồn thấp.
- Gói Claude Pro dùng cho **cá nhân**, không chia sẻ trang cho người khác như một dịch vụ.

---

## 13. Vận hành & xử lý sự cố

| Sự cố | Dấu hiệu | Cách xử lý |
|---|---|---|
| Token Claude hết hạn | Actions báo lỗi xác thực, web không có tin mới | Chạy lại `claude setup-token`, cập nhật secret |
| Chạm hạn mức Pro | Lỗi giới hạn khi gọi Claude | Pipeline bỏ qua lần chạy, lần sau làm tiếp; giảm `max_items_per_run` |
| Một nguồn đổi RSS | Nguồn đó không có tin mới | Log cảnh báo; sửa URL trong `sources.yaml` |
| JSON từ AI lỗi | Lỗi parse | Thử lại 1 lần; vẫn lỗi thì bỏ lô đó, ghi log |
| Repo phình to | Dung lượng `data/` tăng | Gộp/nén dữ liệu cũ theo tháng; giữ 90 ngày gần nhất |

- GitHub tự gửi email khi workflow thất bại.
- Trên web hiển thị "Cập nhật lần cuối: …" để biết ngay khi pipeline ngừng chạy.

---

## 14. Lộ trình phát triển (roadmap)

### Giai đoạn 1 — MVP (mục tiêu 1–2 tuần)
- [x] Khung dự án, `sources.yaml` với 26 nguồn
- [x] Pipeline ①→⑦: lấy tin, loại trùng, chấm điểm, dịch + tóm tắt (chạy thật OK: lượt đầu ~4 phút, lượt cập nhật ~1 phút)
- [x] Lớp AI `claude_cli` (+ `anthropic_api`, `mock`)
- [x] Web tĩnh: trang chủ, lọc chủ đề, tìm kiếm, xem theo ngày, thẻ tin, nút 🔊 từng tin, nghe liên tục
- [x] PWA cơ bản (cài lên màn hình chính, chế độ tối, xem offline)
- [x] GitHub Actions chạy theo lịch (nay mỗi giờ) + deploy Cloudflare Pages (không dùng Access: trang công khai)
- [x] Chạy thật trên máy với Claude (gói Pro)

### Giai đoạn 2 — Tổng hợp thông minh & nghe tốt hơn (2–3 tuần)
- [x] Bản tin sáng/tối (digest), nghe liên tục trên web
- [x] Gom sự kiện cơ bản: Claude đánh dấu tin trùng khi chấm điểm → một thẻ + dòng "Cùng đưa tin"; tin mới trùng bài đã đăng được gắn vào bài cũ
- [ ] Gom sự kiện nâng cao: trang sự kiện, cập nhật tóm tắt khi có thêm nguồn
- [x] Tìm kiếm trên web (không dấu, trong dữ liệu đã tải; Pagefind khi dữ liệu lớn)
- [x] Xem lại theo ngày (lưu trữ 90 ngày)
- [x] Theo dõi từ khoá (lưu trên thiết bị, gắn ⭐, lọc riêng) · tin đã lưu · tin mới từ lần trước
- [x] Podcast MP3 bản tin giọng tự nhiên (VieNeu-TTS mã nguồn mở, giọng Hải Đăng; dự phòng Azure), trình phát trên web, tải MP3
- [x] Nút loa từng tin đọc giọng Hải Đăng: kho công khai Carot-Boi/tin-moi-giong đọc sẵn mỗi 30 phút → GitHub Pages; chưa có thì giọng máy

### Giai đoạn 3 — Thông báo & đa góc nhìn
- [ ] Bot Telegram: gửi bản tin + tin nóng theo từ khoá (cách đơn giản nhất để có thông báo trên điện thoại)
- [x] So sánh đa góc nhìn cho sự kiện lớn (mục "🌐 Góc nhìn các bên", tin ≥ 3 báo, ≥ 2 nước)
- [ ] Nhãn nguồn (nhà nước/tư nhân, quốc gia)
- [x] Dòng thời gian sự kiện kéo dài (trường `story`, data/stories.json, chip 🕒)
- [x] Bảng giá xăng dầu (pipeline/market.py) + báo cáo tuần xăng dầu tối Chủ nhật (prompt weekly.md)

### Giai đoạn 4 — Cần API hoặc máy chủ (tuỳ nhu cầu)
- [ ] Hỏi đáp với AI về tin tức ngay trên web
- [ ] Cá nhân hoá theo thói quen đọc
- [ ] Web Push notification
- [x] Cập nhật mỗi giờ (09/12/2026, nhờ kho công khai nên Actions miễn phí); dày hơn nữa thì tốn hạn mức Pro

---

## 15. Các hướng nâng cấp chi tiết

### 15.1 Gom sự kiện & đa góc nhìn ⭐ (giá trị cao nhất)
- **Cách làm:** ở bước ⑤ yêu cầu Claude gán `cluster_id` bằng cách so với danh sách sự kiện đang mở trong 48h (gửi kèm tiêu đề các sự kiện), hoặc dùng độ giống tiêu đề/từ khoá.
- **Hiển thị:** một thẻ sự kiện → "5 nguồn đưa tin" → mở ra xem từng nguồn.
- **Đa góc nhìn:** với sự kiện ≥ 3 nguồn từ các khu vực khác nhau, Claude viết đoạn "Các bên đưa tin khác nhau thế nào": báo Việt Nam / phương Tây / Trung Quốc / Nga…
- **Cần:** chỉ gói Pro, làm được trên kiến trúc hiện tại.

### 15.2 Bản tin podcast MP3
- **Cách làm:** sau bước ⑥, gửi văn bản bản tin cho dịch vụ TTS → lưu MP3 lên **Cloudflare R2** (lưu trữ file, có gói miễn phí) → web có trình phát audio (tua, tăng tốc, nghe khi khoá màn hình).
- **Lựa chọn TTS:** Azure (giọng HoaiMy/NamMinh), Google Cloud TTS, FPT.AI, Viettel AI, Zalo AI. Đa số có gói miễn phí hằng tháng, đủ cho 2 bản tin/ngày.
- **Lợi ích:** giọng tự nhiên hơn hẳn giọng trình duyệt; nghe được như podcast.
- **Đã làm (08/12/2026):** `pipeline/podcast.py`. Giọng `vi-VN-HoaiMyNeural` qua edge-tts (miễn phí, không tài khoản, không chính thức) hoặc Azure Speech (`podcast.provider: azure`, secret `AZURE_SPEECH_KEY`/`AZURE_SPEECH_REGION`). Không dùng R2: MP3 deploy cùng web ở `/audio/`, không lưu trong git; mỗi lần chạy tải lại MP3 của 6 bản tin gần nhất từ `site_url`, tạo lại nếu mất. Bản tin JSON có trường `audio` {file, bytes, duration_s, voice, provider}. edge chặn khi mở >2 kết nối cùng lúc → `concurrency: 2`, thử lại 5/15/30 giây. Mỗi bản tin ~4 phút nghe, ~1,4 MB, tạo mất ~3 phút.

### 15.3 Thông báo tin nóng
- **Dễ nhất:** bot **Telegram**: pipeline gửi tin nhắn khi có tin điểm ≥ 9 hoặc khớp từ khoá theo dõi. Miễn phí, không cần máy chủ.
- **Khó hơn:** Web Push của PWA, cần lưu đăng ký push và gửi từ Cloudflare Workers.
- Có thể thêm: gửi bản tin qua email mỗi sáng.

### 15.4 Theo dõi từ khoá / chủ đề cá nhân
- File `config/watchlist.yaml`: ví dụ "giá vàng", "lãi suất Fed", "bất động sản", "AI", "Biển Đông".
- Tin khớp → đánh dấu ⭐, đưa lên đầu, gửi Telegram.
- Nâng cao: Claude hiểu ngữ nghĩa (tin về "SBV hạ lãi suất" khớp "lãi suất" dù khác chữ).

### 15.5 Tìm kiếm & lưu trữ
- **Pagefind:** tạo chỉ mục tìm kiếm ngay lúc build, chạy hoàn toàn trên web tĩnh, không cần máy chủ.
- Lưu trữ theo tháng; tin cũ hơn 90 ngày nén lại.
- Đánh dấu "lưu đọc sau" (lưu trong trình duyệt bằng localStorage).

### 15.6 Dòng thời gian & báo cáo tuần
- Sự kiện kéo dài (chiến sự, bầu cử, đàm phán thương mại) → trang dòng thời gian tự cập nhật.
- **Báo cáo tuần** mỗi Chủ nhật: Claude tổng kết 10 sự kiện lớn nhất tuần, xu hướng, điều cần theo dõi tuần tới.

### 15.7 Mở rộng nguồn
- Thêm nguồn chuyên ngành: tài chính (CafeF, Vietstock), công nghệ (The Verge, TechCrunch), khoa học (Nature News).
- Nguồn video: YouTube kênh tin tức (qua RSS kênh) → tóm tắt từ phụ đề.
- Dữ liệu thị trường: giá vàng, tỷ giá, VN-Index hiển thị góc trang.

### 15.8 Hỏi đáp với AI về tin tức (cần API)
- Ví dụ: "Tin này ảnh hưởng gì đến chứng khoán Việt Nam?", "Tóm tắt căng thẳng Trung Đông tuần này".
- **Vì sao cần API:** câu hỏi đến bất cứ lúc nào từ web, cần trả lời ngay. Gói Pro chỉ chạy được trong pipeline theo lịch, không phục vụ web trực tiếp được.
- **Cách làm:** Cloudflare Worker nhận câu hỏi → tìm tin liên quan trong dữ liệu → gọi Anthropic API → trả lời kèm trích dẫn nguồn.

### 15.9 Cá nhân hoá
- Ghi nhận tin bạn mở/nghe/lưu → điều chỉnh trọng số chủ đề và nguồn.
- Giai đoạn đầu lưu trong trình duyệt; về sau đồng bộ qua Cloudflare KV/D1.

### 15.10 Chuyển hạ tầng khi lớn lên
| Khi nào | Chuyển sang |
|---|---|
| Hạn mức Pro không đủ / cần cập nhật dày | Anthropic API (đổi `provider` trong settings) |
| Hết phút GitHub Actions miễn phí | VPS ~5 USD/tháng chạy cron, hoặc Cloudflare Workers Cron |
| Dữ liệu lớn, cần truy vấn | Cloudflare D1 (SQLite) hoặc Supabase (PostgreSQL) |
| Giao diện phức tạp | Next.js / SvelteKit |

---

## 16. Câu hỏi còn mở

- [ ] Chủ đề ưu tiên nhất? (ảnh hưởng nguồn tin và cách chấm điểm)
- [ ] Tần suất cập nhật mong muốn: 2 giờ/lần có đủ không?
- [ ] Giờ nhận bản tin sáng/tối cụ thể?
- [ ] Có muốn thêm/bớt nguồn nào trong danh sách mục 6?
- [ ] Có cần bot Telegram sớm (giai đoạn 1) không?

---

## 17. Nhật ký quyết định

| Ngày | Quyết định | Ghi chú |
|---|---|---|
| 2026-12-07 | Làm dạng **web PWA tĩnh** | Thay vì app native |
| 2026-12-07 | Dùng **gói Claude Pro** qua `claude -p`, không mua API giai đoạn đầu | Lớp AI tách riêng để chuyển sang API khi cần |
| 2026-12-07 | Pipeline chạy trên **GitHub Actions** (phương án B), không cần bật máy tính | Phương án A (máy nhà) và C (API trên cloud) là dự phòng |
| 2026-12-07 | Host **Cloudflare Pages** + đăng nhập **Cloudflare Access** | |
| 2026-12-07 | TTS giai đoạn 1 bằng **giọng trình duyệt** | MP3 chất lượng cao ở giai đoạn 2 |
| 2026-12-07 | Chốt 26 nguồn đã kiểm tra hoạt động (xem `config/sources.yaml`) | Loại: Guardian (403), CNN/NHK RSS gốc (ngừng cập nhật), Xinhua, CafeF. Reuters/AP/CNN/Kyodo dùng Google News RSS. Al Jazeera không lấy nội dung bài (robots.txt) |
| 2026-12-07 | Model gói Pro: `haiku` chấm điểm, `sonnet` dịch/tóm tắt | Đổi trong `config/settings.yaml` |
| 2026-12-07 | Thứ tự pipeline thực tế: chấm điểm (④) **trước** lấy nội dung (③) | Chỉ tải bài được chọn → nhanh hơn, ít truy cập báo hơn |
| 2026-12-07 | Có provider `mock` để chạy thử không tốn hạn mức | `python -m pipeline.main --provider mock` |
| 2026-12-07 | Chấm điểm dùng `sonnet` + `--effort low`, trả lời dạng dòng `số\|điểm\|chủ_đề\|trùng` thay vì JSON | Bí danh `haiku` của CLI là Haiku 4.5: bỏ qua effort, ~100s & 9k token/120 tin. Sonnet low: ~20s & 1–2k token |
| 2026-12-07 | Chấm điểm tất cả tin mới trong **một lô** (tối đa 400) + gửi kèm ~80 bài đã đăng 36h gần nhất | Để Claude phát hiện trùng sự kiện trong lô và với bài cũ (mã `D…`) |
| 2026-12-07 | Mỗi sự kiện chỉ tóm tắt 1 bài đại diện (ưu tiên nguồn lấy được nội dung), các báo khác vào `related` | Hiện "Cùng đưa tin: …" trên thẻ và khi đọc |
| 2026-12-07 | Font tiêu đề bỏ Georgia (thiếu chữ Việt có dấu kép) → Noto Serif / Cambria / Times New Roman | Văn bản lưu dạng Unicode NFC |
| 2026-12-07 | Google News RSS có thể trả 429 nếu gọi dồn dập | Thử lại 1 lần sau 4 giây; nguồn lỗi bị bỏ qua, lần chạy sau thử lại |
| 2026-12-07 | Bản tin sáng (5h–11h) / tối (17h–23h): tạo ở lượt chạy đầu tiên trong khung giờ, từ 30 tin "nóng" nhất 14 giờ qua | `data/digests/`, sonnet effort medium |
| 2026-12-07 | Từ khoá theo dõi, tin đã lưu, tin đã xem lưu bằng localStorage trên từng thiết bị | Đồng bộ đa thiết bị để giai đoạn sau (Cloudflare D1) |
| 2026-12-07 | Lưu `source_status` (số tin / lỗi từng nguồn) trong latest.json, hiện ở Cài đặt | Theo dõi sức khoẻ hệ thống không cần xem log |
| 2026-12-07 | Thêm unit test (`tests/`) + workflow `test.yml` | Không chặn workflow cập nhật tin |
| 2026-12-08 | **Lên cloud**: repo private `Carot-Boi/tin-moi`, Actions mỗi 2 giờ | Lần chạy cloud đầu: 357 tin, tóm tắt 25, bản tin tối, 101 giây |
| 2026-12-08 | Trang tại **bantinmoi.pages.dev** (dự án Pages `bantinmoi`) | `tin-moi.pages.dev`, `tinmoi.pages.dev` đã có người khác dùng |
| 2026-12-08 | **Không khoá** bằng Cloudflare Access, để công khai | Lựa chọn của chủ dự án; nội dung chỉ là tin tóm tắt |
| 2026-12-08 | Workflow `setup-pages.yml`: tạo dự án / deploy lại web không gọi AI | Dùng khi đổi tên trang hoặc deploy lại |
| 2026-12-08 | Đã xoá dự án Pages cũ `tin-moi` (tin-moi-2a3.pages.dev) | Chỉ còn `bantinmoi` |
| 2026-12-08 | `data/latest.json` **không lưu trong git**, tạo lại mỗi lần build từ `data/articles/` + `data/digests/` + `data/status.json` (nhỏ) | Tránh repo phình to (~2–3 MB/ngày → ~0,5–1 MB/ngày) |
| 2026-12-08 | **Podcast MP3** bằng edge-tts (giọng HoaiMy), đổi được sang Azure Speech bằng cấu hình | Giọng tự nhiên, miễn phí, không cần tài khoản; edge không chính thức nên có đường lui Azure và web tự về giọng máy khi lỗi |
| 2026-12-08 | MP3 **không lưu git, không dùng R2**: deploy cùng web, tải lại từ `site_url` mỗi lần chạy | Repo không phình, không cần thêm dịch vụ |
| 2026-12-08 | **Không** tạo MP3 cho từng tin; web ưu tiên giọng tự nhiên của trình duyệt (HoaiMy Online trên Edge) | Đo thử: edge-tts ~25–50 giây/tin, gần nửa số lần bị từ chối; ~300 tin/ngày sẽ vượt 2.000 phút Actions miễn phí và dễ bị chặn |
| 2026-12-09 | **Bỏ edge-tts** | Nó lấy giọng từ dịch vụ đọc riêng của trình duyệt Edge bằng cách giả làm Edge (có mã khoá chống dùng ngoài) |
| 2026-12-09 | Giọng đọc: **VieNeu-TTS v3 Turbo** (Apache 2.0, chạy CPU), giọng **Hải Đăng** (chủ dự án chọn sau khi nghe 4 giọng) | Miễn phí, không tài khoản; trên runner GitHub 2 vCPU đọc ~0,7× thời gian thật |
| 2026-12-09 | Podcast tạo trên GitHub Actions; thư viện giọng (requirements-tts.txt) chỉ cài khi có bản tin cần tạo | Không làm chậm các lần chạy khác |
| 2026-12-09 | Nút loa từng tin: **máy chủ đọc trên Hugging Face Space** (CPU miễn phí), đọc theo mã tin, vừa tạo vừa phát, lưu sẵn, lúc rảnh đọc trước | Tạo sẵn ~300 tin/ngày trên GitHub sẽ vượt 2.000 phút miễn phí; chuyển repo công khai sẽ lộ email trong lịch sử commit |
| 2026-12-09 | **Không dùng Hugging Face Space**: tạo Space Docker trả lỗi 402, CPU miễn phí nay cần gói PRO | Đã viết xong máy chủ đọc theo yêu cầu (FastAPI) nhưng gỡ khỏi repo |
| 2026-12-09 | Nút loa: **kho công khai `Carot-Boi/tin-moi-giong`** (chủ dự án đồng ý) đọc sẵn mọi tin trên trang chủ mỗi 30 phút, MP3 + `index.json` lên GitHub Pages; web phát file có sẵn | Kho công khai được chạy Actions miễn phí không giới hạn; không cần khoá; commit bằng tài khoản bot để không lộ email; file tĩnh tua được, chạy được trên iPhone |
| 2026-12-09 | **Mục theo dõi riêng `focus` = Xăng dầu** (chủ dự án làm ngành xăng dầu): Claude gắn cờ `tc` khi chấm điểm, ngưỡng 3, +2 điểm xếp hạng, thêm tối đa 8 tin/lượt ngoài giới hạn chung; tab ⛽ trên web | Một tin vẫn giữ chủ đề chính, cờ riêng giúp gom cả tin địa chính trị ảnh hưởng dầu |
| 2026-12-09 | Nguồn chuyên đề: Google News (giá xăng dầu VN), Reuters năng lượng (Google News), OilPrice.com | PetroTimes, Năng lượng Việt Nam không có RSS dùng được; Rigzone chặn 403 |
| 2026-12-09 | **Bản tin 2 bước**: Claude chọn 5–10 tin nóng (+ ≤3 tin xăng dầu) → lấy lại bài gốc (tạm, không lưu, tôn trọng robots.txt; nguồn không cho lấy thì thử báo cùng đưa tin) → viết mỗi tin 100–180 chữ | Chủ dự án muốn bản tin chỉn chu, đủ chi tiết, không đọc lướt |
| 2026-12-09 | Podcast có **mục lục** (`audio.chapters`: mốc giây từng tin); web bấm để nhảy | Trực quan hơn |
| 2026-12-09 | Tóm tắt **bắt buộc nêu ngày tháng sự việc**, cấm từ thời gian tương đối; đọc từng tin kèm giờ đăng | Nghe lại vào ngày khác vẫn hiểu tin xảy ra khi nào |

| 2026-12-09 | **Bộ hẹn giờ dự phòng**: Cloudflare Worker `tin-moi-hen-gio` (cron 7 */2 và 20,50 mỗi giờ) gọi GitHub API bấm chạy workflow nếu lần chạy gần nhất đã quá 90/20 phút; khoá `DISPATCH_TOKEN` (fine-grained, chỉ Actions của 2 kho) | Lịch GitHub với kho mới chạy trễ, bỏ lượt |
| 2026-12-09 | **Kho `tin-moi` chuyển công khai**; trước đó viết lại lịch sử để thay email cá nhân bằng email noreply của GitHub, xoá lịch sử chạy Actions cũ (bản sao lưu: `G:/tin-moi-sao-luu-2026-12-09.bundle`) | Kho riêng tư dùng chung 2.000 phút Actions/tháng với các dự án cây xăng (ước tính tổng vượt hạn mức). Tin tức không cần riêng tư; dự án cây xăng thì tuyệt đối riêng tư |

| 2026-12-10 | **Bảng giá xăng dầu** trên mục ⛽: Brent/WTI từ CSV công khai của FRED (EIA, không cần khoá; FRED chặn chuỗi nhận diện lạ nên dùng `TinMoi/0.1 (+https://bantinmoi.pages.dev)`), tỷ giá USD từ XML Vietcombank, **giá bán lẻ do Claude đọc từ bài báo** khi tóm tắt (trường `gia_ban_le`, kiểm tra khoảng giá hợp lý), kỳ điều hành tới = thứ Năm | Petrolimex mã hoá bảng giá (RSA/crypto-js) và đăng giá bằng ảnh → không lấy trực tiếp, không vượt cơ chế bảo vệ |
| 2026-12-10 | **Báo cáo tuần xăng dầu** (Chủ nhật 17–23h, `digest.weekly`, lưu như bản tin `<ngày>-tuan`, có podcast); web mặc định mở bản tin ngày, báo cáo tuần mở từ mục ⛽ | Chủ dự án làm kinh doanh xăng dầu |
| 2026-12-10 | **Dòng thời gian** (`story`) và **góc nhìn các bên** (`perspectives`, chỉ tin ≥ 3 báo ở ≥ 2 nước) do Claude viết ngay trong bước tóm tắt, không thêm lần gọi AI | Tiết kiệm hạn mức |
| 2026-12-10 | **Cập nhật mỗi giờ** (cron phút 07; Worker dự phòng phút 27 nếu 50 phút chưa chạy) | Kho công khai nên Actions không giới hạn; tốn thêm hạn mức Pro chút ít |
| 2026-12-10 | Hỏi đáp AI trên web **chưa làm**: cần Anthropic API trả tiền riêng (gói Pro không phục vụ web trực tiếp) | Chờ chủ dự án quyết |
| 2026-12-11 | Bộ giọng **`giong-doc/giong_hai_dang.py`** (một file, tự cài VieNeu-TTS, ra MP3/WAV) để dự án khác tải về dùng | Không trùng code với pipeline/voice.py để file đứng riêng được |
| 2026-12-23 | Ghim **cả thư viện phụ** của giọng đọc (`tokenizers==0.23.3`...) trong `requirements-tts.txt`, hai kho giống nhau; kho giọng dừng báo đỏ khi 3 tin đầu đều lỗi | tokenizers 1.0.0 (15/12) làm mất giọng từng tin và podcast từ 16/12 mà lượt chạy vẫn báo xanh |
| 2026-12-24 | **Thiết kế lại giao diện kiểu báo lớn**: trang nhất, trang riêng cho từng mục và từng tin (địa chỉ `#/…`), thanh điều hướng dưới cho điện thoại, một trình phát chung | Bản cũ phải cuốn hơn 2 màn hình điện thoại mới tới tin đầu tiên. Vẫn HTML/CSS/JS thuần, dùng font có sẵn của máy; không dùng ảnh của báo vì chỉ lưu tóm tắt + link |
| 2026-12-24 | **Ảnh xem trước của bài gốc** (`pipeline/images.py`): chỉ lưu địa chỉ ảnh, trình duyệt tải thẳng từ báo, ghi tên báo; bỏ ảnh ghi nguồn Reuters/AP/AFP/Getty..., báo chặn thì không lách; còn lại dùng hình tự vẽ `web/minh-hoa.svg` | Chủ dự án muốn có ảnh thật. Không chép ảnh về vì ảnh báo chí có bản quyền; tắt được từng báo bằng `image: false` |
| 2026-12-24 | **Ảnh nhỏ trong danh sách** (`image_small`, chỉ nhận bản thu nhỏ báo có sẵn, tối đa `images.small_max_kb`), **tên báo thật** cho nguồn gom nhiều báo (`multi: true` → trường `publisher`), **link chia sẻ** `/tin/<ngày>/<mã>` qua `web/_worker.js`, bảng giá xăng dầu gọn | Ảnh gốc quá nặng cho danh sách; tên nguồn cũ không cho biết báo nào; Zalo/Facebook không đọc được địa chỉ `#/…` nên cần trang riêng có tiêu đề. `_routes.json` chỉ cho `/tin/*` qua Worker, phần còn lại vẫn là file tĩnh |
| 2026-12-24 | Đọc thêm hai kiểu ngày giờ RSS lạ (VTV thiếu phút múi giờ, Tuổi Trẻ kiểu Mỹ) | Trước đó tin hai báo này lấy giờ quét làm giờ đăng nên nhiều tin trùng giờ. Nikkei không ghi giờ trong RSS, vẫn dùng giờ quét |
| 2026-12-24 | **Sang tin kế tiếp trong trang đọc** (vuốt, nút, phím mũi tên) và **chuyên mục yêu thích** (`tm.fav`, lưu trên máy). Không tải phông chữ riêng | Đọc liền mạch không phải quay ra danh sách; thay địa chỉ thay vì thêm lịch sử để nút Quay lại về thẳng danh sách. Phông có sẵn của máy đủ dấu tiếng Việt, tải thêm phông chỉ làm trang mở chậm hơn |
| 2026-12-24 | **Tự kiểm tra web** ngày 2 lần (`pipeline/check.py`, workflow `kiem-tra.yml`, Worker bấm hộ), hỏng thì mở Issue có nhắc tên chủ kho | Giọng đọc mất từ 16 đến 23/12 mà mọi lượt chạy vẫn xanh. Phải kiểm tra trên bản người đọc đang dùng, không dựa vào trạng thái lượt chạy |
| 2026-12-24 | **Tìm tin cũ 90 ngày** bằng mục lục tĩnh `data/tim/<thứ Hai>.json` (tạo khi build, không lưu git), web tải từng tuần khi bấm | Không cần máy chủ tìm kiếm. Mục lục có tiêu đề, từ khoá và tên riêng trong tóm tắt, khoảng 300 KB nén mỗi tuần, bằng nửa so với kèm cả tóm tắt |
| 2026-12-24 | **Giá bán lẻ lấy từ thông báo của Bộ Công Thương** (`market.update_official`, trang danh sách `market.official_url`), bài báo chỉ là dự phòng; gộp các bản tin về cùng một kỳ; giữ 60 kỳ và vẽ biểu đồ | Đọc từ báo bị ghi một kỳ thành hai (17/12 15:00 và 18/12 00:00) và có số làm tròn. Thông báo của Bộ có dạng cố định, robots.txt cho phép, không tốn lượt Claude. Đã nạp 8 kỳ từ 03/11, kiểm chéo khớp từng đồng |
| 2026-12-24 | **Thông báo về điện thoại bằng Web Push**: Worker `tin-moi-thong-bao` (`push/`) + Durable Object, web gọi qua `/push/*` (service binding trong `wrangler.toml` gốc), đọc `data/thong-bao.json` mỗi 10 phút | Không cần cài app hay lập bot Telegram, không tốn tiền, không cần thêm khoá: khoá ký tự tạo và nằm trong Durable Object. Không ai đăng ký thì Worker nghỉ hẳn. Tự viết phần mã hoá (RFC 8291/8292), kiểm bằng ví dụ mẫu của chuẩn (`tests/push.test.mjs`) |
| 2026-12-24 | **Đọc giọng ngay sau mỗi lượt lấy tin**: Worker hẹn giờ xem 2 phút/lần, có lượt lấy tin mới xong thì bấm chạy kho giọng; kho giọng chia tin cho tối đa 6 máy và tải giọng cũ song song; web đang mở hỏi lại danh sách giọng mỗi phút | Trước đó tin mới phải chờ 30 phút mới có giọng Hải Đăng, và web đang mở không nhận giọng vừa đọc xong nên vẫn đọc giọng máy |
| 2026-12-24 | **Bộ giọng dùng chung mặc định chạy trên GitHub Actions**, có mẫu chép vào là chạy (`giong-doc/mau-github/`) và hướng dẫn cho agent (`giong-doc/CHO-AGENT.md`) | Chủ dự án ít mở máy, muốn mọi thứ tự tạo tự chạy, không dùng tài nguyên máy |
| 2026-12-24 | **Gói mở đầu `data/dau.json`** (122 KB nén thay vì 702 KB): trang nhất hiện ngay, `latest.json` tải ngầm; trang chuyên mục chờ đủ tin. Đầu trang nhất trên máy tính tự thêm tin vào cột ngắn cho kín | Số tin tăng nên lần mở đầu tải nặng trên 4G yếu; cột giữa và cột trái trên máy tính bị hở |
| 2026-12-25 | **Thứ Năm lấy tin thêm lượt 15:10** (Worker hẹn giờ), lượt 15:27 vẫn chạy | Kỳ điều hành giá 15 giờ thứ Năm: biết giá mới sớm hơn 15–20 phút nếu Bộ Công Thương đã đăng |
| 2026-12-25 | **Giá trực tiếp từ sàn** (Brent, WTI, vàng, tiền số): trình duyệt hỏi thẳng dữ liệu công khai của Binance, OKX, Bybit, Coinbase; vàng SJC, PNJ. Thêm mục **Tiền số & Vàng** và 4 nguồn tin | Miễn phí, không cần máy chủ hay khoá; sàn này lỗi thì tự sang sàn khác |
| 2026-12-25 | Máy chủ **không hỏi giá SJC nữa**, chỉ lấy bảng PNJ (có cả giá vàng miếng SJC); trình duyệt người đọc vẫn hỏi thẳng SJC | SJC trả 403 cho máy chủ GitHub; giữ số cũ sẽ hiện giá lỗi thời và không ghi được giá mỗi ngày |
| 2026-12-28 | **Bỏ tin chỉ có tiêu đề** (trừ tin điểm 9–10, sau đó tự viết lại khi có bài đọc được); **tóm tắt dài hơn** (110–260 từ, 2–3 đoạn, tối đa 5.000 ký tự bài gốc); thêm 9 nguồn cho đọc bài và hiện ảnh | Người dùng thấy nhiều tin chỉ vài dòng: 1/4 số tin lấy qua Google News không có nội dung. Vẫn không đăng nguyên văn vì đó là bài của các báo |
| 2026-12-28 | Thêm **GMA News, TRT World, The Business Standard** (hay đăng lại tin Reuters, AFP và cho đọc bài; The Independent chặn máy chủ nên bỏ); độ dài từng tin do code tính (`summarize._length`), không để AI tự ước lượng; ghi thêm thứ trong tuần ở giờ đăng | Tin rất nóng của Reuters vẫn cụt vì không nguồn nào đọc được; bài gốc ghi "on Sunday" bị đổi sai ngày |
| 2026-12-25 | **Không lấy giá Platts Singapore**, thay bằng giá thành phẩm thế giới bình quân mỗi kỳ do Bộ Công Thương công bố | Platts là dữ liệu bán bản quyền của S&P Global; số của Bộ là công khai và là cơ sở tính giá trong nước |

> Khi có quyết định mới hoặc thay đổi, **thêm dòng vào bảng này** và cập nhật các mục liên quan.
