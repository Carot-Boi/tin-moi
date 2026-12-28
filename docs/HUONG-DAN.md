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

### Các khu vực trên web
Trang được chia như một tờ báo. **Trên điện thoại** dùng thanh 5 nút ở cạnh dưới; **trên máy tính** dùng hàng chuyên mục ở đầu trang và các nút góc phải.

| Khu vực | Có gì |
|---|---|
| **Trang chủ** (trang nhất) | Dải giá xăng dầu và tỷ giá, tin chính, các tin nổi bật, bản tin nghe, **Mới cập nhật**, rồi tới khối **Xăng dầu** và từng chuyên mục. Mỗi sự kiện chỉ chiếm ít chỗ để trang không bị một chủ đề lấn át |
| **Chuyên mục** | Danh sách mọi mục kèm số tin. Trong mỗi mục: chọn **Nổi bật** (điểm quan trọng + độ mới + số báo cùng đưa) hoặc **Mới nhất**, chọn ngày để xem lại tin cũ, bấm **Nghe** để nghe liên tục cả mục |
| **Xăng dầu** | Bảng giá và tin xăng dầu (xem dưới) |
| **Nghe** | Bản tin sáng/tối, báo cáo tuần, nghe nhanh 20 tin nổi bật của từng mục |
| **Của tôi** | Tin đã lưu, từ khoá theo dõi, nút Cài đặt |
| Nút kính lúp | Tìm tin, không cần gõ dấu ("gia vang" vẫn ra "giá vàng"), có sẵn các từ khoá được nhắc nhiều. Kết quả đầu tiên là tin 3 ngày gần nhất; bấm **Tìm cả trong tin cũ** để tìm lùi dần từng tuần, tới 90 ngày (web bắt đầu lưu tin từ 07/12/2026) |
| Nút bánh răng (góc trên bên phải) | Cài đặt: giọng đọc, tốc độ, cỡ chữ, giao diện sáng/tối, tình trạng nguồn tin |

- **Bấm vào tiêu đề** để mở trang đọc tin: tóm tắt đầy đủ, nút Nghe / Lưu / Chia sẻ, link bài gốc, góc nhìn các bên, các báo cùng đưa, diễn biến sự kiện, từ khoá.
- **Đọc liền mạch**: trong trang đọc tin, vuốt sang trái để sang tin tiếp theo, sang phải để về tin trước (hoặc bấm hai mũi tên ở góc trên, khung **Tin tiếp theo** ở cuối tin, phím ← → trên máy tính). Thứ tự theo danh sách bạn vừa mở.
- **Chuyên mục yêu thích**: bấm ngôi sao ở trang **Chuyên mục** hoặc đầu mỗi mục để đưa mục đó lên đầu thanh chuyên mục và lên trước ở trang nhất. Lưu trên máy đang dùng.
- Nút **Quay lại** của điện thoại đưa về đúng chỗ đang xem trong danh sách, kể cả sau khi đã vuốt qua nhiều tin.
- Dòng đỏ **"N tin mới từ lần bạn ghé trước"** ở trang chủ: bấm để xem riêng các tin đó. Khi web có tin mới lúc bạn đang mở, sẽ hiện nút **"Có tin mới, bấm để xem"**.
- Đang nghe thì có **trình phát** ở cạnh dưới, giữ nguyên khi chuyển trang: đổi tốc độ, tạm dừng, tin sau, tắt. Bấm tên tin để mở tin đang đọc.

### ⛽ Mục Xăng dầu
- Mục **Xăng dầu** gom mọi tin liên quan thị trường xăng dầu: giá xăng dầu trong nước và kỳ điều hành, giá dầu thế giới, OPEC+, nguồn cung, nhà máy lọc dầu, doanh nghiệp xăng dầu, khí đốt, và các sự kiện địa chính trị, trừng phạt ảnh hưởng tới dầu.
- Claude đánh dấu tin xăng dầu khi chấm điểm. Một tin vẫn ở chủ đề chính (ví dụ tin OPEC+ ở Kinh tế) và có thêm nhãn **Xăng dầu**.
- Tin xăng dầu được ưu tiên: tin nhỏ (điểm từ 3) vẫn được dịch, và có thêm tối đa 8 chỗ mỗi lần cập nhật, không chiếm chỗ tin chung.
- Có thêm 3 nguồn chuyên về xăng dầu: tin giá xăng dầu của báo Việt Nam (qua Google News), Reuters mảng năng lượng, OilPrice.com.
- **Bảng giá xăng dầu** ở đầu mục Xăng dầu (bản gọn; bấm **Bảng giá đầy đủ, biểu đồ và nguồn** để mở hết):
  - **Giá bán lẻ trong nước** từng mặt hàng, mức tăng giảm so với kỳ trước, thời điểm áp dụng. Web đọc thẳng thông báo của **Bộ Công Thương** mỗi giờ, kèm link thông báo gốc. Khi Bộ chưa đăng, Claude đọc tạm giá từ bài báo (có ghi rõ), sau đó tự thay bằng số của Bộ. Đây là giá tối đa vùng 1.
  - **Diễn biến giá trong nước**: biểu đồ E5, E10, diesel qua các kỳ điều hành từ 03/11/2026 (chạm vào để xem giá từng kỳ) và bảng số từng kỳ, bấm ngày để mở thông báo gốc. Web giữ tối đa 60 kỳ, hơn một năm.
  - **Kỳ điều hành tới**: thứ Năm tuần tới (dự kiến, theo Nghị định 80/2023).
  - **Dầu thô Brent, WTI**: giá mới nhất, tăng giảm so với phiên trước và 7 ngày, đường giá 30 phiên (rê chuột hoặc chạm vào đường để xem giá từng ngày). Số liệu giao ngay của EIA Mỹ qua FRED, chậm 1–3 ngày.
  - **Tỷ giá USD** Vietcombank (mua, bán).
- **Dầu thô trên sàn điện tử**: giá Brent, WTI trực tiếp từ Binance, OKX, Bybit, tự đổi mỗi 5 giây khi đang mở trang, có biểu đồ 7 ngày. Chấm xanh là đang nối với sàn. Đây là hợp đồng chạy 24/7 cả ngày nghỉ, có thể lệch nhẹ so với sàn ICE, NYMEX.
- **Giá thành phẩm thế giới** (RON 92, RON 95, diesel, mazut): số bình quân mỗi kỳ do Bộ Công Thương công bố khi điều hành giá, có bảng các kỳ trước. Giá Platts Singapore hằng ngày là dữ liệu bán bản quyền nên web không có.
- Mục **Tiền số & Vàng**: giá 12 đồng tiền số lớn trực tiếp từ sàn, so giá giữa Binance, OKX, Bybit, Coinbase; giá vàng SJC, PNJ trong nước (hỏi lại mỗi 5 phút), giá vàng thế giới trực tiếp, mức quy đổi ra đồng/lượng và chênh lệch với SJC; kèm tin tiền số và giá vàng.
- Màu trên cả web: xanh là tăng, đỏ là giảm.
- **📊 Báo cáo tuần xăng dầu**: tối Chủ nhật (17–23 giờ), Claude tổng kết tuần: giá dầu thế giới, các kỳ điều hành giá trong nước, sự kiện chính, doanh nghiệp và chính sách, tuần tới cần theo dõi. Có podcast giọng Hải Đăng, mở bằng nút báo cáo tuần trong bảng giá hoặc trong mục Nghe. Muốn tạo ngay: Actions → **Cập nhật tin** → **Run workflow**, ô "Bản tin" chọn `tuan`.

### Dòng sự kiện
- Mục **Dòng sự kiện** (cuối trang chủ, hoặc trong Chuyên mục) liệt kê các sự kiện kéo dài nhiều ngày (chiến sự, thuế quan, kỳ điều hành giá xăng…). Bấm một sự kiện để xem các tin từ đầu đến nay, xếp theo ngày, mới nhất ở trên.
- Claude ghi tên dòng sự kiện khi tóm tắt từng tin. Một sự kiện hiện ra khi có ít nhất 3 tin trong 2 ngày (giữ 30 ngày).
- Tin thuộc một sự kiện có phần **Diễn biến sự kiện** ở trang đọc tin: bấm để mở toàn bộ diễn biến.

### Góc nhìn các bên
- Tin được từ 3 báo trở lên ở ít nhất 2 nước cùng đưa có thêm mục **Góc nhìn các bên** ở trang đọc tin: Claude so sánh các báo nhấn mạnh điều gì, dùng cách gọi nào, ví dụ báo Việt Nam, báo phương Tây, báo Trung Quốc.

### 🎧 Bản tin sáng / tối (podcast)
- Mở mục **Nghe**, hoặc bấm nút phát ở khung bản tin trên trang chủ. Claude chọn **5–10 tin nóng nhất** trong khoảng 14 giờ qua, tuỳ hôm nhiều hay ít sự kiện, cộng mục **⛽ Góc xăng dầu** tối đa 3 tin nếu có tin đáng kể.
- **Mỗi tin được viết kỹ**: Claude đọc lại bài gốc rồi viết khoảng 100–180 chữ (40–70 giây nghe). Tin nêu rõ ngày giờ, diễn biến, con số, nguyên nhân, tác động và điều cần theo dõi. Tin nào tư liệu ít thì viết ngắn hơn, không bịa thêm.
- Bản tin dài khoảng 6–12 phút.
- **Mục lục** ngay dưới trình phát: mỗi dòng là một tin, có mốc thời gian trong podcast. **Bấm một tin để nghe từ tin đó.**
- **Bản tin sáng** được tạo ở lần cập nhật đầu tiên trong khoảng 5h–11h, **bản tin tối** trong khoảng 17h–23h (giờ Việt Nam).
- Bấm **nút tròn đỏ** để nghe bản tin bằng **giọng người đọc tự nhiên** (file MP3, giọng nam **Hải Đăng**). Có thanh tua, nút lùi/tới 15 giây, và nghe được khi tắt màn hình điện thoại.
- **Tải MP3** để lưu về máy, nghe offline hoặc gửi cho người khác.
- **Nghe bằng giọng máy**: đọc bằng giọng có sẵn của điện thoại/máy tính (dùng khi podcast chưa có hoặc lỗi; app tự chuyển sang giọng máy nếu không tải được MP3).
- Podcast được tạo vài phút sau khi bản tin được viết. Khi chưa có podcast, bấm nút phát sẽ đọc bằng giọng máy.
- "Đọc toàn văn bản tin" để đọc chữ. Phần **Bản tin trước** để nghe lại các bản tin cũ (podcast giữ cho 6 bản tin gần nhất).
- Chạy tay để tạo lại bản tin ngay: GitHub → tab **Actions** → **Cập nhật tin** → **Run workflow**, ô "Bản tin" chọn `sang` hoặc `toi`.

### Ảnh trong tin
- Ảnh lớn ở tin chính, tin đầu mỗi khối, tin đầu mỗi chuyên mục và trong trang đọc tin; ảnh nhỏ cạnh từng tin trong danh sách (bản thu nhỏ của báo, để đỡ tốn dữ liệu). Tin không có ảnh nhỏ thì chỉ hiện chữ.
- **"Ảnh: tên báo"**: ảnh xem trước của bài gốc, trình duyệt tải thẳng từ trang báo. Web chỉ lưu địa chỉ ảnh, không chép ảnh về. Trong trang đọc tin, bấm tên báo để mở bài có ảnh đó.
- **"Minh họa"**: hình vẽ theo chủ đề, dùng khi bài không có ảnh, báo không cho trang khác hiện ảnh, hoặc ảnh là của hãng ảnh (Reuters, AP, AFP, Getty...).
- **Một báo yêu cầu gỡ ảnh:** thêm dòng `image: false` cho báo đó trong `config/sources.yaml`; ảnh cũ của báo đó cũng ngừng hiện. **Tắt hết ảnh thật:** đặt `images.enabled: false` trong `config/settings.yaml`.

### Thông báo về điện thoại
- Bật trong **Cài đặt → Thông báo**, hoặc bấm **Báo cho tôi khi có giá mới** trong bảng giá xăng dầu. Có ba loại, chọn loại nào nhận loại đó:
  - **Giá xăng dầu mới**: trong khoảng một giờ sau khi Bộ Công Thương công bố, có sẵn giá E5, E10, diesel và mức tăng giảm.
  - **Tin rất nóng** (điểm từ 9): nhiều nhất 3 tin mỗi ngày, mỗi sự kiện báo một lần mỗi ngày, không báo từ 22 giờ đến 6 giờ.
  - **Bản tin sáng, tối** đã có podcast.
- Bấm thông báo để mở đúng tin. Nút **Gửi thử một thông báo** để kiểm tra máy có nhận được không.
- **iPhone**: phải thêm Tin Mới vào màn hình chính rồi mở từ đó mới bật được (iOS 16.4 trở lên). **Android**: bật thẳng trong Chrome.
- Mỗi máy bật riêng. Hệ thống chỉ lưu địa chỉ nhận thông báo do trình duyệt cấp và loại đã chọn, không lưu tên hay email. Bỏ chọn cả ba là xoá.

### Web tự báo khi hỏng
- Mỗi ngày hai lần (khoảng 8:45 và 20:45), web tự kiểm tra bản thật: có cập nhật đều không, có tin mới không, bao nhiêu báo bị lỗi, giọng Hải Đăng và podcast có đủ không, bảng giá có cũ không, link chia sẻ có mở được không.
- Có gì hỏng thì GitHub mở một mục **"Web Tin Mới đang có lỗi"** trong trang **Issues** của kho và gửi email cho bạn. Web chạy tốt lại thì mục đó tự đóng.
- Nhận email như vậy thì mở Claude Code trong thư mục dự án và nhắn "web báo lỗi, xem giúp tôi".
- Muốn thử xem email có tới không: Actions → **Tự kiểm tra web** → **Run workflow**, đánh dấu ô "Gửi thử một báo lỗi giả".
- Trong **Cài đặt → Tình trạng nguồn tin & hệ thống** có dòng cho biết bao nhiêu tin đã có giọng đọc sẵn.

### Nhãn và nút trên từng tin
- **Tin nhanh** (ghi ở cuối bài): tin rất nóng mà các báo mới có tiêu đề. Khi có báo cho đọc bài, web tự viết lại đầy đủ, link cũ vẫn dùng được. Tin thường mà chỉ có tiêu đề thì web không đăng.
- **Tin nóng**: điểm quan trọng từ 8 trở lên. **Theo dõi: …**: tin khớp từ khoá của bạn.
- "N báo đưa tin": số báo cùng đưa sự kiện này. Mở tin ra để xem từng báo và bấm sang bài của báo đó.
- Tai nghe = nghe từ tin này trở xuống; dấu trang = lưu hoặc bỏ lưu; **Chia sẻ** (trong trang đọc tin) = gửi qua Zalo, Messenger... hoặc chép lại. Link gửi đi là trang tin trên Tin Mới (`/tin/<ngày>/<mã>`), hiện sẵn tiêu đề và tóm tắt; link còn mở được trong 90 ngày.
- Tin đã đọc hoặc đã nghe có tiêu đề nhạt màu hơn. Tin bằng tiếng nước ngoài có kèm tiêu đề gốc ở trang đọc tin.

### Nghe đọc
- Nút tai nghe ở từng tin và nút **Nghe** ở đầu mỗi mục đọc bằng **giọng tự nhiên Hải Đăng** (giống podcast). Trình phát hiện **"Giọng Hải Đăng"**.
  - Mỗi tin mở đầu bằng nguồn và giờ đăng, ví dụ "Tin từ VnExpress, đăng lúc 7 giờ 37 ngày 9 tháng 12". Nội dung tóm tắt luôn ghi ngày tháng cụ thể của sự việc, không dùng "hôm nay", "hôm qua".
  - Giọng được đọc sẵn khoảng 5–10 phút sau khi tin lên trang; web đang mở tự nhận giọng mới, không cần tải lại. Trong lúc chờ, hoặc với tin cũ hơn 3 ngày, app đọc bằng giọng có sẵn của máy (trình phát hiện "Giọng máy").
  - Tắt trong Cài đặt → "Đọc tin bằng giọng tự nhiên" nếu muốn luôn dùng giọng máy.
- Giọng máy: app tự chọn giọng tự nhiên nhất có trên máy. Trên máy tính, trình duyệt Microsoft Edge có giọng Hoài My tự nhiên.
- Nút **Nghe** ở đầu mỗi mục đọc lần lượt các tin trong mục đó; **Nghe tin chính** ở trang chủ đọc từ tin chính trở xuống.
- Trình phát dưới cùng: **1.0×** (bấm để đổi tốc độ), tạm dừng, tin sau, dấu X để tắt.
- Mặc định app **giữ màn hình sáng** khi đang đọc, vì phần lớn điện thoại sẽ dừng đọc khi tắt màn hình. Có thể tắt trong Cài đặt.
- **Chưa có giọng tiếng Việt?** Mở Cài đặt để xem hướng dẫn cài theo từng loại máy:
  - Android: Cài đặt → Hệ thống → Ngôn ngữ → Chuyển văn bản thành giọng nói → cài dữ liệu Tiếng Việt.
  - iPhone: Cài đặt → Trợ năng → Nội dung được đọc → Giọng nói → Tiếng Việt (tải giọng "Linh").
  - Windows: dùng trình duyệt **Edge** (có giọng tiếng Việt online), hoặc Cài đặt → Thời gian & ngôn ngữ → Giọng nói → thêm Tiếng Việt.

### Theo dõi từ khoá
**Của tôi** → **Theo dõi từ khoá** → gõ ví dụ `giá vàng, Fed, AI, Biển Đông` → **Thêm**. Tin nào chứa từ khoá sẽ có nhãn "Theo dõi" và được gom riêng ở trang này. Bấm vào từ khoá để bỏ theo dõi.

> Từ khoá, tin đã lưu và cài đặt được lưu **trên từng thiết bị** (điện thoại và máy tính lưu riêng).

### Cài lên màn hình chính điện thoại
- **Android (Chrome):** mở trang → menu ⋮ → **Thêm vào màn hình chính** / **Cài đặt ứng dụng**.
- **iPhone (Safari):** mở trang → nút **Chia sẻ** → **Thêm vào MH chính**.

Sau khi cài, app mở toàn màn hình như ứng dụng thật và **xem được tin đã tải cả khi mất mạng**.

### Phím tắt (máy tính)
`Space` đọc / tạm dừng · `←` `→` tin trước / sau · `/` tìm kiếm · `Esc` dừng đọc.

---

## B. Đưa lên cloud: làm một lần, khoảng 30 phút

Sau khi làm xong, hệ thống **tự chạy mỗi giờ trên máy chủ của GitHub**. Máy tính của bạn có thể tắt; bạn chỉ cần mở trang web trên điện thoại.

```
GitHub Actions (mỗi giờ) → lấy tin → Claude (gói Pro) dịch/tóm tắt → Cloudflare Pages → điện thoại của bạn
```

### Bước 1: Kho code trên GitHub ✅ (đã xong)
Claude đã tạo repo https://github.com/Carot-Boi/tin-moi và đẩy code lên (08/12/2026). Từ 09/12/2026 kho này **công khai** (xem Phần F).
Workflow **Cập nhật tin** đang **tạm tắt** cho tới khi có đủ secret (tránh email báo lỗi mỗi giờ).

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

Xong. Từ giờ hệ thống **tự chạy mỗi giờ**. Nếu một lần chạy lỗi, GitHub sẽ gửi email báo cho bạn.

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
| Đổi tần suất cập nhật | `.github/workflows/update.yml`, dòng `cron: "7 * * * *"` (đang là mỗi giờ, giờ UTC). Ví dụ mỗi 3 giờ: `"7 */3 * * *"` |
| Tóm tắt nhiều/ít tin mỗi lần | `config/settings.yaml` → `select.max_items_per_run` |
| Ngưỡng điểm để được tóm tắt | `select.min_importance` (1–10) |
| Giờ bản tin sáng/tối, số tin | `config/settings.yaml` → `digest` |
| Mục theo dõi riêng (đang là Xăng dầu) | `config/settings.yaml` → `focus`: tên, biểu tượng, mô tả chủ đề cho Claude, ngưỡng điểm, số tin mỗi lần, số tin trong podcast (`digest_items`). Nguồn chuyên đề ở cuối `config/sources.yaml` |
| Số tin trong podcast | `digest.min_items` / `digest.max_items` (đang 5–10); độ dài mỗi tin trong `pipeline/prompts/digest.md` |
| Giọng podcast | `config/settings.yaml` → `podcast.voice` (mặc định `"Hải Đăng"`). Các giọng khác: Ngọc Huyền, Mai Anh, Thùy Dung (nữ), Thiện Minh, Quang Sơn (nam)… Đổi giọng thì 2 bản tin gần nhất được tạo lại |
| Giọng nút loa từng tin | Biến `VOICE` trong kho `Carot-Boi/tin-moi-giong` (nhờ Claude đổi); đổi giọng thì mọi tin được đọc lại |
| Tắt podcast | `podcast.provider: off` (web quay về giọng máy) |
| Văn phong dịch / tóm tắt / bản tin | `pipeline/prompts/summarize.md`, `digest.md`; tiêu chí chấm điểm: `rank.md` |
| Model / mức suy nghĩ | `ai.cli_model_*` (sonnet/opus), `ai.cli_effort_*` (low/medium/high) |
| Chuyển sang API (khi hết hạn mức Pro) | `ai.provider: anthropic_api`, thêm `anthropic` vào `requirements.txt`, thêm secret `ANTHROPIC_API_KEY` và truyền vào bước "Chạy pipeline" trong `update.yml` |

Sửa xong thì commit và push lên GitHub; lần chạy kế tiếp sẽ dùng cấu hình mới. Bạn cũng có thể nhờ Claude sửa.

### Giọng đọc tự nhiên: hoạt động thế nào
- Giọng **Hải Đăng** do **VieNeu-TTS** tạo ra. Đây là mô hình AI đọc tiếng Việt mã nguồn mở (giấy phép Apache 2.0), học từ hơn 10.000 giờ giọng đọc. Chạy trên máy tính thường, không cần tài khoản hay khoá của công ty nào.
- **Podcast** được tạo ngay trên máy chủ GitHub trong lần cập nhật có bản tin mới (bản tin 4 phút mất khoảng 3 phút).
- **Nút loa từng tin**: kho GitHub công khai **Carot-Boi/tin-moi-giong** đọc các tin mới thành file MP3 ngay sau mỗi lượt cập nhật (chia cho tối đa 6 máy; dự phòng 30 phút một lần) và đưa lên GitHub Pages (https://carot-boi.github.io/tin-moi-giong). GitHub cho kho công khai chạy miễn phí không giới hạn. Web phát thẳng file có sẵn nên bấm là nghe, tua được.
- Hai kho `tin-moi` và `tin-moi-giong` đều công khai: chỉ có code và tin tóm tắt, không có khoá bí mật hay email. Các kho dự án cây xăng vẫn riêng tư.
- **Dùng giọng này cho dự án khác**: thư mục `giong-doc/` có file `giong_hai_dang.py` gói gọn cả bộ giọng. Tải một file về là đọc được ra MP3/WAV, tự cài thư viện lần đầu. Hướng dẫn: `giong-doc/README.md` (https://github.com/Carot-Boi/tin-moi/tree/main/giong-doc).
- Không cần làm gì thêm. (Hugging Face Space đã thử nhưng loại máy chủ này nay cần gói PRO 9 USD/tháng nên không dùng; tài khoản và secret `HF_TOKEN` có thể xoá.)

### Bộ hẹn giờ dự phòng (Cloudflare)
Lịch chạy của GitHub hay bị trễ hoặc bỏ lượt với kho mới. Vì vậy có thêm một "đồng hồ" trên Cloudflare (Worker `tin-moi-hen-gio`, miễn phí):
- Phút 27 mỗi giờ: nếu "Cập nhật tin" chưa chạy trong 50 phút qua (GitHub lẽ ra tự chạy lúc phút 07) thì bấm chạy giúp.
- Phút 20 và 50 mỗi giờ: nếu kho giọng chưa chạy trong 20 phút qua thì bấm chạy giúp.
- Worker cần khoá GitHub `DISPATCH_TOKEN` (fine-grained, chỉ 2 kho tin-moi và tin-moi-giong, chỉ quyền Actions). Lưu khoá: copy khoá rồi chạy `(Get-Clipboard -Raw) -replace '\s','' | gh secret set DISPATCH_TOKEN --repo Carot-Boi/tin-moi`, sau đó vào Actions chạy lại workflow **Bộ hẹn giờ dự phòng (Cloudflare)**.

### Dự phòng: Azure Speech (chính thức, giọng Hoài My)
Nếu muốn giọng Hoài My cho podcast: tạo tài nguyên **Speech** gói **Free F0** trên portal.azure.com (cần thẻ để xác minh, gói F0 không bao giờ tính tiền), lưu khoá bằng `gh secret set AZURE_SPEECH_KEY --repo Carot-Boi/tin-moi` và `gh secret set AZURE_SPEECH_REGION --repo Carot-Boi/tin-moi --body southeastasia`, rồi nhờ Claude đổi `podcast.provider: azure`.

---

## E. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Web báo "Đã N giờ chưa có lần cập nhật mới" | Lần chạy trên GitHub bị lỗi | GitHub → Actions → mở lần chạy đỏ → xem log bước "Chạy pipeline" |
| Log: `Failed to authenticate` / `OAuth` | Token Claude hết hạn hoặc bị thu hồi | Chạy lại `claude setup-token`, cập nhật secret `CLAUDE_CODE_OAUTH_TOKEN` |
| Log: lỗi giới hạn / rate limit | Chạm hạn mức gói Pro (dùng chung với việc chat) | Tự hồi sau vài giờ. Giảm `max_items_per_run`, giãn `cron` (3–4 giờ/lần), hoặc chuyển sang API |
| Một báo không có tin | Báo đổi RSS hoặc chặn truy cập | Cài đặt → Tình trạng nguồn tin để xem báo nào lỗi; sửa URL trong `sources.yaml` hoặc tắt nguồn đó |
| Reuters/AP/CNN/Kyodo thỉnh thoảng lỗi `HTTP 429` | Google News tạm giới hạn | Không cần làm gì, lần sau tự lấy lại |
| Bước Deploy lỗi | Sai `CLOUDFLARE_*` secret, hoặc tên dự án Pages khác `bantinmoi` | Kiểm tra lại Bước 3 |
| Không nghe được / giọng nước ngoài | Máy chưa có giọng tiếng Việt | Phần A → Nghe đọc |
| Bản tin không có podcast (chỉ có giọng máy) | Tạo giọng lỗi trong lần chạy đó | Lần chạy sau (1 giờ) tự tạo lại. Nhiều ngày liền không có: xem log dòng `Podcast ... lỗi` |
| Nút loa luôn đọc giọng máy, trình phát không hiện "Giọng Hải Đăng" | Tin chưa được đọc sẵn, kho tin-moi-giong lỗi, hoặc đã tắt trong Cài đặt | Kiểm tra Cài đặt → "Đọc tin bằng giọng tự nhiên"; xem tab Actions của github.com/Carot-Boi/tin-moi-giong |
| Điện thoại dừng đọc khi tắt màn hình | Giới hạn của trình duyệt điện thoại | Bật "Giữ màn hình sáng" (mặc định đã bật) |
| Giao diện chưa đổi sau khi cập nhật | Trình duyệt giữ bản cũ | Đóng app mở lại (app tự tải bản mới); hoặc kéo để tải lại |

---

## F. Chi phí & hạn mức

| Khoản | Chi phí |
|---|---|
| Claude | Dùng gói **Pro** đang có (không trả thêm), nhưng **dùng chung hạn mức** với việc chat |
| GitHub (Actions) | Miễn phí **không giới hạn** vì kho `tin-moi` và `tin-moi-giong` đều công khai (từ 09/12/2026). Nhờ vậy app không ăn vào 2.000 phút miễn phí/tháng dành cho các kho riêng tư (dự án cây xăng) |
| Cloudflare Pages + Access | Miễn phí |
| Giọng đọc | Miễn phí: VieNeu-TTS mã nguồn mở. Podcast chạy trên GitHub; nút loa đọc sẵn trên kho công khai tin-moi-giong (GitHub miễn phí không giới hạn cho kho công khai) |

**Mức dùng AI đo được (07/12/2026):**
- Lần chạy cập nhật (mỗi giờ): 1 lần chấm điểm (~10 giây) và 1–3 lần dịch/tóm tắt (~30–60 giây mỗi lần).
- Bản tin: 2 lần mỗi ngày (~50 giây mỗi lần).
- Tổng cộng khoảng 25–40 lần gọi Claude mỗi ngày.

Gói Pro không công bố con số hạn mức cụ thể. Theo dõi vài ngày đầu: nếu thấy việc chat với Claude bị giới hạn sớm hơn bình thường, hãy giãn lịch chạy hoặc giảm số tin (Phần D).
