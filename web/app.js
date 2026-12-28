/* Giao diện Tin Mới
 * - Dữ liệu: data/dau.json (gói mở đầu: chỉ các tin trang nhất cần, hiện ngay), sau đó tải ngầm data/latest.json (tin 3 ngày + bản tin + bảng giá), data/articles/<ngày>.json, data/stories.json,
 *   data/tim/<thứ Hai>.json (mục lục tìm tin cũ, mỗi tuần một file).
 * - Điều hướng bằng địa chỉ (#/muc/the-gioi, #/tin/<mã>…): nút Quay lại của điện thoại dùng được, giữ chỗ đang cuộn.
 *     #/ trang nhất · #/tat-ca · #/muc · #/muc/<chủ đề> · #/xang-dau · #/tin/<mã> · #/su-kien[/<mã>]
 *     #/nghe[/<mã bản tin>] · #/cua-toi[/theo-doi] · #/chua-xem · #/tim
 * - Đọc tin bằng TTS (tts.js); podcast dùng thẻ <audio> riêng; cả hai hiện chung một trình phát.
 * - Trong trang đọc tin: vuốt ngang (hoặc nút, phím mũi tên) sang tin kế tiếp của danh sách vừa mở.
 * - Lưu cục bộ (localStorage): cài đặt, chuyên mục yêu thích, từ khoá theo dõi, tin đã lưu, tin đã xem, lần truy cập trước.
 */
(function () {
  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const TZ = "Asia/Ho_Chi_Minh";
  const PAGE = 30;
  const LS = {
    font: "tm.font", theme: "tm.theme", wake: "tm.wake", watch: "tm.watch",
    saved: "tm.saved", read: "tm.read", lastVisit: "tm.lastVisit", fav: "tm.fav", push: "tm.push",
  };

  /* ── Lưu trữ cục bộ ── */
  const store = {
    get(key, def) {
      try { const v = localStorage.getItem(key); return v === null ? def : JSON.parse(v); } catch { return def; }
    },
    set(key, val) { try { localStorage.setItem(key, JSON.stringify(val)); } catch { /* đầy bộ nhớ */ } },
  };

  const state = {
    data: null,
    articles: [],
    byId: new Map(),
    old: [],                                 // tin cũ đã tải để tìm kiếm (từng tuần, mới trước)
    oldWeeks: 0,                             // số tuần đã tải
    days: {},                                // ngày → tin của ngày đó (đã tải)
    visible: [],                             // các tin trên trang đang mở, đúng thứ tự (để đọc liên tục)
    flow: [],                                // mã các tin của danh sách vừa mở: để sang tin trước / tin sau
    fav: store.get(LS.fav, []),              // chuyên mục yêu thích, theo thứ tự đánh dấu
    watch: store.get(LS.watch, []),
    saved: store.get(LS.saved, {}),          // id → bài (để xem lại cả khi bài đã cũ)
    read: new Set(store.get(LS.read, [])),
    lastVisit: store.get(LS.lastVisit, null),
  };

  /* ── Tiện ích ── */
  function parts(iso) {
    const f = new Intl.DateTimeFormat("vi-VN", { timeZone: TZ, hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", hour12: false });
    return Object.fromEntries(f.formatToParts(new Date(iso)).map((p) => [p.type, p.value]));
  }
  function fmtDateTime(iso) { const o = parts(iso); return `${o.hour}:${o.minute} ${o.day}/${o.month}`; }
  function fmtTime(iso) { const o = parts(iso); return `${o.hour}:${o.minute}`; }
  function timeAgo(iso) {
    const diff = (Date.now() - new Date(iso).getTime()) / 1000;
    if (diff < 60) return "vừa xong";
    if (diff < 3600) return `${Math.floor(diff / 60)} phút trước`;
    if (diff < 86400) return `${Math.floor(diff / 3600)} giờ trước`;
    return fmtDateTime(iso);
  }
  function fmtDay(day) {
    const [y, m, d] = day.split("-").map(Number);
    return new Date(Date.UTC(y, m - 1, d, 5)).toLocaleDateString("vi-VN", { timeZone: TZ, weekday: "long", day: "2-digit", month: "2-digit", year: "numeric" });
  }
  // ngày (giờ Việt Nam) của file chứa tin: data/articles/<ngày>.json
  const dayOf = (a) => new Date(a.fetched_at || a.published_at).toLocaleDateString("en-CA", { timeZone: TZ });
  const fmtNum = (n, d = 0) => Number(n).toLocaleString("vi-VN", { minimumFractionDigits: d, maximumFractionDigits: d });
  const fmtDM = (iso) => { const [, m, d] = iso.slice(0, 10).split("-"); return `${d}/${m}`; };
  function fmtDur(s) { s = Math.max(0, Math.round(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }
  function safeUrl(u) {
    try { const url = new URL(u); return /^https?:$/.test(url.protocol) ? url.href : "#"; } catch { return "#"; }
  }
  function norm(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
  }
  function nfcDeep(o) {
    if (typeof o === "string") return o.normalize("NFC");
    if (Array.isArray(o)) return o.map(nfcDeep);
    if (o && typeof o === "object") return Object.fromEntries(Object.entries(o).map(([k, v]) => [k, nfcDeep(v)]));
    return o;
  }
  // Tạo phần tử: h("a.link", { href, onclick }, con1, "chữ", …). Chữ luôn là textContent, không chèn HTML.
  function h(sel, props, ...kids) {
    const [tag, ...cls] = sel.split(".");
    const e = document.createElement(tag || "div");
    if (cls.length) e.className = cls.join(" ");
    for (const [k, v] of Object.entries(props || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k.startsWith("on")) e[k] = v;
      else if (k === "text") e.textContent = v;
      else e.setAttribute(k, v === true ? "" : v);
    }
    e.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
    return e;
  }
  const NS = "http://www.w3.org/2000/svg";
  function icon(name) {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("class", "ic");
    s.setAttribute("aria-hidden", "true");
    const u = document.createElementNS(NS, "use");
    u.setAttribute("href", `#i-${name}`);
    s.append(u);
    return s;
  }
  function setIcon(btn, name) { $("use", btn).setAttribute("href", `#i-${name}`); }
  const ext = (url) => ({ href: safeUrl(url), target: "_blank", rel: "noopener noreferrer" });

  let toastTimer;
  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 2500);
  }

  /* ── Tin: tra cứu ── */
  function srcOf(id) { return (state.data?.sources || {})[id] || { name: id }; }
  const srcName = (x) => x.publisher || srcOf(x.source_id).name; // báo thật khi tin đến từ nguồn gom nhiều báo
  function catName(k) { return (state.data.categories || {})[k] || k; }
  const focus = () => state.data.focus || {};
  function countryName(cc) {
    try { return cc ? new Intl.DisplayNames(["vi"], { type: "region" }).of(cc) : ""; } catch { return ""; }
  }
  function hotScore(a) {
    const ageH = (Date.now() - new Date(a.published_at).getTime()) / 3.6e6;
    return (a.importance || 5) + 0.4 * Math.min((a.related || []).length, 4) - ageH / 12;
  }
  const sortHot = (l) => { const s = new Map(l.map((a) => [a, hotScore(a)])); return [...l].sort((a, b) => s.get(b) - s.get(a)); };
  const sortNew = (l) => [...l].sort((a, b) => b.published_at.localeCompare(a.published_at));
  function haystack(a) {
    if (!a._hay) Object.defineProperty(a, "_hay", { value: norm(`${a.title_vi} ${a.summary_vi || a.names} ${(a.keywords || []).join(" ")} ${a.title_orig} ${srcName(a)}`) });
    return a._hay;
  }
  // Mục Tiền số & Vàng: tin xếp vào mục đó, thêm tin ở mục khác có nói rõ tiền số hoặc giá vàng
  const MONEY = "tien-so";
  const MONEY_RE = /\b(bitcoin|crypto|ethereum|stablecoin|blockchain|binance|coinbase|tien (ma hoa|so|dien tu|ao)|tai san (ma hoa|so)|gia vang|vang (mieng|nhan|sjc|the gioi)|thi truong vang)\b/;
  function moneyHit(a) { return a.category === MONEY || MONEY_RE.test(norm(`${a.title_vi} ${(a.keywords || []).join(" ")}`)); }
  function watchHit(a) { return state.watch.find((k) => haystack(a).includes(norm(k))) || null; }
  function isNew(a) { return !!state.lastVisit && a.fetched_at > state.lastVisit; }
  const storyKey = (s) => (s || "").toLowerCase().replace(/[–—]/g, "-").split(/\s+/).join(" ");
  function storyOf(a) { return a.story ? (state.data.stories || []).find((s) => s.id === storyKey(a.story)) : null; }
  function register(list) { list.forEach((a) => { if (!state.byId.has(a.id)) state.byId.set(a.id, a); }); return list; }

  function markRead(id) {
    if (state.read.has(id)) return;
    state.read.add(id);
    store.set(LS.read, [...state.read].slice(-3000));
    $$(`[data-id="${CSS.escape(id)}"]`).forEach((e) => { if (e.dataset.act === undefined) e.classList.add("is-read"); });
  }

  /* ── Tải dữ liệu ── */
  async function fetchJSON(path) {
    const r = await fetch(path, { cache: "no-cache" });
    if (!r.ok) throw new Error(`${path}: ${r.status}`);
    return nfcDeep(await r.json());
  }

  function useData(d) {
    state.data = d;
    state.articles = d.articles || [];
    state.byId = new Map();
    register(state.articles);
    register(Object.values(state.saved));
    storiesFull = null;
    TTS.serverVoice = (d.tts || {}).voice || "";
    TTS.loadAudioIndex((d.tts || {}).server); // danh sách tin đã có giọng đọc sẵn
    renderHeader();
    renderSystem();
  }

  // Tin vừa lên vài phút sau mới có giọng đọc sẵn: web đang mở thì hỏi lại mỗi phút, có là dùng ngay
  const waitingVoice = (a) => !!TTS.server && TTS.natural && !TTS.audioIds.has(a.id) && Date.now() - Date.parse(a.fetched_at) < 3 * 3.6e6;
  async function refreshVoices() {
    if (document.visibilityState !== "visible" || !state.data || !state.articles.some(waitingVoice)) return;
    await TTS.loadAudioIndex(TTS.server);
  }

  // Đủ tin 3 ngày: tải ngầm sau khi trang nhất đã hiện; trang nào cần hết tin thì chờ lời hứa này
  let fullLoad = null;
  function ensureFull() {
    if (!state.data.partial) return Promise.resolve();
    return (fullLoad ||= fetchJSON("data/latest.json").then(useFull).finally(() => { fullLoad = null; }));
  }
  function useFull(d) {
    if (!state.data.partial) return;
    if (d.updated_at !== state.data.updated_at) { // vừa có lượt tin mới giữa hai lần tải
      useData(d);
      syncNav();
      if (cur.name === "home" && window.scrollY < 200) route();
      return;
    }
    state.data = d;
    state.articles = d.articles || [];
    state.articles.forEach((a) => state.byId.set(a.id, a));
    renderSystem();
  }

  async function loadLatest() {
    try {
      let d;
      try { d = await fetchJSON("data/dau.json"); } catch { d = await fetchJSON("data/latest.json"); }
      useData(d);
    } catch (e) {
      console.error(e);
      $("#updated").textContent = "chưa có dữ liệu";
      $("#view").replaceChildren(h("div.empty", null, "Chưa tải được tin. Kiểm tra kết nối mạng rồi thử lại.",
        h("br"), h("button.btn", { type: "button", onclick: () => location.reload() }, "Tải lại")));
      return;
    }
    route();
    ensureFull().catch(() => {}); // hỏng thì trang cần tới sẽ tải lại
    // ghi nhận lần truy cập sau vài giây (để các tin "chưa xem" còn hiển thị trong phiên này)
    setTimeout(() => store.set(LS.lastVisit, state.data.updated_at), 4000);
  }

  // Quay lại app sau một lúc: lấy tin mới ngầm, không cắt ngang việc đang đọc
  let lastCheck = Date.now();
  async function refresh() {
    if (!state.data || Date.now() - lastCheck < 5 * 60 * 1000) return;
    lastCheck = Date.now();
    let d;
    try { d = await fetchJSON("data/latest.json"); } catch { return; }
    if (d.updated_at === state.data.updated_at) return useFull(d);
    const apply = () => {
      $("#fresh").hidden = true;
      state.days = {};
      useData(d);
      views.clear();
      if (cur.name === "home") { route(); window.scrollTo(0, 0); } else location.hash = "#/";
    };
    if (cur.name === "home" && window.scrollY < 200) return apply();
    const b = $("#fresh");
    b.onclick = apply;
    b.hidden = false;
  }

  /* ── Đầu trang, thanh điều hướng ── */
  // Chuyên mục theo thứ tự hiển thị: mục yêu thích trước, còn lại giữ thứ tự gốc
  function catOrder() {
    const all = Object.keys(state.data.categories || {});
    const fav = state.fav.filter((k) => all.includes(k));
    return [...fav, ...all.filter((k) => !fav.includes(k))];
  }
  function toggleFav(k) {
    const on = !state.fav.includes(k);
    state.fav = on ? [...state.fav, k] : state.fav.filter((x) => x !== k);
    store.set(LS.fav, state.fav);
    renderHeader();
    syncNav();
    toast(on ? `Đã đưa ${catName(k)} lên đầu` : `Đã bỏ ${catName(k)} khỏi mục yêu thích`);
    return on;
  }
  function favBtn(k, after) {
    const on = state.fav.includes(k);
    const text = (v) => `${v ? "Bỏ yêu thích" : "Đưa lên đầu"}: ${catName(k)}`;
    return h("button.icon-btn.btn-fav", { type: "button", "aria-pressed": String(on), "aria-label": text(on), title: text(on), onclick: (e) => {
      const b = e.currentTarget, v = toggleFav(k);
      b.setAttribute("aria-pressed", String(v));
      b.setAttribute("aria-label", b.title = text(v));
      if (after) after();
    } }, icon("star"));
  }

  function sectionList() {
    const counts = {};
    state.articles.forEach((a) => { counts[a.category] = (counts[a.category] || 0) + 1; });
    const out = [{ href: "#/tat-ca", label: "Mới nhất", n: state.articles.length }];
    if (focus().name) out.push({ href: "#/xang-dau", label: focus().name, n: state.articles.filter((a) => a.focus).length });
    counts[MONEY] = state.articles.filter(moneyHit).length || 1; // luôn hiện: có bảng giá trực tiếp dù chưa có tin
    catOrder().forEach((k) => { if (counts[k]) out.push({ href: `#/muc/${k}`, label: catName(k), n: counts[k], cat: k }); });
    if ((state.data.stories || []).length) out.push({ href: "#/su-kien", label: "Dòng sự kiện", n: state.data.stories.length });
    return out;
  }

  function renderHeader() {
    const d = state.data;
    $("#today").textContent = new Date().toLocaleDateString("vi-VN", { timeZone: TZ, weekday: "long", day: "2-digit", month: "2-digit", year: "numeric" });
    $("#updated").textContent = `Cập nhật ${fmtTime(d.updated_at)}`;
    $("#sections").replaceChildren(h("a", { href: "#/" }, "Trang nhất"),
      ...sectionList().filter((s) => s.cat !== "khac").map((s) => h("a", { href: s.href }, s.label)));
    if (focus().name) $("#tab-focus").textContent = focus().name;
    $("#foot-text").textContent = `Tin được AI chọn, dịch và tóm tắt từ ${Object.keys(d.sources || {}).length} nguồn báo trong và ngoài nước. ` +
      "Bản tóm tắt có thể sai sót: với việc quan trọng, hãy mở bài gốc. Bản quyền nội dung thuộc về các báo.";
    $("#foot").hidden = false;
  }

  function syncNav() {
    const tab = { home: "home", muc: "muc", cat: "muc", all: "muc", stories: "muc", story: "muc", focus: "focus", nghe: "nghe", me: "cua-toi" }[cur.name];
    $$("#tabs a").forEach((a) => (a.dataset.tab === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    const here = cur.name === "home" ? "#/" : cur.name === "story" ? "#/su-kien" : cur.hash;
    $$("#sections a, .top-link").forEach((a) => {
      const on = a.getAttribute("href") === here || (a.matches(".top-link") && here.startsWith(a.getAttribute("href")));
      if (!on) return a.removeAttribute("aria-current");
      a.setAttribute("aria-current", "page");
      const box = $("#sections");
      if (a.parentElement === box) box.scrollLeft = a.offsetLeft - box.offsetLeft - box.clientWidth / 2 + a.offsetWidth / 2;
    });
  }

  /* ── Mảnh ghép dùng chung ── */
  const titleLink = (a) => h("a", { href: `#/tin/${encodeURIComponent(a.id)}${a.day ? `?d=${a.day}` : ""}` }, a.title_vi);
  function pressCount(a) { const n = (a.related || []).length; return n ? `${n + 1} báo đưa tin` : ""; }
  function metaLine(a, withCat) {
    const t = h("time", { datetime: a.published_at, title: fmtDateTime(a.published_at) }, timeAgo(a.published_at));
    const bits = [h("b", null, srcName(a)), t, withCat && catName(a.category), pressCount(a)].filter(Boolean);
    return h("p.meta", null, bits.flatMap((b, i) => (i ? [" · ", b] : [b])));
  }
  function kicker(a, { cat = true, link = false, hot = true } = {}) {
    const hit = watchHit(a);
    const k = h("div.kicker", null,
      hot && a.importance >= 8 && h("span.hot", null, "Tin nóng"),
      cat && (link ? h("a", { href: `#/muc/${a.category}` }, catName(a.category)) : h("span", null, catName(a.category))),
      a.focus && focus().name && cat && (link ? h("a", { href: "#/xang-dau" }, focus().name) : h("span", null, focus().name)),
      hit && h("span.watch", null, `Theo dõi: ${hit}`));
    return k.childNodes.length ? k : null;
  }
  const readCls = (a) => (state.read.has(a.id) ? ".is-read" : "");
  function actBtn(act, a, withText) {
    const saved = !!state.saved[a.id];
    const [ic, text] = { listen: ["listen", "Nghe"], save: ["mark", saved ? "Đã lưu" : "Lưu"], share: ["share", "Chia sẻ"] }[act];
    return h(withText ? "button.btn" : `button.icon-btn.btn-${act}`, {
      type: "button", "data-act": act, "data-id": a.id, title: text, "aria-label": withText ? null : `${text}: ${a.title_vi}`,
      "aria-pressed": act === "save" ? String(saved) : null,
    }, icon(ic), withText ? h("span", null, text) : null);
  }

  /* Ảnh: hiện ảnh xem trước lấy thẳng từ trang báo (có ghi tên báo). Không có ảnh, báo chặn hoặc ảnh hỏng
     → hình minh hoạ theo chủ đề. `page`: ảnh lớn trong trang đọc tin, có dòng chú thích bên dưới. */
  const badImg = new Set();
  function photoUrl(a) {
    const cfg = state.data.images || {};
    if (!a.image || !cfg.enabled || badImg.has(a.image) || (cfg.off || []).includes((a.image_by || a).source_id)) return null;
    return a.image.startsWith("https://") ? a.image : null;
  }
  function drawing(a) {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("class", "drawing");
    s.setAttribute("aria-hidden", "true");
    const u = document.createElementNS(NS, "use");
    const known = ["the-gioi", "thoi-su", "kinh-te", "tai-chinh", "tien-so", "cong-nghe", "khoa-hoc", "suc-khoe", "the-thao", "giai-tri"];
    u.setAttribute("href", `minh-hoa.svg#${a.focus ? "xang-dau" : known.includes(a.category) ? a.category : "khac"}`);
    s.append(u);
    return s;
  }
  function figure(a, { page = false, eager = false } = {}) {
    const by = a.image_by || a;   // báo có ảnh (có thể là báo khác cùng đưa tin)
    const src = srcName(by);
    const frame = page ? h("div.frame") : h("a.frame", { href: `#/tin/${encodeURIComponent(a.id)}`, tabindex: "-1", "aria-hidden": "true" });
    const cap = h("figcaption");
    const f = h(page ? "figure.pic.pic-page" : "figure.pic", null, frame, cap);
    const illustrate = () => { frame.replaceChildren(drawing(a)); f.classList.add("drawn"); cap.textContent = "Minh họa"; };
    const url = photoUrl(a);
    if (!url) { illustrate(); return f; }
    const img = h("img", { alt: page ? `Ảnh trong bài của ${src}: ${a.title_vi}` : "", loading: eager ? "eager" : "lazy", decoding: "async" });
    const fail = () => { badImg.add(url); illustrate(); };
    img.onerror = fail;
    img.onload = () => { if (img.naturalWidth < 200) fail(); else f.classList.add("ready"); };
    img.src = url;
    frame.append(img);
    cap.append("Ảnh: ", page ? h("a", ext(by.url), src) : src);
    return f;
  }

  // Ảnh nhỏ cạnh tin trong danh sách: chỉ khi báo có bản nhẹ; ảnh hỏng thì bỏ hẳn, tin trở về dạng chữ
  function thumb(a) {
    if (!a.image_small || !photoUrl(a) || badImg.has(a.image_small)) return null;
    const img = h("img", { alt: "", loading: "lazy", decoding: "async" });
    const box = h("a.thumb", { href: `#/tin/${encodeURIComponent(a.id)}`, tabindex: "-1", "aria-hidden": "true", title: `Ảnh: ${srcName(a.image_by || a)}` }, img);
    img.onerror = () => { badImg.add(a.image_small); box.parentElement?.classList.remove("has-thumb"); box.remove(); };
    img.src = a.image_small;
    return box;
  }

  // Tin gọn trên trang nhất: chỉ tiêu đề + nguồn, tin đầu khối có thêm tóm tắt
  function item(a, { sum = false, cat = false, pic = false, small = false } = {}) {
    const t = small && thumb(a);
    return h(`article.item${readCls(a)}${t ? ".has-thumb" : ""}`, { "data-id": a.id }, pic ? figure(a) : null, t, cat ? kicker(a, { hot: false }) : null, h("h3.hl", null, titleLink(a)),
      sum ? h("p.sum.clamp", null, a.summary_vi) : null, metaLine(a));
  }
  // Tin trong danh sách chuyên mục: tóm tắt 3 dòng + nút nghe, lưu. Tin đầu danh sách có ảnh lớn.
  function row(a, { cat = false, pic = false } = {}) {
    const t = !pic && thumb(a);
    return h(`article.row${readCls(a)}${t ? ".has-thumb" : ""}`, { "data-id": a.id }, pic ? figure(a) : null, t, kicker(a, { cat }), h("h3.hl", null, titleLink(a)),
      h("p.sum.clamp", null, a.summary_vi),
      h("div.row-foot", null, metaLine(a), actBtn("listen", a), actBtn("save", a)));
  }
  function bhead(title, href, more = "Xem tất cả") {
    return h("div.bhead", null, h("h2", null, href ? h("a", { href }, title) : title),
      href ? h("a.more", { href, "aria-label": `${more}: ${title}` }, more, icon("right")) : null);
  }
  function ticker(list) {
    return h("ol.ticker", null, list.map((a) => h(`li${readCls(a)}`, { "data-id": a.id },
      h("time", { datetime: a.published_at }, fmtTime(a.published_at)), titleLink(a))));
  }
  function eventLinks(list) {
    return h("div.events", null, list.map((s) => h("a", { href: `#/su-kien/${encodeURIComponent(s.id)}` },
      h("span", null, h("b", null, s.name), h("span.muted.small", null, `${s.count} tin · mới nhất ${timeAgo(s.last)}`)), icon("right"))));
  }
  function latestRail(skipId, n = 8) {
    return h("section", { "aria-label": "Mới cập nhật" }, bhead("Mới cập nhật", "#/tat-ca"), ticker(sortNew(state.articles).filter((a) => a.id !== skipId).slice(0, n)));
  }
  function eventsRail(n = 5) {
    const s = (state.data.stories || []).slice(0, n);
    return s.length ? h("section", { "aria-label": "Dòng sự kiện" }, bhead("Dòng sự kiện", "#/su-kien"), eventLinks(s)) : null;
  }

  /* ── Trang nhất ── */
  // Chọn tin cho một khu vực: không lặp tin đã dùng, mỗi dòng sự kiện tối đa `perStory` tin để trang không bị một chủ đề lấn át
  function pick(list, n, used, perStory) {
    const out = [], count = {};
    for (const a of list) {
      if (out.length >= n) break;
      if (used.has(a.id)) continue;
      const k = storyKey(a.story);
      if (k && (count[k] || 0) >= perStory) continue;
      if (k) count[k] = (count[k] || 0) + 1;
      used.add(a.id);
      out.push(a);
    }
    return out;
  }

  function priceStrip() {
    const m = state.data.market || {};
    const cells = [];
    const cell = (label, value, change, dec, href = "#/xang-dau") => cells.push(h("a.strip-cell", { href }, h("span", null, label),
      h("b.num", null, value), change === null ? null : h(`small.num.${trendCls(change)}`, null, signed(change, dec))));
    const live = (label, q, href, alt) => cells.push(h("a.strip-cell", { href }, h("span", null, label), liveNum(q, alt), livePct(q)));
    ((m.retail || {}).items || []).slice(0, 3).forEach((it) => cell(it.name.replace(/^Xăng |\s*0[,.]05S|-III/g, ""), fmtNum(it.price), it.change, 0));
    live("Dầu Brent", "BZ", "#/xang-dau", crudeAlt("brent"));
    live("Dầu WTI", "CL", "#/xang-dau", crudeAlt("wti"));
    const bar = sjcBar();
    if (bar) cell("Vàng SJC (triệu)", fmtNum(bar.sell / 1e6, 1), sjcChange(bar), 1, `#/muc/${MONEY}`);
    live("Bitcoin (USD)", "BTC", `#/muc/${MONEY}`);
    if (m.fx) cell("USD Vietcombank", fmtNum(m.fx.sell), null);
    return cells.length ? h("div.strip", { role: "group", "aria-label": "Giá xăng dầu, vàng, Bitcoin và tỷ giá" }, cells) : null;
  }

  function podBox() {
    const g = (state.data.digests || []).find((x) => x.kind !== "weekly");
    if (!g) return null;
    return h("section.podbox", { "aria-label": "Bản tin để nghe" },
      h("div.podbox-top", null,
        h("button.round", { type: "button", "data-pod": g.id, "aria-label": `Nghe ${g.title}`, onclick: () => toggleDigest(g) }, icon("play")),
        h("div", null, h("h2", null, h("a", { href: "#/nghe" }, g.title)), h("p.muted.small", null, digestMeta(g)))),
      h("ol.toc", null, g.items.slice(0, 4).map((it) => tocButton(g, it))),
      h("a.link", { href: "#/nghe" }, `Xem cả ${g.items.length + (g.focus_items || []).length} tin trong bản tin`));
  }

  function viewHome() {
    const f = document.createDocumentFragment();
    const used = new Set(), seq = [];
    const take = (list, n, per) => { const p = pick(list, n, used, per); seq.push(...p); return p; };
    const hot = sortHot(state.articles);
    // tin chính: nếu tin đứng đầu không có ảnh thật thì nhường cho tin ngang tầm (kém không quá 1 điểm) có ảnh
    const top = hot.slice(0, 6).findIndex((a) => photoUrl(a) && hotScore(a) >= hotScore(hot[0]) - 1);
    if (top > 0) hot.unshift(...hot.splice(top, 1));
    const [lead, ...second] = take(hot, 7, 1);
    const extra = take(hot, 4, 1);
    if (!lead) return h("div.empty", null, "Chưa có tin nào trong 3 ngày gần nhất.");

    f.append(...[priceStrip()].filter(Boolean));
    const d = state.data, hours = (Date.now() - new Date(d.updated_at).getTime()) / 3.6e6;
    if (hours > 6) f.append(h("p.notice", null, `Đã ${Math.floor(hours)} giờ chưa có lần cập nhật mới. Hệ thống có thể đang gặp lỗi (xem Cài đặt, mục Tình trạng nguồn tin).`));
    const n = d.partial ? d.fetched.reduce((s, [t, c]) => s + (isNew({ fetched_at: t }) ? c : 0), 0) : state.articles.filter(isNew).length;
    if (n) f.append(h("a.since", { href: "#/chua-xem" }, `${n} tin mới từ lần bạn ghé trước`, icon("right")));

    const front = h("div.front", null,
      h(`article.lead${readCls(lead)}`, { "data-id": lead.id }, figure(lead, { eager: true }), kicker(lead), h("h2.hl", null, titleLink(lead)), h("p.sum", null, lead.summary_vi), metaLine(lead),
        h("div.lead-acts", null, h("button.btn.btn-primary", { type: "button", onclick: () => playFrom(0) }, icon("listen"), "Nghe tin chính"), actBtn("save", lead, true))),
      h("div.second", null, second.map((a) => item(a, { cat: true, small: true }))),
      h("aside.rail", null, podBox(), latestRail(lead.id, 8)),
      h("div.extra", null, extra.map((a) => item(a, { cat: true, small: true }))));
    f.append(front);

    if (focus().name) {
      const list = take(hot.filter((a) => a.focus), 6, 3);
      if (list.length) f.append(h("section.fuel-band", { "aria-label": focus().name }, bhead(focus().name, "#/xang-dau", "Bảng giá và tin"), h("div.fuel-items", null, list.map((a) => item(a, { small: true })))));
    }
    const blocks = h("div.blocks");
    for (const k of catOrder()) {
      const label = catName(k);
      if (k === "khac") continue;
      const list = take(hot.filter((a) => a.category === k), 4, 2);
      if (list.length < 3) { list.forEach((a) => { used.delete(a.id); seq.splice(seq.indexOf(a), 1); }); continue; }
      // tin đầu khối có ảnh thật nếu trong khối có tin nào có ảnh
      const p = list.findIndex(photoUrl);
      if (p > 0) { list.unshift(...list.splice(p, 1)); seq.splice(-list.length, list.length, ...list); }
      blocks.append(h("section.block", { "aria-label": label }, bhead(label, `#/muc/${k}`), list.map((a, i) => item(a, { sum: !i, pic: !i }))));
    }
    const ev = eventsRail(5);
    if (ev) { ev.className = "block"; blocks.append(ev); }
    f.append(blocks);
    state.visible = seq;
    cur.after = () => {
      const shown = new Set([lead, ...second, ...extra].map((a) => storyKey(a.story)).filter(Boolean));
      const newest = sortNew(state.articles).filter((a) => a.id !== lead.id).slice(0, 14); // cột "Mới cập nhật" đứng cạnh: không lặp tin
      const spare = pick(hot.filter((a) => !shown.has(storyKey(a.story))), 12, new Set([...used, ...newest.map((a) => a.id)]), 1);
      fillFront(front, spare, newest.slice(8), seq);
    };
    return f;
  }

  // Từ máy tính bảng trở lên: các cột đầu trang dài ngắn khác nhau → thêm tin vào cột ngắn cho tới khi vừa kín
  function fillFront(front, spare, latest, seq) {
    if (!matchMedia("(min-width: 640px)").matches) return;
    const wide = matchMedia("(min-width: 1080px)").matches; // hẹp hơn thì cột "Mới cập nhật" nằm bên dưới, không tính
    const cols = [$(".second", front), $(".extra", front), wide && $(".rail", front)].filter((c) => c && c.lastElementChild);
    // slack: được nới khối đầu trang thêm chừng này px nếu nhờ vậy mà đủ chỗ cho một hàng tin
    const fill = (box, make, list, step = 1, slack = 0) => {
      const bottom = Math.max(...cols.map((c) => c.lastElementChild.getBoundingClientRect().bottom)) + slack;
      while (box && list.length >= step) {
        const add = list.slice(0, step).map(make);
        box.append(...add);
        if (Math.max(...add.map((e) => e.getBoundingClientRect().bottom)) > bottom) { add.forEach((e) => e.remove()); break; }
        const taken = list.splice(0, step);
        if (box.matches(".second, .extra")) // giữ đúng thứ tự khi nghe liên tục
          seq.splice(seq.findIndex((x) => x.id === add[0].previousElementSibling.dataset.id) + 1, 0, ...taken);
      }
    };
    const small = (a) => item(a, { cat: true, small: true });
    const extra = $(".extra", front);
    fill(extra, small, spare, getComputedStyle(extra).gridTemplateColumns.split(" ").length > 1 ? 2 : 1, 60);
    fill($(".second", front), small, spare);
    if (wide) fill($(".rail .ticker", front), (a) => $("li", ticker([a])), latest);
    front.classList.add("filled"); // phần hở còn lại (chưa đủ một tin) chia đều cho các tin
  }

  /* ── Trang danh sách: chuyên mục, mới nhất, đã lưu… ── */
  // o: { title, sub, filter, sort: "hot"|"new"|null, cat (hiện tên chuyên mục), days (cho chọn ngày), top (phần tử chèn trên), empty, rail }
  function listPage(o) {
    const vs = cur.vs;
    if (vs.sort === undefined) Object.assign(vs, { sort: o.sort, day: "", shown: PAGE });
    const f = document.createDocumentFragment();
    const box = h("div", { id: "list" });
    const count = h("span", null);
    const more = h("button.btn.more-btn", { type: "button", hidden: true, onclick: () => { vs.shown += PAGE; draw(); } });
    const playAll = h("button.btn", { type: "button", onclick: () => playFrom(0) }, icon("listen"), "Nghe");
    const segBtn = (key, label) => h("button", { type: "button", "aria-pressed": String(vs.sort === key), onclick: (e) => {
      vs.sort = key; vs.shown = PAGE;
      $$("button", e.currentTarget.parentElement).forEach((b) => b.setAttribute("aria-pressed", String(b === e.currentTarget)));
      draw();
    } }, label);
    const daySel = o.days && h("select.field", { "aria-label": "Chọn ngày", onchange: async (e) => {
      vs.day = e.target.value; vs.shown = PAGE;
      await loadDay(vs.day);
      draw();
    } }, h("option", { value: "" }, "3 ngày gần nhất"), (state.data.days || []).map((d) => h("option", { value: d, selected: d === vs.day }, fmtDay(d))));

    function draw() {
      const base = o.items ? o.items() : vs.day ? state.days[vs.day] || [] : state.articles;
      let list = o.filter ? base.filter(o.filter) : base;
      if (vs.sort) list = vs.sort === "hot" ? sortHot(list) : sortNew(list);
      state.visible = list;
      count.textContent = `${list.length} tin${o.sub ? ` · ${o.sub}` : ""}`;
      playAll.hidden = !list.length;
      box.replaceChildren(...(list.length ? list.slice(0, vs.shown).map((a, i) => row(a, { cat: o.cat, pic: !i && !!o.lead }))
        : [h("div.empty", null, vs.day ? "Ngày này không có tin trong mục." : o.empty || "Chưa có tin trong 3 ngày gần nhất.")]));
      more.hidden = list.length <= vs.shown;
      more.textContent = `Xem thêm ${Math.min(PAGE, list.length - vs.shown)} tin (còn ${list.length - vs.shown})`;
      highlightReading();
    }
    f.append(h("div.page-head.with-btn", null, h("div", null, h("h1", null, o.title), h("p", null, count)), h("div.head-acts", null, o.fav ? favBtn(o.fav) : null, playAll)), ...(o.top ? [o.top].flat() : []),
      h("div.cols", null, h("div", null,
        vs.sort || daySel ? h("div.tools", null, vs.sort && h("div.seg", { role: "group", "aria-label": "Sắp xếp" }, segBtn("hot", "Nổi bật"), segBtn("new", "Mới nhất")), daySel) : null,
        box, more),
        h("aside.rail", null, o.rail || latestRail(), eventsRail(5))));
    draw();
    cur.redraw = draw;
    return f;
  }

  async function loadDay(day) {
    if (!day || state.days[day]) return;
    try { state.days[day] = register(await fetchJSON(`data/articles/${day}.json`)); } catch { toast(`Không tải được tin ngày ${fmtDM(day)}`); }
  }

  const viewAll = () => listPage({ title: "Mới nhất", sort: "new", cat: true, days: true, rail: podBox() });
  const viewMoney = () => listPage({ title: catName(MONEY), fav: MONEY, sort: "new", cat: true, days: true, filter: moneyHit, top: moneyBoard() });
  const viewCat = (k) => (k === MONEY ? viewMoney() : (state.data.categories || {})[k] ? listPage({ title: catName(k), fav: k === "khac" ? null : k, lead: true, sort: "hot", days: true, filter: (a) => a.category === k }) : viewLost());
  const viewNew = () => listPage({ title: "Tin bạn chưa xem", sub: "từ lần ghé trước", sort: "new", cat: true, filter: isNew, empty: "Bạn đã xem hết tin mới." });
  const viewFocus = () => listPage({ title: focus().name || "Theo dõi riêng", sort: "new", cat: true, days: true, filter: (a) => a.focus, top: marketBoard() });
  function viewLost() { return h("div.empty", null, "Không tìm thấy trang này.", h("br"), h("a.btn", { href: "#/" }, "Về trang nhất")); }

  function viewMenu() {
    state.visible = [];
    const nav = h("nav.menu", { "aria-label": "Tất cả chuyên mục" });
    const draw = (focusCat) => {
      nav.replaceChildren(...sectionList().map((s) => h("div.menu-row", { "data-cat": s.cat }, h("a", { href: s.href }, s.label, h("span", null, `${s.n}`)),
        s.cat && s.cat !== "khac" ? favBtn(s.cat, () => draw(s.cat)) : null)));
      if (focusCat) $(`[data-cat="${CSS.escape(focusCat)}"] .btn-fav`, nav)?.focus({ preventScroll: true });
    };
    draw();
    return [h("div.page-head", null, h("h1", null, "Chuyên mục"), h("p", null, "Bấm ngôi sao để đưa mục bạn hay đọc lên đầu, cả ở trang nhất.")), nav];
  }

  /* ── Của tôi: đã lưu, từ khoá theo dõi ── */
  function viewMe(tab) {
    const seg = h("div.tools", null, h("div.seg", null,
      h("a", { href: "#/cua-toi", "aria-current": tab ? null : "page" }, "Đã lưu"),
      h("a", { href: "#/cua-toi/theo-doi", "aria-current": tab ? "page" : null }, "Theo dõi từ khoá")),
      h("button.btn", { type: "button", onclick: openSettings }, icon("gear"), "Cài đặt"));
    if (!tab) return listPage({ title: "Của tôi", top: seg, items: () => Object.values(state.saved).reverse(), cat: true, sort: null, sub: "đã lưu trên máy này", empty: "Chưa lưu tin nào. Bấm nút dấu trang ở mỗi tin để lưu lại đọc sau." });

    const kws = h("div.tags");
    const inp = h("input.field", { type: "text", placeholder: "Ví dụ: giá vàng, Fed, AI", "aria-label": "Từ khoá muốn theo dõi", autocomplete: "off", enterkeyhint: "done" });
    const save = () => { store.set(LS.watch, state.watch); drawKw(); cur.redraw(); };
    const drawKw = () => kws.replaceChildren(...state.watch.map((k) => h("button.tag", { type: "button", "aria-label": `Bỏ theo dõi ${k}`, onclick: () => { state.watch = state.watch.filter((x) => x !== k); save(); } }, k, icon("close"))));
    const form = h("form.tools", { onsubmit: (e) => {
      e.preventDefault();
      inp.value.split(",").map((s) => s.trim()).filter(Boolean).forEach((v) => { if (!state.watch.some((x) => norm(x) === norm(v))) state.watch.push(v); });
      inp.value = "";
      save();
    } }, inp, h("button.btn.btn-primary", { type: "submit" }, "Thêm"));
    drawKw();
    return listPage({ title: "Của tôi", top: [seg, h("div", { style: "margin-top:12px" }, form), kws], filter: watchHit, sort: "new", cat: true, sub: "khớp từ khoá", empty: state.watch.length ? "Chưa có tin nào khớp từ khoá." : "Thêm từ khoá, tin có từ khoá đó sẽ hiện ở đây." });
  }

  /* ── Tìm kiếm ── */
  // khớp cả cụm trước, không có thì khớp đủ từng chữ
  function searchIn(list, q) {
    const hit = list.filter((a) => haystack(a).includes(q));
    if (hit.length) return sortNew(hit);
    const ws = q.split(/\s+/);
    return sortNew(list.filter((a) => ws.every((w) => haystack(a).includes(w))));
  }
  // Các tuần có tin (thứ Hai đầu tuần), mới trước
  function weeksOf(days) {
    return [...new Set(days.map((d) => { const t = new Date(`${d}T00:00:00Z`); t.setUTCDate(t.getUTCDate() - (t.getUTCDay() + 6) % 7); return t.toISOString().slice(0, 10); }))].sort().reverse();
  }
  async function loadOldWeek() {
    const week = weeksOf(state.data.days || [])[state.oldWeeks];
    if (!week) return false;
    const days = await fetchJSON(`data/tim/${week}.json`);
    const recent = new Set(state.articles.map((a) => a.id));
    for (const [day, rows] of Object.entries(days)) for (const [id, title_vi, source_id, publisher, published_at, category, kw, names] of rows) {
      if (!recent.has(id)) state.old.push({ id, title_vi, source_id, publisher, published_at, category, keywords: [kw], names, day });
    }
    state.oldWeeks++;
    return true;
  }
  function viewSearch(_, params) {
    const vs = cur.vs;
    if (vs.q === undefined) vs.q = params.get("q") || "";
    const box = h("div");
    const inp = h("input.field", { type: "search", id: "search", placeholder: "Tìm tin, không cần gõ dấu", "aria-label": "Tìm kiếm", autocomplete: "off", enterkeyhint: "search" });
    inp.value = vs.q;
    const draw = () => {
      const q = norm(vs.q.trim());
      if (!q) {
        state.visible = [];
        const count = {};
        state.articles.forEach((a) => (a.keywords || []).forEach((k) => { count[k] = (count[k] || 0) + 1; }));
        const top = Object.entries(count).filter(([, n]) => n > 2).sort((a, b) => b[1] - a[1]).slice(0, 18);
        box.replaceChildren(h("section.sub", null, h("h2", null, "Được nhắc nhiều"), h("div.tags", null, top.map(([k]) => h("a.tag", { href: searchHref(k) }, k)))));
        return;
      }
      const list = searchIn(state.articles, q);
      state.visible = list;
      box.replaceChildren(h("div.tools", { style: "padding-top:12px" }, h("span.muted", { role: "status", style: "margin-right:auto" }, `${list.length} tin trong 3 ngày gần nhất`),
        list.length ? h("button.btn", { type: "button", onclick: () => playFrom(0) }, icon("listen"), "Nghe") : null),
        ...(list.length ? list.slice(0, 60).map((a) => row(a, { cat: true })) : [h("div.empty", null, "3 ngày gần nhất không có tin phù hợp.")]), oldBox(q));
      highlightReading();
    };
    // Tin cũ hơn 3 ngày: chỉ tải khi bấm, mỗi lần tìm lùi dần từng tuần tới khi có thêm kết quả
    function oldBox(q) {
      const weeks = weeksOf(state.data.days || []), days = state.data.days || [];
      const hits = state.oldWeeks ? searchIn(state.old, q) : [];
      const done = state.oldWeeks >= weeks.length;
      const to = days.length ? fmtDM(days[days.length - 1]) : "";
      const btn = done ? null : h("button.btn.more-btn", { type: "button", onclick: async (e) => {
        const b = e.currentTarget;
        b.disabled = true;
        b.textContent = "Đang tìm…";
        try {
          for (let i = 0; i < 3 && await loadOldWeek(); i++) if (searchIn(state.old, q).length >= hits.length + 10) break;
        } catch { toast("Không tải được tin cũ, kiểm tra kết nối mạng"); }
        if (cur.name !== "search") return;
        const y = window.scrollY;
        draw();
        window.scrollTo(0, y);
      } }, state.oldWeeks ? `Tìm tiếp tin trước ngày ${fmtDM(weeks[state.oldWeeks - 1])}` : `Tìm cả trong tin cũ (từ ${to})`);
      return h("section.old-hits", { "aria-label": "Tin cũ hơn" },
        state.oldWeeks ? h("h2", null, "Tin cũ hơn") : null,
        state.oldWeeks ? h("p.muted.small", { role: "status" }, `${hits.length} tin từ ${done ? to : fmtDM(weeks[state.oldWeeks - 1])}${hits.length > 100 ? ", hiện 100 tin mới nhất" : ""}`) : null,
        hits.slice(0, 100).map((a) => item(a, { cat: true })), btn);
    }
    let timer;
    inp.oninput = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (cur.name !== "search") return;
        vs.q = inp.value;
        cur.hash = searchHref(vs.q);
        history.replaceState(null, "", cur.hash);
        draw();
      }, 200);
    };
    inp.onkeydown = (e) => { if (e.key === "Enter") inp.blur(); };
    draw();
    cur.redraw = draw;
    cur.after = () => { if (!vs.q) inp.focus({ preventScroll: true }); };
    return [h("div.page-head", null, h("h1", null, "Tìm kiếm")), h("div.searchbar", null, icon("search"), inp), h("div.cols", null, box, h("aside.rail", null, eventsRail(5)))];
  }
  const searchHref = (q) => `#/tim${q ? `?q=${encodeURIComponent(q)}` : ""}`;

  /* ── Trang đọc tin ── */
  function viewArticle(id, params) {
    const a = state.byId.get(id) || state.saved[id];
    const day = params && params.get("d");
    if (!a && /^\d{4}-\d{2}-\d{2}$/.test(day || "") && !state.days[day]) return loadDay(day).then(() => viewArticle(id)); // tin cũ mở từ link chia sẻ
    if (!a) return h("div.empty", null, "Tin này không còn trên trang (web giữ tin 90 ngày).", h("br"), h("a.btn", { href: "#/" }, "Về trang nhất"));
    markRead(id);
    const src = srcOf(a.source_id), story = storyOf(a);
    const place = [src.label, countryName(src.country)].filter(Boolean).join(", ");
    const near = sortHot(state.articles.filter((x) => x.id !== a.id && (a.story ? x.story === a.story : x.category === a.category))).slice(0, 5);
    // danh sách để sang tin trước/sau: trang vừa rời đi, hoặc danh sách đang đọc dở, hoặc các tin gần chủ đề
    if (prev.name !== "article" && state.visible.some((x) => x.id === id)) state.flow = state.visible.map((x) => x.id);
    else if (!state.flow.includes(id)) state.flow = [id, ...near.map((x) => x.id)];
    state.flow = state.flow.filter((x) => state.byId.has(x) || state.saved[x]);
    const at = state.flow.indexOf(id), total = state.flow.length;
    const nextA = state.byId.get(state.flow[at + 1]) || state.saved[state.flow[at + 1]];
    const stepBtn = (dir, ic, label) => h("button.icon-btn", { type: "button", "aria-label": label, title: label, disabled: !state.flow[at + dir], onclick: () => stepArticle(dir) }, icon(ic));
    state.visible = [a, ...near];
    cur.title = a.title_vi;
    const page = h("article.story-page", { "data-id": a.id },
      kicker(a, { link: true }), h("h1", null, a.title_vi),
      h("p.meta", null, h("b", null, srcName(a)), place ? ` (${place})` : "", " · ", h("time", { datetime: a.published_at }, [...new Set([fmtDateTime(a.published_at), timeAgo(a.published_at)])].join(", "))),
      h("div.acts", null, actBtn("listen", a, true), actBtn("save", a, true), actBtn("share", a, true)),
      figure(a, { page: true, eager: true }),
      a.summary_vi.split(/\n+/).filter(Boolean).map((t) => h("p.body", null, t)),
      a.brief ? h("p.notice", null, "Tin nhanh: web mới lấy được tiêu đề. Bài đầy đủ sẽ có khi có báo cho đọc nội dung.") : null,
      src.lang && src.lang !== "vi" && a.title_orig ? h("p.orig", null, "Tiêu đề gốc", h("i", { lang: src.lang }, a.title_orig)) : null,
      h("a.btn.btn-primary.read-orig", { ...ext(a.url) }, `Đọc bài gốc trên ${srcName(a)}`, icon("out")));
    if (a.perspectives) page.append(h("section.sub", null, h("h2", null, "Góc nhìn các bên"), h("p", null, a.perspectives)));
    if ((a.related || []).length) page.append(h("section.sub", null, h("h2", null, `${a.related.length} báo khác cùng đưa tin`),
      h("ul", null, a.related.map((r) => h("li", null, h("a", ext(r.url), h("b", null, srcName(r)), h("span", null, r.title_orig || "Mở bài")))))));
    if (story) page.append(h("section.sub", null, h("h2", null, "Diễn biến sự kiện"), eventLinks([story])));
    if ((a.keywords || []).length) page.append(h("section.sub", null, h("h2", null, "Từ khoá"), h("div.tags", null, a.keywords.map((k) => h("a.tag", { href: searchHref(k) }, k)))));
    page.append(nextA ? h("button.next-card", { type: "button", onclick: () => stepArticle(1) },
      h("span", null, h("small", null, "Tin tiếp theo"), h("b", null, nextA.title_vi), h("small.swipe-hint", null, "Hoặc vuốt sang trái")), icon("right"))
      : total > 1 ? h("p.muted.small.flow-end", null, "Bạn đã tới tin cuối của danh sách này.") : null);
    if (stepDir) page.classList.add(stepDir > 0 ? "from-right" : "from-left");
    return [h("div.crumb", null, h("button", { type: "button", onclick: goBack }, icon("back"), "Quay lại"),
      total > 1 ? h("div.steps", { role: "group", "aria-label": "Chuyển tin" }, stepBtn(-1, "left", "Tin trước"), h("span.num", null, `${at + 1}/${total}`), stepBtn(1, "right", "Tin tiếp theo")) : null),
      h("div.cols", null, page, h("aside.rail", null,
        near.length ? h("section", null, bhead(a.story ? "Tin cùng sự kiện" : `Tin khác về ${catName(a.category).toLowerCase()}`, story ? `#/su-kien/${encodeURIComponent(story.id)}` : `#/muc/${a.category}`), near.map((x) => item(x))) : null,
        latestRail(a.id)))];
  }

  // Sang tin trước/sau. Thay địa chỉ hiện tại (không thêm vào lịch sử) để Quay lại về thẳng danh sách.
  let stepDir = 0;
  function stepArticle(dir) {
    const id = state.flow[state.flow.indexOf(cur.arg) + dir];
    if (cur.name !== "article" || !id) return;
    stepDir = dir;
    byLink = true;
    location.replace(`#/tin/${encodeURIComponent(id)}`);
  }
  // Vuốt ngang trong trang đọc tin. Bỏ qua: vuốt từ mép (cử chỉ Quay lại của máy), nhiều ngón, đang bôi đen chữ, vuốt chéo.
  function initSwipe() {
    let t0 = null;
    const view = $("#view");
    view.addEventListener("touchstart", (e) => {
      const t = e.touches[0];
      t0 = cur.name === "article" && e.touches.length === 1 && t.clientX > 28 && t.clientX < innerWidth - 28 ? { x: t.clientX, y: t.clientY, at: Date.now() } : null;
    }, { passive: true });
    view.addEventListener("touchmove", (e) => { if (e.touches.length > 1) t0 = null; }, { passive: true });
    view.addEventListener("touchcancel", () => { t0 = null; }, { passive: true });
    view.addEventListener("touchend", (e) => {
      if (!t0) return;
      const t = e.changedTouches[0], dx = t.clientX - t0.x, dy = t.clientY - t0.y, quick = Date.now() - t0.at < 700;
      t0 = null;
      if (quick && Math.abs(dx) > 60 && Math.abs(dx) > 2.2 * Math.abs(dy) && getSelection().isCollapsed) stepArticle(dx < 0 ? 1 : -1);
    }, { passive: true });
  }

  /* ── Dòng sự kiện ── */
  let storiesFull = null;
  async function viewStory(id) {
    if (!storiesFull) { try { storiesFull = await fetchJSON("data/stories.json"); } catch { return h("div.empty", null, "Không tải được dòng sự kiện. Kiểm tra kết nối mạng rồi mở lại."); } }
    const s = storiesFull.find((x) => x.id === id);
    if (!s) return viewLost();
    cur.title = s.name;
    const items = register([...s.items].reverse());
    const vs = cur.vs;
    vs.shown ||= PAGE;
    const ol = h("div.tl");
    const more = h("button.btn.more-btn", { type: "button", onclick: () => { vs.shown += PAGE; draw(); } });
    const draw = () => {
      let last = "";
      ol.replaceChildren(...items.slice(0, vs.shown).flatMap((a) => {
        const day = new Date(a.published_at).toLocaleDateString("vi-VN", { timeZone: TZ, weekday: "long", day: "2-digit", month: "2-digit" });
        const head = day !== last ? [h("h2.tl-day", null, day)] : [];
        last = day;
        return [...head, row(state.byId.get(a.id) || a)];
      }));
      more.hidden = items.length <= vs.shown;
      more.textContent = `Xem tin cũ hơn (còn ${items.length - vs.shown})`;
      highlightReading();
    };
    state.visible = items;
    draw();
    return [h("div.crumb", null, h("button", { type: "button", onclick: goBack }, icon("back"), "Quay lại")),
      h("div.page-head", { style: "padding-top:0" }, h("h1", null, s.name), h("p", null, `${s.count} tin trong ${s.days} ngày, từ ${fmtDM(s.first)} đến ${fmtDateTime(s.last)}. Mới nhất ở trên.`)),
      h("div.cols", null, h("div", null, h("div.tools", null, h("button.btn", { type: "button", onclick: () => playFrom(0) }, icon("listen"), "Nghe cả sự kiện")), ol, more), h("aside.rail", null, eventsRail(8)))];
  }
  function viewStories() {
    const list = state.data.stories || [];
    state.visible = [];
    return [h("div.page-head", null, h("h1", null, "Dòng sự kiện"), h("p", null, "Các sự kiện kéo dài nhiều ngày, xếp theo thời gian để theo dõi từ đầu đến nay.")),
      h("div.cols", null, list.length ? eventLinks(list) : h("div.empty", null, "Chưa có sự kiện kéo dài nào."), h("aside.rail", null, latestRail()))];
  }

  /* ── Bảng giá xăng dầu ── */
  const WEEKDAY = ["Chủ nhật", "thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy"];
  function signed(n, d = 0) { return `${n > 0 ? "▲ +" : n < 0 ? "▼ −" : "■ "}${fmtNum(Math.abs(n), d)}`; }
  function trendCls(n) { return n > 0 ? "up" : n < 0 ? "down" : "flat"; }

  // Đường giá 30 ngày (một chuỗi, một trục), rê chuột/chạm để xem giá từng ngày
  // o: when (cách ghi thời điểm), span (độ dài), dec (số lẻ), unit
  function sparkline(c, { when = fmtDM, span = `${(c.series || []).length} phiên`, dec = 2, unit = "USD/thùng" } = {}) {
    const pts = c.series || [];
    const box = h("div.spark");
    if (pts.length < 2) return box;
    const W = 220, H = 52, P = 5;
    const vals = pts.map((p) => p[1]);
    const lo = Math.min(...vals), hi = Math.max(...vals), range = hi - lo || 1;
    const x = (i) => P + (i * (W - 2 * P)) / (pts.length - 1);
    const y = (v) => H - P - ((v - lo) * (H - 2 * P)) / range;
    const mk = (tag, attrs) => { const e = document.createElementNS(NS, tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); return e; };
    const svg = mk("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Giá ${c.name} ${span} gần nhất: thấp nhất ${fmtNum(lo, dec)}, cao nhất ${fmtNum(hi, dec)} ${unit}` });
    const line = mk("polyline", { class: "spark-line", points: pts.map((p, i) => `${x(i).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ") });
    const guide = mk("line", { class: "spark-guide", y1: 0, y2: H });
    const dot = mk("circle", { class: "spark-dot", r: 4 });
    svg.append(guide, line, dot);
    const tip = h("div.spark-tip.muted.small");
    const show = (i) => {
      const [d, v] = pts[i];
      dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(v));
      guide.setAttribute("x1", x(i)); guide.setAttribute("x2", x(i));
      guide.style.opacity = i === pts.length - 1 ? 0 : 1;
      tip.textContent = `${when(d)}: ${fmtNum(v, dec)} USD`;
    };
    const reset = () => { show(pts.length - 1); tip.textContent = `${span} · thấp ${fmtNum(lo, dec)} · cao ${fmtNum(hi, dec)}`; };
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect();
      const i = Math.round(((e.clientX - r.left) / r.width * W - P) / ((W - 2 * P) / (pts.length - 1)));
      show(Math.max(0, Math.min(pts.length - 1, i)));
    });
    svg.addEventListener("pointerleave", reset);
    reset();
    box.append(svg, tip);
    return box;
  }

  /* ── Giá trực tiếp từ các sàn (gia.js) ── */
  const decOf = (v) => (v >= 1000 ? 0 : v >= 1 ? 2 : 4);
  // `alt`: số dự phòng khi mọi sàn đều không trả lời
  const liveNum = (q, alt) => h("b.num", { "data-q": q, "data-alt": alt }, "…");
  const livePct = (q) => h("small.num", { "data-q": q, "data-f": "pct" });
  const liveStatus = (q) => h("p.live-status", { "data-live": q }, "Đang nối tới sàn…");
  const crudeAlt = (k) => { const c = ((state.data.market || {}).crude || {})[k]; return c ? `${fmtNum(c.value, 2)} (${fmtDM(c.date)})` : null; };
  const liveTile = (label, q, alt) => h("div.tile", null, h("span", null, label), liveNum(q, alt), livePct(q));
  // Cùng một mã trên nhiều sàn
  const compareTable = (rows, exs) => h("table.retail-table.cmp-table", null,
    h("thead", null, h("tr", null, h("th", { scope: "col" }, "USD"), exs.map((e) => h("th", { scope: "col" }, GIA.EX[e].name)))),
    h("tbody", null, rows.map(([k, name]) => h("tr", null, h("td", null, name), exs.map((e) => h("td.num", { "data-q": `${k}@${e}`, "data-alt": "–" }, "…"))))));
  function liveChart(k, name, dec) {
    const box = h("div.crude", null, h("div.crude-top", null, h("span.crude-name", null, name), h("span.muted.small", null, "7 ngày qua")));
    const slot = h("div.spark-wait", null, "Đang tải biểu đồ…");
    box.append(slot);
    GIA.candles(k).then((pts) => slot.replaceWith(sparkline({ name, series: pts }, { when: (t) => fmtDateTime(new Date(t).toISOString()), span: "7 ngày", dec, unit: "USD" })))
      .catch(() => { slot.textContent = "Chưa tải được biểu đồ."; });
    return box;
  }

  function paintLive() {
    $$("[data-q]").forEach((e) => {
      const x = GIA.find(e.dataset.q), pct = e.dataset.f === "pct";
      if (!x) { if (GIA.asked.has(e.dataset.q)) e.textContent = pct ? "" : e.dataset.alt || "–"; return; }
      if (pct) {
        e.className = `num ${x.pct === null ? "" : trendCls(+x.pct.toFixed(1))}`;
        e.textContent = x.pct === null ? "" : `${signed(+x.pct.toFixed(1), 1)}%`;
        return;
      }
      const was = +e.dataset.v || 0;
      e.dataset.v = x.last;
      e.textContent = fmtNum(x.last, decOf(x.last));
      if (was && was !== x.last) { e.classList.remove("tick"); void e.offsetWidth; e.classList.add("tick"); } // nháy nhẹ khi giá đổi
    });
    $$("[data-live]").forEach((e) => {
      const x = GIA.find(e.dataset.live), on = GIA.fresh(e.dataset.live);
      if (!x && !GIA.asked.has(e.dataset.live)) return;
      const at = x && new Date(x.at).toLocaleTimeString("vi-VN", { timeZone: TZ });
      e.classList.toggle("on", on);
      e.textContent = on ? `Trực tiếp từ sàn ${GIA.EX[x.ex].name}, lúc ${at}` : x ? `Mất kết nối với sàn, giá lúc ${at}` : "Chưa nối được tới sàn. Web tự thử lại.";
    });
    paintGold();
  }

  /* ── Vàng ── */
  const OZ_PER_LUONG = 37.5 / 31.1034768; // 1 lượng = 37,5 g; 1 ounce = 31,1035 g
  const goldNow = () => state.gold || (state.data.market || {}).gold || {};
  // Giá của chính SJC; chưa hỏi được SJC thì dùng giá vàng miếng SJC mà PNJ niêm yết
  const sjcBar = () => ["sjc", "pnj"].flatMap((k) => (goldNow()[k] || {}).items || []).find((x) => x.name.startsWith("Vàng miếng SJC"));
  // tăng giảm giá bán ra so với hôm trước (triệu đồng/lượng)
  function sjcChange(bar) {
    const today = new Date().toLocaleDateString("en-CA", { timeZone: TZ });
    const old = ((state.data.market || {}).gold_history || []).filter((d) => d[0] < today).pop();
    return old ? +((bar.sell - old[2]) / 1e6).toFixed(1) : null;
  }
  function paintGold() {
    const e = $("[data-gold-world]"), x = GIA.find("XAU"), fx = ((state.data.market || {}).fx || {}).sell, bar = sjcBar();
    if (!e || !x || !fx) return;
    const world = x.last * OZ_PER_LUONG * fx;
    const gap = bar && (bar.sell - world) / 1e6;
    e.textContent = `Quy đổi ${fmtNum(world / 1e6, 1)} triệu đồng/lượng theo tỷ giá Vietcombank, chưa tính thuế, phí.` +
      (gap ? ` Vàng miếng SJC đang ${gap > 0 ? "cao" : "thấp"} hơn ${fmtNum(Math.abs(gap), 1)} triệu.` : "");
  }
  let goldAt = 0;
  async function refreshGold(redraw) {
    if (Date.now() - goldAt < 5 * 60 * 1000) return;
    goldAt = Date.now();
    const g = await GIA.gold();
    if (g.sjc || g.pnj) { state.gold = { ...goldNow(), ...g }; redraw(); paintGold(); }
  }
  function goldTable() {
    const g = goldNow();
    const rows = ["sjc", "pnj"].flatMap((k) => (g[k] || {}).items || []);
    if (!rows.length) return h("p.muted.small", null, "Chưa tải được giá vàng trong nước.");
    const at = [["SJC", "https://sjc.com.vn/", g.sjc], ["PNJ", "https://www.pnj.com.vn/site/gia-vang", g.pnj]].filter((x) => x[2]);
    return h("div", null, h("table.retail-table.gold-table", null,
      h("thead", null, h("tr", null, ["Triệu đồng/lượng", "Mua vào", "Bán ra"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", null, rows.map((x) => h("tr", null, h("td", null, x.name), h("td.num", null, fmtNum(x.buy / 1e6, 1)), h("td.num", null, fmtNum(x.sell / 1e6, 1)))))),
      h("p.muted.small.market-src", null, "Giá tại TP.HCM. ", at.flatMap(([n, url, x], i) => [i ? "; " : "", h("a", ext(url), n), ` cập nhật ${x.as_of}`]), "."));
  }

  function moneyBoard() {
    const dom = h("div", null, goldTable());
    const gold = h("section.market", { "aria-label": "Giá vàng" }, h("div.market-head", null, h("h2", null, "Giá vàng"), liveStatus("XAU")),
      h("div.tiles", null, liveTile("Vàng thế giới (USD/ounce)", "XAU"), sjcTile()),
      h("p.muted.small.gold-world", { "data-gold-world": true }), dom,
      h("details.market-more", { ontoggle: (e) => { if (e.target.open && !e.target.dataset.done) { e.target.dataset.done = 1;
        e.target.append(compareTable([["XAU", "Vàng"]], ["binance", "okx", "bybit"]), h("div.market-grid", null, liveChart("XAU", "Vàng thế giới", 0)),
          h("p.muted.small.market-src", null, "Vàng thế giới là hợp đồng vĩnh cửu trên sàn điện tử, chạy 24/7, có thể lệch nhẹ so với giá giao ngay.")); GIA.start(); } } },
        h("summary", null, "Giá từng sàn và biểu đồ vàng", icon("right"))));
    function sjcTile() {
      const bar = sjcBar(), ch = bar && sjcChange(bar);
      return h("div.tile", null, h("span", null, "Vàng miếng SJC bán ra (triệu)"), h("b.num", null, bar ? fmtNum(bar.sell / 1e6, 1) : "–"),
        ch === null || ch === undefined ? null : h(`small.num.${trendCls(ch)}`, null, signed(ch, 1)));
    }
    const coins = h("section.market", { "aria-label": "Giá tiền số" }, h("div.market-head", null, h("h2", null, "Giá tiền số"), liveStatus("BTC")),
      h("table.retail-table.coin-table", null,
        h("thead", null, h("tr", null, ["Đồng tiền", "Giá (USD)", "24 giờ"].map((t) => h("th", { scope: "col" }, t)))),
        h("tbody", null, Object.entries(GIA.COINS).map(([k, name]) => h("tr", null, h("td", null, name, name === k ? null : h("span.muted.small", null, ` ${k}`)),
          h("td.num", null, liveNum(k)), h("td.num", null, livePct(k)))))),
      h("details.market-more", { ontoggle: (e) => { if (e.target.open && !e.target.dataset.done) { e.target.dataset.done = 1;
        e.target.append(compareTable([["BTC", "Bitcoin"], ["ETH", "Ethereum"], ["SOL", "Solana"]], ["binance", "okx", "bybit", "coinbase"]),
          h("div.market-grid", null, liveChart("BTC", "Bitcoin", 0), liveChart("ETH", "Ethereum", 0))); GIA.start(); } } },
        h("summary", null, "So giá các sàn và biểu đồ", icon("right"))),
      h("p.muted.small.market-src.money-note", null, "Giá giao ngay theo USDT, để tham khảo, không phải lời khuyên đầu tư."));
    refreshGold(() => { dom.replaceChildren(goldTable()); $(".tiles", gold).lastChild.replaceWith(sjcTile()); });
    return h("div.money", null, gold, coins);
  }

  // Giá thành phẩm thế giới bình quân mỗi kỳ, Bộ Công Thương ghi trong thông báo điều hành giá
  function worldPrices(m) {
    const hist = (m.retail_history || []).filter((x) => x.world), now = hist[0];
    if (!now) return null;
    const from = (m.retail_history || [])[(m.retail_history || []).indexOf(now) + 1];
    const short = (n) => n.replace(/^Xăng |\s*0[,.]05S|\s*180CST/g, "");
    const names = now.world.map((x) => x.name);
    return h("div.world", null, h("h3", null, "Giá thành phẩm thế giới"),
      h("p.market-sub", null, `USD/thùng (mazut: USD/tấn), bình quân ${from ? `từ ${fmtDM(from.effective)} đến ${fmtDM(now.effective)}` : `kỳ ${fmtDM(now.effective)}`}`),
      h("div.tiles", null, now.world.map((x) => h("div.tile", null, h("span", null, short(x.name)), h("b.num", null, fmtNum(x.price, 2)), h(`small.num.${trendCls(x.change)}`, null, signed(x.change, 2))))),
      h("details.market-more", null, h("summary", null, "Giá thành phẩm các kỳ trước", icon("right")),
        h("table.retail-table.hist-table.world-table", null,
          h("thead", null, h("tr", null, h("th", { scope: "col" }, "Kỳ"), names.map((n) => h("th", { scope: "col" }, short(n))))),
          h("tbody", null, hist.map((x) => h("tr", null, h("td", null, x.url ? h("a", ext(x.url), fmtDM(x.effective)) : fmtDM(x.effective)),
            names.map((n) => { const it = x.world.find((w) => w.name === n); return h("td.num", null, it ? fmtNum(it.price, n.includes("mazut") ? 0 : 1) : "–"); }))))),
        h("p.muted.small.market-src", null, "Theo ", h("a", ext(now.url), "Bộ Công Thương"), ", cơ sở để tính giá bán lẻ trong nước.")));
  }

  function marketBoard() {
    const m = state.data.market || {};
    if (!m.crude && !m.retail && !m.fx) return null;
    const box = h("section.market", { "aria-label": "Bảng giá xăng dầu" });
    const d = m.next_cycle && new Date(`${m.next_cycle}T12:00:00+07:00`);
    const r = m.retail;
    const hasRetail = r && r.items && r.items.length;
    box.append(h("div.market-head", null, h("h2", null, "Giá bán lẻ trong nước"),
      d ? h("span.market-next", null, `Kỳ điều hành tới: ${WEEKDAY[d.getUTCDay()]} ${fmtDM(m.next_cycle)} (dự kiến)`) : null));
    const short = (n) => n.replace(/^Xăng |\s*0[,.]05S|-III|\s*180CST.*$/g, "");
    const tile = (label, value, change, unit) => h("div.tile", null, h("span", null, label), h("b.num", null, value), change === null ? null : h(`small.num.${trendCls(change)}`, null, unit ? `${signed(change, 1)}%` : signed(change)));
    const more = h("details.market-more", null, h("summary", null, "Bảng giá đầy đủ, biểu đồ và nguồn", icon("right")));
    box.append(...(hasRetail ? [h("p.market-sub", null, `Đồng mỗi lít hoặc kg, áp dụng từ ${fmtTime(r.effective)} ngày ${fmtDM(r.effective)}`), h("div.tiles", null, r.items.map((it) => tile(short(it.name), fmtNum(it.price), it.change)))] : []),
      more,
      h("div.world", null, h("div.market-head", null, h("h3", null, "Dầu thô trên sàn điện tử"), liveStatus("BZ")),
        h("div.tiles.tiles-3", null, liveTile("Brent", "BZ", crudeAlt("brent")), liveTile("WTI", "CL", crudeAlt("wti")), m.fx ? h("div.tile", null, h("span", null, "USD Vietcombank"), h("b.num", null, fmtNum(m.fx.sell)), h("small.muted", null, "bán ra")) : null),
        compareTable([["BZ", "Brent"], ["CL", "WTI"]], ["binance", "okx", "bybit"]),
        h("details.market-more", { ontoggle: (e) => { if (e.target.open && !e.target.dataset.done) { e.target.dataset.done = 1; e.target.append(h("div.market-grid", null, liveChart("BZ", "Dầu Brent", 2), liveChart("CL", "Dầu WTI", 2)),
          h("p.muted.small.market-src", null, "USD/thùng. Đây là hợp đồng vĩnh cửu trên sàn điện tử, chạy 24/7 cả ngày nghỉ, có thể lệch nhẹ so với giá đóng cửa của sàn ICE và NYMEX.")); } } },
          h("summary", null, "Biểu đồ 7 ngày", icon("right")))),
      worldPrices(m) || "");
    const wk = (state.data.digests || []).find((g) => g.kind === "weekly");
    if (wk) box.append(h("a.market-week", { href: `#/nghe/${wk.id}` }, icon("listen"), h("span", null, wk.title), icon("right")));
    if (!store.get(LS.push, []).includes("gia")) box.append(h("button.market-week", { type: "button", onclick: openNotify }, icon("bell"), h("span", null, "Báo cho tôi khi có giá mới"), icon("right")));
    fillMarket(more, m, r, hasRetail);
    return box;
  }

  // Phần mở rộng của bảng giá: bảng chi tiết, biểu đồ 30 phiên, nguồn số liệu
  function fillMarket(box, m, r, hasRetail) {
    if (hasRetail) {
      box.append(h("p.market-sub", null, `Áp dụng từ ${fmtTime(r.effective)} ngày ${fmtDM(r.effective)}`),
        h("table.retail-table", null,
          h("thead", null, h("tr", null, ["Mặt hàng", "Giá (đồng)", "Thay đổi"].map((t) => h("th", { scope: "col" }, t)))),
          h("tbody", null, r.items.map((it) => h("tr", null, h("td", null, it.name), h("td.num", null, fmtNum(it.price)), h(`td.num.${trendCls(it.change)}`, null, signed(it.change)))))),
        h("p.muted.small.market-src", null, "Theo ", h("a", ext(r.url), r.source), r.official ? ". Giá tối đa vùng 1." : ". AI đọc từ bài báo, giá tối đa vùng 1, nên đối chiếu thông báo chính thức."));
      const hist = retailHistory(m.retail_history);
      if (hist) box.append(hist);
    } else {
      box.append(h("p.muted.small", null, "Chưa có giá bán lẻ. Bảng tự cập nhật khi có bài báo về kỳ điều hành giá tiếp theo."));
    }
    const grid = h("div.market-grid");
    ["brent", "wti"].forEach((k) => {
      const c = (m.crude || {})[k];
      if (!c) return;
      const wk = c.week_change_pct;
      grid.append(h("div.crude", null,
        h("div.crude-top", null, h("span.crude-name", null, `Dầu ${c.name}`), h("span.muted.small", null, `giao ngay ${fmtDM(c.date)}`)),
        h("div.crude-val", null, h("b", null, fmtNum(c.value, 2)), h("span.muted.small", null, " USD/thùng")),
        h("div.crude-chg.small", null, h(`span.${trendCls(c.change)}`, null, `${signed(c.change, 2)} (${fmtNum(c.change_pct, 1)}%)`),
          wk === null || wk === undefined ? null : h("span.muted", null, ` · 7 ngày ${wk > 0 ? "+" : ""}${fmtNum(wk, 1)}%`)),
        sparkline(c)));
    });
    if (m.fx) grid.append(h("div.crude", null,
      h("div.crude-top", null, h("span.crude-name", null, "Tỷ giá USD"), h("span.muted.small", null, "Vietcombank")),
      h("div.crude-val", null, h("b", null, fmtNum(m.fx.sell)), h("span.muted.small", null, " đồng (bán ra)")),
      h("div.muted.small", null, `Mua chuyển khoản ${fmtNum(m.fx.transfer)} · tiền mặt ${fmtNum(m.fx.buy)}`)));
    box.append(grid);
    box.append(h("div.market-foot", null, h("span.muted.small", null, "Giá dầu thô: FRED/EIA, giao ngay, chậm 1–3 ngày. Báo cáo tuần có vào tối Chủ nhật.")));
  }

  /* ── Bản tin (podcast) ── */
  const audio = $("#podcast-audio");
  const pod = { g: null };   // bản tin đang mở trong trình phát (null = trình phát đang dùng cho đọc tin)
  const chaptersOf = (g) => ((g.audio || {}).chapters || []);
  const chapterStart = (g, id) => (chaptersOf(g).find((c) => c.article_id === id) || {}).start;

  function digestMeta(g) {
    const fi = g.focus_items || [];
    const words = [g.intro, ...g.items.map((i) => i.text), ...fi.map((i) => i.text), g.outro].join(" ").split(/\s+/).length;
    const mins = Math.max(1, Math.round(g.audio ? g.audio.duration_s / 60 : words / 150));
    const n = g.items.length + fi.length;
    return g.kind === "weekly" ? `${g.items.length} phần · ${mins} phút` : `${n} tin · ${mins} phút · ${g.audio ? `giọng ${g.audio.voice || "tự nhiên"}` : "giọng máy"}`;
  }
  // id dạng "dg:…" để không nhầm với file giọng đọc của từng tin
  function digestQueue(g) {
    const q = [{ id: `dg:${g.id}-intro`, title: g.title, text: `${g.title}. ${g.intro}` }];
    g.items.forEach((it, k) => q.push({ id: `dg:${it.article_id}`, title: `${k + 1}. ${it.headline}`, text: `${it.headline}. ${it.text}` }));
    (g.focus_items || []).forEach((it, k) => q.push({
      id: `dg:${it.article_id}`, title: `${g.focus_title}: ${it.headline}`,
      text: `${k === 0 ? `Tiếp theo là ${g.focus_title}. ` : ""}${it.headline}. ${it.text}`,
    }));
    if (g.outro) q.push({ id: `dg:${g.id}-outro`, title: "Kết thúc bản tin", text: g.outro });
    return q;
  }
  const ttsDigest = (g) => (TTS.queue[0] || {}).id === `dg:${g.id}-intro`;
  function digestPlaying(g) { return pod.g === g ? !audio.paused : ttsDigest(g) && TTS.state === "playing"; }

  function toggleDigest(g) {
    if (pod.g === g) return audio.paused ? audio.play().catch(() => {}) : audio.pause();
    if (ttsDigest(g)) return TTS.toggle();
    playDigest(g);
  }
  // articleId: nghe từ tin đó; không có podcast (hoặc useVoice) thì đọc bằng giọng máy
  function playDigest(g, articleId, useVoice) {
    if (!g.audio || g.audioBad || useVoice) {
      const q = digestQueue(g);
      return startPlayback(q, Math.max(0, q.findIndex((x) => x.id === `dg:${articleId}`)));
    }
    TTS.stop(); // không đọc chồng hai giọng
    if (pod.g !== g) {
      pod.g = g;
      audio.src = g.audio.file;
      audio.dataset.src = g.audio.file;
    }
    audio.defaultPlaybackRate = audio.playbackRate = TTS.rate;
    const start = articleId ? chapterStart(g, articleId) : undefined;
    // gọi play() ngay trong lần bấm (điện thoại chặn phát nhạc nếu gọi muộn), rồi mới nhảy tới đoạn cần nghe
    audio.play().catch(() => {});
    if (start !== undefined) seekTo(start);
    syncPlayer();
  }
  function seekTo(t) {
    const g = pod.g;
    seekablePodcast().then(() => {
      if (pod.g !== g) return;
      const go = () => { audio.currentTime = Math.max(0, Math.min(t, (audio.duration || 1e9) - 1)); };
      if (audio.readyState >= 1) go(); else audio.addEventListener("loadedmetadata", go, { once: true });
    });
  }
  function closePodcast() {
    if (!pod.g) return;
    audio.pause();
    pod.g = null;
    syncPlayer();
  }

  // Cloudflare Pages không trả từng đoạn file (Range) nên trình duyệt không tua được file MP3 trên trang.
  // Tải trọn file podcast một lần (vài MB) rồi phát từ bộ nhớ: tua và nhảy theo mục lục đều được.
  const podBlobs = {};
  function seekablePodcast() {
    const file = audio.dataset.src;
    if (!file) return Promise.resolve();
    if (!podBlobs[file]) {
      podBlobs[file] = fetch(file).then((r) => { if (!r.ok) throw new Error(r.status); return r.blob(); }).then((b) => URL.createObjectURL(b));
      podBlobs[file].catch(() => { delete podBlobs[file]; });
    }
    return podBlobs[file].then((url) => {
      if (audio.dataset.src !== file || audio.src === url) return;
      const t = audio.currentTime, playing = !audio.paused;
      audio.src = url;
      return new Promise((done) => audio.addEventListener("loadedmetadata", () => { audio.currentTime = t; if (playing) audio.play().catch(() => {}); done(); }, { once: true }));
    }).catch(() => {});
  }
  function curChapter() {
    const list = pod.g ? chaptersOf(pod.g) : [];
    let i = -1;
    list.forEach((c, k) => { if (c.start <= audio.currentTime + 0.3) i = k; });
    return { list, i };
  }
  function jumpChapter(step) {
    const { list, i } = curChapter();
    const c = list[i + step];
    if (c) seekTo(c.start); else if (step < 0) seekTo(0);
  }

  function initPodcast() {
    audio.addEventListener("play", () => { TTS.stop(); seekablePodcast(); bindMediaKeys(); syncPlayer(); });
    ["pause", "timeupdate", "loadedmetadata"].forEach((ev) => audio.addEventListener(ev, syncPlayer));
    audio.addEventListener("ended", () => { audio.currentTime = 0; closePodcast(); });
    audio.addEventListener("error", () => {
      const g = pod.g;
      if (!g || !audio.getAttribute("src")) return;
      g.audioBad = true; // file MP3 chưa có hoặc lỗi → đọc bằng giọng máy
      pod.g = null;
      toast("Chưa tải được podcast, chuyển sang giọng máy");
      playDigest(g);
    });
  }

  // Giá bán lẻ trong nước qua các kỳ điều hành: đường bậc thang (giá giữ nguyên tới kỳ sau) + bảng số
  const FUELS = [["e5", "E5 RON 92", /E5/i], ["e10", "E10 RON 95", /E10/i], ["do", "Dầu diesel", /diesel/i], ["fo", "Dầu mazut", /mazut/i]];
  function retailHistory(history) {
    const list = [...(history || [])].sort((a, b) => a.effective.localeCompare(b.effective));
    if (list.length < 3) return null;
    const get = (c, re) => c.items.find((x) => re.test(x.name));
    const lines = FUELS.slice(0, 3).filter(([, , re]) => list.every((c) => get(c, re)));  // mazut tính theo kg nên chỉ có trong bảng
    const W = 340, H = 196, L = 40, R = 48, T = 10, B = 24;
    const t0 = Date.parse(list[0].effective), t1 = Math.max(Date.now(), Date.parse(list[list.length - 1].effective) + 864e5);
    const vals = lines.flatMap(([, , re]) => list.map((c) => get(c, re).price));
    const step = [1000, 2000, 5000, 10000].find((s) => (Math.max(...vals) - Math.min(...vals)) / s <= 4) || 20000;
    const lo = Math.floor(Math.min(...vals) / step) * step, hi = Math.ceil(Math.max(...vals) / step) * step;
    const x = (t) => L + (t - t0) / (t1 - t0) * (W - L - R), y = (v) => T + (hi - v) / (hi - lo) * (H - T - B);
    const mk = (tag, attrs, text) => { const e = document.createElementNS(NS, tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); if (text) e.textContent = text; return e; };
    const svg = mk("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Giá bán lẻ trong nước từ ${fmtDM(list[0].effective)} đến nay, số liệu trong bảng bên dưới` });
    for (let v = lo; v <= hi; v += step) svg.append(mk("line", { class: "ax", x1: L, x2: W - R, y1: y(v), y2: y(v) }), mk("text", { class: "ax-t", x: L - 6, y: y(v) + 3.5, "text-anchor": "end" }, fmtNum(v)));
    const every = Math.ceil(list.length / 4);
    list.forEach((c, i) => { if ((list.length - 1 - i) % every === 0) svg.append(mk("text", { class: "ax-t", x: x(Date.parse(c.effective)), y: H - 7, "text-anchor": i ? "middle" : "start" }, fmtDM(c.effective))); });
    const guide = mk("line", { class: "spark-guide", y1: T, y2: H - B });
    svg.append(guide);
    const ends = [];
    const dots = lines.map(([k, name, re]) => {
      const d = list.map((c, i) => { const px = x(Date.parse(c.effective)).toFixed(1), py = y(get(c, re).price).toFixed(1); return i ? `H${px}V${py}` : `M${px},${py}`; }).join("") + `H${(W - R).toFixed(1)}`;
      const dot = mk("circle", { class: `fuel-dot f-${k}`, r: 4 });
      svg.append(mk("path", { class: `fuel-line f-${k}`, d }));
      ends.push({ name: name.replace("Dầu diesel", "Diesel").split(" ")[0], y: y(get(list[list.length - 1], re).price) });
      return dot;
    });
    // tên ở cuối đường, đẩy ra nếu hai đường sát nhau
    ends.sort((a, b) => a.y - b.y).forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1].y + 13); });
    ends.forEach((e) => svg.append(mk("text", { class: "end-t", x: W - R + 7, y: e.y + 3.5 }, e.name)));
    svg.append(...dots);
    const legend = h("div.fuel-legend");
    const show = (i) => {
      const c = list[i], px = i === list.length - 1 ? W - R : x(Date.parse(c.effective));
      guide.setAttribute("x1", px); guide.setAttribute("x2", px);
      guide.style.opacity = i === list.length - 1 ? 0 : 1;
      dots.forEach((e, n) => { e.setAttribute("cx", px); e.setAttribute("cy", y(get(c, lines[n][2]).price)); });
      legend.replaceChildren(h("span.when", null, `Từ ${fmtTime(c.effective)} ngày ${fmtDM(c.effective)}`),
        ...lines.map(([k, name, re]) => h("span", null, h(`i.f-${k}`), `${name} `, h("b.num", null, fmtNum(get(c, re).price)))));
    };
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect(), t = t0 + ((e.clientX - r.left) / r.width * W - L) / (W - L - R) * (t1 - t0);
      show(Math.max(0, list.findLastIndex((c) => Date.parse(c.effective) <= t)));
    });
    svg.addEventListener("pointerleave", () => show(list.length - 1));
    show(list.length - 1);
    const cols = FUELS.filter(([, , re]) => list.some((c) => get(c, re)));
    const first = list[0], last = list[list.length - 1];
    const sum = lines.map(([, name, re]) => { const d = get(last, re).price - get(first, re).price; return `${name.replace("Dầu", "dầu")} ${d > 0 ? "tăng" : "giảm"} ${fmtNum(Math.abs(d))} đồng`; }).join(", ");
    return h("section.fuel-hist", null, h("h3", null, "Diễn biến giá trong nước"), h("p.market-sub", null, `So với ${fmtDM(first.effective)}: ${sum}.`), legend, svg,
      h("div.table-wrap", null, h("table.retail-table.hist-table", null,
        h("thead", null, h("tr", null, h("th", { scope: "col" }, "Kỳ"), cols.map(([, name]) => h("th", { scope: "col" }, name.replace("Dầu diesel", "Diesel").replace("Dầu mazut", "Mazut").split(" ")[0])))),
        h("tbody", null, [...list].reverse().map((c) => h("tr", null, h("td", null, c.url ? h("a", { ...ext(c.url), title: `Theo ${c.source}` }, fmtDM(c.effective)) : fmtDM(c.effective)),
          cols.map(([, , re]) => { const it = get(c, re); return it ? h("td.num", null, fmtNum(it.price), h(`small.${trendCls(it.change)}`, null, signed(it.change))) : h("td", null, "–"); })))))),
      h("p.muted.small", null, "Giá tối đa vùng 1, đồng mỗi lít (mazut: đồng mỗi kg). Bấm ngày để xem thông báo gốc."));
  }

  function tocButton(g, it, n) {
    const t = g.audioBad ? undefined : chapterStart(g, it.article_id);
    return h("li", null, h("button", { type: "button", "data-ch": it.article_id, title: "Nghe từ tin này", onclick: () => playDigest(g, it.article_id) },
      h("span", null, t !== undefined ? fmtDur(t) : n ? String(n) : "Nghe"), h("span", null, it.headline)));
  }

  function viewListen(id) {
    const list = state.data.digests || [];
    const g = id ? list.find((x) => x.id === id) : list.find((x) => x.kind !== "weekly") || list[0];
    state.visible = [];
    const quick = [["Tin nổi bật", (a) => a.importance >= 7], ...(focus().name ? [[focus().name, (a) => a.focus]] : []),
      ...["thoi-su", "the-gioi", "kinh-te", "cong-nghe"].filter((k) => (state.data.categories || {})[k]).map((k) => [catName(k), (a) => a.category === k])];
    const rail = h("aside.rail", null,
      h("section", null, bhead("Nghe theo mục"), h("p.muted.small", null, "Đọc liên tục 20 tin nổi bật nhất của mỗi mục."),
        h("div.tags", null, quick.map(([label, fn]) => h("button.tag", { type: "button", onclick: () => startPlayback(sortHot(state.articles.filter(fn)).slice(0, 20).map(speechItem), 0) }, icon("play"), label)))),
      list.length > 1 ? h("section", null, bhead("Bản tin trước"), h("div.events", null, list.filter((x) => x !== g).map((x) => h("a", { href: `#/nghe/${x.id}` },
        h("span", null, h("b", null, x.title), h("span.muted.small", null, digestMeta(x))), icon("right"))))) : null);
    const head = h("div.page-head", null, h("h1", null, "Nghe tin"));
    if (!g) return [head, h("div.cols", null, h("div.empty", null, id ? "Bản tin này không còn trên trang." : "Chưa có bản tin nào."), rail)];
    cur.title = g.title;
    const seek = h("input", { type: "range", id: "deck-seek", min: 0, max: 1000, value: 0, "aria-label": "Tua bản tin", "data-pod": g.id });
    seek.oninput = () => { seek.dataset.drag = "1"; $("#deck-now").textContent = fmtDur(seek.value / 1000 * g.audio.duration_s); };
    seek.onchange = () => { delete seek.dataset.drag; const t = seek.value / 1000 * g.audio.duration_s; if (pod.g !== g) playDigest(g); seekTo(t); };
    const skip = (s) => () => { if (pod.g === g) seekTo(audio.currentTime + s); };
    const deck = h("section.deck", { "aria-label": g.title }, h("h2", null, g.title), h("p.muted.small", null, digestMeta(g)),
      g.audio ? h("div.seek", null, h("span", { id: "deck-now" }, "0:00"), seek, h("span", null, fmtDur(g.audio.duration_s))) : null,
      h("div.deck-ctrl", null, g.audio ? h("button.icon-btn", { type: "button", onclick: skip(-15), "aria-label": "Lùi 15 giây" }, "−15s") : null,
        h("button.round", { type: "button", "data-pod": g.id, "aria-label": `Nghe ${g.title}`, onclick: () => toggleDigest(g) }, icon("play")),
        g.audio ? h("button.icon-btn", { type: "button", onclick: skip(15), "aria-label": "Tới 15 giây" }, "+15s") : null),
      g.audio ? h("div.deck-links", null, h("a.link", { href: g.audio.file, download: `${g.id}.mp3` }, icon("down"), "Tải MP3"),
        h("button.link", { type: "button", onclick: () => { closePodcast(); playDigest(g, null, true); } }, "Nghe bằng giọng máy")) : null);
    const fi = g.focus_items || [];
    const toc = h("ol.toc", null, g.items.map((it, k) => tocButton(g, it, k + 1)), fi.length ? h("li.toc-head", null, g.focus_title) : null, fi.map((it) => tocButton(g, it)));
    const full = h("details.full", null, h("summary", null, "Đọc toàn văn bản tin"), h("p", null, g.intro),
      [...g.items, ...fi].flatMap((it) => [h("h3", null, it.headline), h("p", null, it.text)]), g.outro ? h("p", null, g.outro) : null);
    return [head, h("div.cols", null, h("div", null, deck, toc, full), rail)];
  }

  /* ── Đọc tin ── */
  // "lúc 7 giờ 5 ngày 9 tháng 12" theo giờ Việt Nam (đọc lên cho rõ tin đăng khi nào)
  function spokenTime(iso) {
    if (!iso) return "";
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
      timeZone: TZ, hour: "numeric", minute: "numeric", day: "numeric", month: "numeric", hourCycle: "h23",
    }).formatToParts(new Date(iso)).map((x) => [x.type, x.value]));
    return `lúc ${+p.hour} giờ ${+p.minute ? +p.minute + " " : ""}ngày ${+p.day} tháng ${+p.month}`;
  }
  function speechItem(a) {
    const others = (a.related || []).map(srcName).filter(Boolean);
    const also = others.length ? ` Cùng đưa tin: ${others.join(", ")}.` : "";
    const when = spokenTime(a.published_at);
    return { id: a.id, title: a.title_vi, text: `Tin từ ${srcName(a)}${when ? `, đăng ${when}` : ""}. ${a.title_vi}. ${a.summary_vi.replace(/\s+/g, " ")}${also}` };
  }
  function startPlayback(queue, start) {
    closePodcast();
    if (!queue.length) return toast("Chưa có tin để đọc");
    if (!TTS.available) return toast("Trình duyệt này không hỗ trợ đọc văn bản");
    if (!TTS.voice && !(TTS.server && TTS.natural)) toast("Máy chưa có giọng tiếng Việt, xem hướng dẫn trong Cài đặt");
    else if (state.byId.has(queue[start]?.id) && waitingVoice(state.byId.get(queue[start].id)))
      toast(`Tin vừa lên, giọng ${TTS.serverVoice} đang đọc, ít phút nữa có. Tạm nghe giọng máy.`);
    bindMediaKeys();
    TTS.playList(queue, start);
  }
  function playFrom(i) { startPlayback(state.visible.map(speechItem), i); }

  function highlightReading() {
    const c = TTS.state !== "idle" ? TTS.current() : null;
    $$(".reading").forEach((e) => e.classList.remove("reading"));
    $$('[data-act="listen"]').forEach((b) => {
      const on = c && b.dataset.id === c.id;
      setIcon(b, on && TTS.state === "playing" ? "pause" : "listen");
      const t = $("span", b);
      if (t) t.textContent = on ? (TTS.state === "playing" ? "Tạm dừng" : "Nghe tiếp") : "Nghe";
    });
    if (c) $$(`[data-id="${CSS.escape(c.id)}"]`).forEach((e) => { if (e.dataset.act === undefined) e.classList.add("reading"); });
  }

  /* Giữ màn hình sáng khi đang đọc bằng giọng máy (đa số điện thoại dừng đọc khi tắt màn hình) */
  let wakeLock = null;
  async function syncWakeLock() {
    const want = TTS.state === "playing" && store.get(LS.wake, true) && "wakeLock" in navigator;
    try {
      if (want && !wakeLock) {
        wakeLock = await navigator.wakeLock.request("screen");
        wakeLock.addEventListener("release", () => { wakeLock = null; });
      } else if (!want && wakeLock) {
        await wakeLock.release();
        wakeLock = null;
      }
    } catch { wakeLock = null; }
  }

  /* Nút điều khiển trên màn hình khoá / tai nghe */
  function bindMediaKeys() {
    if (!("mediaSession" in navigator)) return;
    const set = (k, fn) => { try { navigator.mediaSession.setActionHandler(k, fn); } catch { /* không hỗ trợ */ } };
    set("play", () => (pod.g ? audio.play() : TTS.resume()));
    set("pause", () => (pod.g ? audio.pause() : TTS.pause()));
    set("nexttrack", () => (pod.g ? jumpChapter(1) : TTS.next()));
    set("previoustrack", () => (pod.g ? jumpChapter(-1) : TTS.prev()));
  }
  let lastMeta = "";
  function syncMediaSession(title, playing) {
    if (!("mediaSession" in navigator)) return;
    try {
      if (title && title !== lastMeta) navigator.mediaSession.metadata = new MediaMetadata({ title, artist: "Tin Mới", artwork: [{ src: "icons/icon-512.png", sizes: "512x512", type: "image/png" }] });
      lastMeta = title;
      navigator.mediaSession.playbackState = title ? (playing ? "playing" : "paused") : "none";
    } catch { /* không hỗ trợ */ }
  }

  /* ── Trình phát chung cho podcast và đọc tin ── */
  function syncPlayer() {
    const c = TTS.current(), tts = TTS.state !== "idle" && !!c, on = !!pod.g || tts;
    $("#player").hidden = !on;
    document.body.classList.toggle("has-player", on);
    let title = "", playing = false, chapterId = null;
    if (pod.g) {
      const { list, i } = curChapter();
      const total = audio.duration || pod.g.audio.duration_s || 1;
      playing = !audio.paused;
      title = i >= 0 && list[i].article_id ? list[i].title : pod.g.title;
      chapterId = i >= 0 ? list[i].article_id : null;
      $("#player-state").textContent = pod.g.title;
      $("#player-pos").textContent = `· ${fmtDur(audio.currentTime)}`;
      $("#player-prog").style.transform = `scaleX(${Math.min(1, audio.currentTime / total)})`;
    } else if (tts) {
      playing = TTS.state === "playing";
      title = c.title;
      if (c.id.startsWith("dg:")) chapterId = c.id.slice(3);
      $("#player-state").textContent = TTS.loading ? "Đang tải giọng…" : TTS.mode === "audio" ? `Giọng ${TTS.serverVoice || "tự nhiên"}` : "Giọng máy";
      $("#player-pos").textContent = `· ${TTS.idx + 1}/${TTS.queue.length}`;
      $("#player-prog").style.transform = `scaleX(${(TTS.idx + 1) / TTS.queue.length})`;
    }
    $("#player-title").textContent = title;
    setIcon($("#p-toggle"), playing ? "pause" : "play");
    $("#p-toggle").setAttribute("aria-label", playing ? "Tạm dừng" : "Tiếp tục");
    $("#p-rate").textContent = `${TTS.rate.toFixed(1)}×`;
    $$("button[data-pod]").forEach((b) => {
      const g = (state.data?.digests || []).find((x) => x.id === b.dataset.pod);
      setIcon(b, g && digestPlaying(g) ? "pause" : "play");
      if (g) b.setAttribute("aria-label", `${digestPlaying(g) ? "Tạm dừng" : "Nghe"} ${g.title}`);
    });
    $$("[data-ch]").forEach((b) => b.classList.toggle("on", !!chapterId && b.dataset.ch === chapterId));
    const seek = $("#deck-seek");
    if (seek && pod.g && seek.dataset.pod === pod.g.id && !seek.dataset.drag) {
      seek.value = 1000 * audio.currentTime / (audio.duration || pod.g.audio.duration_s || 1);
      $("#deck-now").textContent = fmtDur(audio.currentTime);
    }
    syncMediaSession(title, playing);
  }

  let lastItem = null, lastTouch = 0;
  TTS.onChange(() => {
    const c = TTS.current();
    syncPlayer();
    highlightReading();
    if (c && c.id !== lastItem) {
      lastItem = c.id;
      if (state.byId.has(c.id)) {
        markRead(c.id);
        // cuộn theo tin đang đọc, trừ khi người dùng đang tự cuộn
        const e = Date.now() - lastTouch > 8000 && $(`article[data-id="${CSS.escape(c.id)}"]:not(.story-page)`);
        if (e) e.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
    if (!c) lastItem = null;
    fillVoices();
    syncWakeLock();
  });

  function setRate(r) {
    TTS.setRate(r);
    audio.defaultPlaybackRate = audio.playbackRate = r;
    $("#p-rate").textContent = `${r.toFixed(1)}×`;
  }

  /* ── Nút nghe / lưu / chia sẻ trên từng tin ── */
  async function share(a) {
    // link về trang đọc tin của Tin Mới (web/_worker.js trả tiêu đề, tóm tắt cho Zalo, Facebook)
    const url = `${location.origin}/tin/${dayOf(a)}/${a.id}`;
    if (navigator.share) {
      try { await navigator.share({ title: a.title_vi, text: a.title_vi, url }); } catch { /* người dùng huỷ */ }
      return;
    }
    try {
      await navigator.clipboard.writeText(`${a.title_vi}\n${url}`);
      toast("Đã chép link tin, dán vào Zalo hoặc Messenger để gửi");
    } catch { toast("Không chia sẻ được trên trình duyệt này"); }
  }
  function toggleSave(a) {
    const on = !state.saved[a.id];
    if (on) state.saved[a.id] = a; else delete state.saved[a.id];
    store.set(LS.saved, state.saved);
    toast(on ? "Đã lưu vào mục Của tôi" : "Đã bỏ lưu");
    if (cur.name === "me" && cur.redraw) cur.redraw();
    $$(`[data-act="save"][data-id="${CSS.escape(a.id)}"]`).forEach((b) => {
      b.setAttribute("aria-pressed", String(on));
      b.title = on ? "Đã lưu" : "Lưu";
      const t = $("span", b);
      if (t) t.textContent = b.title;
    });
  }
  function onAct(e) {
    const b = e.target.closest("[data-act]");
    if (!b) return;
    const a = state.byId.get(b.dataset.id) || state.saved[b.dataset.id];
    if (!a) return;
    if (b.dataset.act === "save") return toggleSave(a);
    if (b.dataset.act === "share") return share(a);
    const c = TTS.current();
    if (c && c.id === a.id && TTS.state !== "idle") return TTS.toggle();
    lastTouch = Date.now();
    playFrom(Math.max(0, state.visible.findIndex((x) => x.id === a.id)));
  }

  /* ── Điều hướng ── */
  const ROUTES = {
    "": ["home", viewHome, "Tin Mới"], "tat-ca": ["all", viewAll, "Mới nhất"], muc: ["muc", viewMenu, "Chuyên mục"],
    "xang-dau": ["focus", viewFocus, "Xăng dầu"], tin: ["article", viewArticle], "su-kien": ["stories", viewStories, "Dòng sự kiện"],
    nghe: ["nghe", viewListen, "Nghe tin"], "cua-toi": ["me", viewMe, "Của tôi"], "chua-xem": ["new", viewNew, "Tin chưa xem"], tim: ["search", viewSearch, "Tìm kiếm"],
  };
  const views = new Map();   // địa chỉ → trạng thái trang (chỗ đang cuộn, sắp xếp, ngày…) để Quay lại đúng chỗ
  let cur = { name: "", hash: "", key: "", vs: {} }, prev = cur;
  let byLink = false, depth = 0, seq = 0;

  function goBack() { if (depth > 1) history.back(); else location.hash = "#/"; }

  async function route() {
    if (!state.data) return;
    const hash = location.hash.startsWith("#/") ? location.hash : "#/";
    const [path, qs] = hash.slice(2).split("?");
    const [head, arg] = path.split("/").map((s) => { try { return decodeURIComponent(s); } catch { return s; } });
    const key = path;
    if (cur.key !== undefined && cur.name) cur.vs.y = window.scrollY;
    const fresh = byLink || !views.has(key);
    byLink = false;
    if (fresh) views.set(key, {});
    if (!stepDir) depth++;
    prev = cur;
    let [name, view, title] = ROUTES[head] || ["lost", viewLost, "Không tìm thấy"];
    if (head === "muc" && arg) { name = "cat"; view = viewCat; title = catName(arg); }
    if (head === "su-kien" && arg) { name = "story"; view = viewStory; }
    const mine = cur = { name, hash, key, vs: views.get(key), title, arg };
    const my = ++seq;
    $("#to-top").hidden = true;
    $("#top").classList.remove("up");
    const open = () => view(arg, new URLSearchParams(qs || ""));
    // mới có gói mở đầu: trang nhất, trang nghe và tin có trong gói mở được ngay, trang khác chờ đủ tin
    const ready = !state.data.partial || name === "home" || name === "nghe" || (name === "article" && state.byId.has(arg));
    let out = ready ? open() : ensureFull().then(open, () => h("div.empty", null, "Chưa tải được tin. Kiểm tra kết nối mạng rồi thử lại.",
      h("br"), h("button.btn", { type: "button", onclick: () => location.reload() }, "Tải lại")));
    stepDir = 0;
    if (out instanceof Promise) {
      $("#view").replaceChildren(h("div.skeleton.big"), h("div.skeleton"), h("div.skeleton"));
      out = await out;
      if (my !== seq) return; // đã chuyển sang trang khác trong lúc tải
    }
    $("#view").replaceChildren(...[out].flat().filter(Boolean));
    document.title = mine.title && name !== "home" ? `${mine.title} | Tin Mới` : "Tin Mới";
    syncNav();
    syncPlayer();
    highlightReading();
    if ($("[data-q]")) { paintLive(); GIA.start(); }
    if (depth > 1) $("#view").focus({ preventScroll: true });
    if (mine.after) mine.after();
    window.scrollTo(0, fresh ? 0 : mine.vs.y || 0);
  }

  /* ── Cài đặt ── */
  function applyPrefs() {
    document.documentElement.dataset.font = store.get(LS.font, "m");
    document.documentElement.dataset.theme = store.get(LS.theme, "auto");
    $('meta[name="theme-color"]').content = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  }

  function fillVoices() {
    const sel = $("#set-voice");
    const hint = $("#voice-hint");
    if (!TTS.supported) { sel.innerHTML = "<option>Không hỗ trợ</option>"; return; }
    const key = TTS.voices.map((v) => v.voiceURI).join("|");
    if (sel.dataset.key === key && sel.options.length) return;
    sel.dataset.key = key;
    sel.innerHTML = "";
    if (!TTS.voices.length) {
      sel.innerHTML = "<option>Giọng mặc định của máy</option>";
      hint.hidden = false;
      hint.textContent = "Chưa tìm thấy giọng tiếng Việt. Android: Cài đặt → Hệ thống → Ngôn ngữ → Chuyển văn bản thành giọng nói → cài dữ liệu tiếng Việt. iPhone: Cài đặt → Trợ năng → Nội dung được đọc → Giọng nói → Tiếng Việt. Windows: Cài đặt → Thời gian & ngôn ngữ → Giọng nói → thêm Tiếng Việt (hoặc dùng trình duyệt Edge).";
      return;
    }
    const natural = TTS.voices.some((v) => /natural|online|neural|google/i.test(v.name));
    const desktop = !/android|iphone|ipad|mobile/i.test(navigator.userAgent);
    hint.hidden = natural || !desktop;
    hint.textContent = "Mẹo: mở trang bằng trình duyệt Microsoft Edge để giọng máy tự nhiên hơn.";
    TTS.voices.forEach((v) => {
      const o = h("option", { value: v.voiceURI }, `${v.name}${v.localService ? "" : " (online)"}`);
      if (TTS.voice && v.voiceURI === TTS.voice.voiceURI) o.selected = true;
      sel.appendChild(o);
    });
  }

  function renderSystem() {
    const d = state.data;
    const r = d.run || {};
    const errs = Object.entries(d.source_status || {}).filter(([, v]) => v.error);
    $("#run-info").textContent =
      `Lần chạy gần nhất: ${fmtDateTime(d.updated_at)} · lấy ${r.fetched ?? "?"} tin, mới ${r.new ?? "?"}, ` +
      `tóm tắt ${r.summarized ?? "?"} · ${r.duration_s ?? "?"} giây · AI: ${r.provider ?? "?"}` +
      (errs.length ? ` · ${errs.length} nguồn lỗi` : " · mọi nguồn hoạt động");
    // giọng đọc: tin lên web hơn 3 giờ mà chưa có file là bất thường
    const due = d.articles.filter((a) => Date.now() - Date.parse(a.fetched_at) > 3 * 3.6e6);
    const have = due.filter((a) => TTS.audioIds.has(a.id)).length;
    $("#voice-info").textContent = TTS.server && TTS.audioIds.size ? `Giọng ${TTS.serverVoice}: ${have}/${due.length} tin đã đọc sẵn` + (have < due.length * 0.9 ? " · đang thiếu, tạm đọc bằng giọng máy" : "") : TTS.server ? "Chưa tải được danh sách giọng đọc sẵn" : "";
    $("#source-list").replaceChildren(...Object.entries(d.sources || {}).map(([id, s]) => {
      const st = (d.source_status || {})[id];
      return h(st?.error ? "li.bad" : "li", null, s.name, h("span", null, st ? (st.error ? `lỗi: ${st.error}` : `${st.count} tin`) : "–"));
    }));
  }

  /* ── Thông báo về điện thoại (Web Push) ── */
  // Trình duyệt cấp một địa chỉ nhận thông báo; gửi địa chỉ đó và các mục đã chọn cho /push/sub (Worker trong push/).
  const pushOk = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
  async function pushCall(path, sub, topics) {
    const r = await fetch(`push/${path}`, sub ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...sub.toJSON(), topics }) } : {});
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || `lỗi ${r.status}`);
    return d;
  }
  const swReady = () => Promise.race([navigator.serviceWorker.ready, new Promise((_, no) => setTimeout(() => no(new Error("web chưa sẵn sàng, tải lại trang rồi thử lại")), 8000))]);
  async function setPush(topics) {
    if (topics.length && Notification.permission !== "granted" && await Notification.requestPermission() !== "granted") throw new Error("bạn chưa cho phép thông báo");
    const reg = await swReady();
    let sub = await reg.pushManager.getSubscription();
    if (!topics.length) {
      if (sub) { await pushCall("unsub", sub, []).catch(() => {}); await sub.unsubscribe(); }
    } else {
      if (!sub) {
        const { key } = await pushCall("key");
        const raw = Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
        sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: raw });
      }
      await pushCall("sub", sub, topics);
    }
    store.set(LS.push, topics);
  }
  function drawPush() {
    const ios = /iphone|ipad/i.test(navigator.userAgent), topics = store.get(LS.push, []);
    const blocked = pushOk() && Notification.permission === "denied";
    const hint = $("#notify-hint");
    hint.hidden = pushOk() && !blocked;
    hint.textContent = blocked ? "Máy đang chặn thông báo của web này. Mở phần cài đặt trang web của trình duyệt (hoặc cài đặt ứng dụng Tin Mới), cho phép Thông báo rồi mở lại."
      : ios ? "Trên iPhone: bấm nút Chia sẻ của Safari, chọn Thêm vào MH chính, rồi mở Tin Mới từ màn hình chính để bật thông báo (cần iOS 16.4 trở lên)."
        : "Trình duyệt này không nhận được thông báo. Hãy dùng Chrome, Edge hoặc Firefox.";
    $$("#notify-topics input").forEach((i) => { i.checked = topics.includes(i.value); i.disabled = !pushOk() || blocked; });
    $("#btn-test-push").hidden = !topics.length || !pushOk() || blocked;
  }
  function initPush() {
    $("#notify-topics").onchange = async () => {
      const boxes = $$("#notify-topics input"), topics = boxes.filter((i) => i.checked).map((i) => i.value);
      const had = store.get(LS.push, []).length;
      boxes.forEach((i) => { i.disabled = true; });
      try {
        await setPush(topics);
        toast(!topics.length ? "Đã tắt thông báo" : had ? "Đã lưu mục thông báo" : "Đã bật thông báo");
      } catch (e) { toast(`Chưa bật được: ${e.message}`); }
      drawPush();
    };
    $("#btn-test-push").onclick = async () => {
      try {
        const sub = await (await swReady()).pushManager.getSubscription();
        if (!sub) throw new Error("máy này chưa đăng ký, bỏ chọn rồi chọn lại một mục");
        await pushCall("test", sub, store.get(LS.push, []));
        toast("Đã gửi, thông báo sẽ hiện sau vài giây");
      } catch (e) { toast(`Không gửi được: ${e.message}`); }
    };
    if (!pushOk()) return;
    // bấm vào thông báo khi web đang mở → chuyển tới đúng tin
    navigator.serviceWorker.addEventListener("message", (e) => { if (e.data && /^#\//.test(e.data.goto || "")) { byLink = true; location.hash = e.data.goto; } });
    // mỗi tuần báo lại địa chỉ nhận (trình duyệt có thể đổi địa chỉ)
    const topics = store.get(LS.push, []), at = store.get("tm.pushAt", 0);
    if (topics.length && Notification.permission === "granted" && Date.now() - at > 7 * 864e5) setPush(topics).then(() => store.set("tm.pushAt", Date.now())).catch(() => {});
  }

  function openSettings() {
    drawPush();
    fillVoices();
    if (state.data) renderSystem();
    $("#set-rate").value = TTS.rate;
    $("#rate-val").textContent = `${TTS.rate.toFixed(1)}×`;
    $("#set-font").value = store.get(LS.font, "m");
    $("#set-theme").value = store.get(LS.theme, "auto");
    $("#set-wake").checked = store.get(LS.wake, true);
    $("#natural-row").hidden = !TTS.server;
    $("#set-natural").checked = TTS.natural;
    $("#natural-name").textContent = TTS.serverVoice || "giọng tự nhiên";
    $("#settings").showModal();
  }
  function initSettings() {
    const dlg = $("#settings");
    $("#btn-settings").onclick = openSettings;
    dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); }); // chạm ra ngoài để đóng
    $("#set-voice").onchange = (e) => TTS.setVoice(e.target.value);
    $("#set-rate").oninput = (e) => { const r = parseFloat(e.target.value); setRate(r); $("#rate-val").textContent = `${r.toFixed(1)}×`; };
    $("#set-font").onchange = (e) => { store.set(LS.font, e.target.value); applyPrefs(); };
    $("#set-theme").onchange = (e) => { store.set(LS.theme, e.target.value); applyPrefs(); };
    $("#set-wake").onchange = (e) => { store.set(LS.wake, e.target.checked); syncWakeLock(); };
    $("#set-natural").onchange = (e) => TTS.setNatural(e.target.checked);
    $("#btn-test-voice").onclick = () => startPlayback([{ id: "_test", title: "Nghe thử", text: "Xin chào. Đây là giọng đọc tin tức tiếng Việt của Tin Mới." }], 0);
  }

  function openNotify() { openSettings(); $("#notify-box").scrollIntoView({ block: "center" }); }

  /* ── Phím tắt ── */
  const stopAll = () => { closePodcast(); TTS.stop(); };
  const toggleAll = () => (pod.g ? toggleDigest(pod.g) : TTS.toggle());
  function initKeys() {
    document.addEventListener("keydown", (e) => {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
      if ($("#settings").open || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "/" && !typing) { e.preventDefault(); if (cur.name === "search") $("#search").focus(); else { byLink = true; location.hash = "#/tim"; } return; }
      if (typing) { if (e.key === "Escape") e.target.blur(); return; }
      const idle = TTS.state === "idle" && !pod.g;
      if (e.key === " " && !e.target.closest("button, a, summary")) {
        if (idle && !state.visible.length) return;
        e.preventDefault();
        if (idle) playFrom(0); else toggleAll();
      } else if (idle && cur.name === "article" && /^Arrow(Left|Right)$/.test(e.key)) stepArticle(e.key === "ArrowRight" ? 1 : -1);
      else if (idle) return;
      else if (e.key === "ArrowRight") pod.g ? jumpChapter(1) : TTS.next();
      else if (e.key === "ArrowLeft") pod.g ? jumpChapter(-1) : TTS.prev();
      else if (e.key === "Escape") stopAll();
    });
  }

  /* ── Khởi động ── */
  function init() {
    applyPrefs();
    matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", applyPrefs);
    initSettings();
    initPush();
    initPodcast();
    initKeys();
    initSwipe();
    if ("scrollRestoration" in history) history.scrollRestoration = "manual";
    document.addEventListener("click", (e) => {
      const a = e.target.closest('a[href^="#/"]');
      if (!a) return onAct(e);
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      if (a.getAttribute("href") === location.hash || (a.getAttribute("href") === "#/" && cur.name === "home")) { e.preventDefault(); window.scrollTo({ top: 0, behavior: "smooth" }); return; }
      byLink = true;
    });
    $(".skip").onclick = (e) => { e.preventDefault(); $("#view").focus(); };
    window.addEventListener("hashchange", route);

    $("#p-toggle").onclick = toggleAll;
    $("#p-next").onclick = () => (pod.g ? jumpChapter(1) : TTS.next());
    $("#p-prev").onclick = () => (pod.g ? jumpChapter(-1) : TTS.prev());
    $("#p-stop").onclick = stopAll;
    $("#p-open").onclick = () => {
      const c = TTS.current();
      const id = pod.g ? curChapter().list[curChapter().i]?.article_id : c && c.id.replace(/^dg:/, "");
      const to = id && state.byId.has(id) ? `#/tin/${encodeURIComponent(id)}` : pod.g || (c && c.id.startsWith("dg:")) ? "#/nghe" : null;
      if (to && to !== location.hash) { byLink = true; location.hash = to; }
    };
    const rates = [0.8, 1.0, 1.2, 1.4, 1.6, 1.8];
    $("#p-rate").onclick = () => setRate(rates.find((r) => r > TTS.rate + 0.05) || rates[0]);

    // cuộn xuống thì thu gọn đầu trang (chỉ còn hàng chuyên mục), cuộn lên thì hiện lại
    let lastY = 0;
    window.addEventListener("scroll", () => {
      const y = window.scrollY;
      if (Math.abs(y - lastY) > 8) { $("#top").classList.toggle("up", y > lastY && y > 120); lastY = y; }
      $("#to-top").hidden = y < 1200;
    }, { passive: true });
    ["touchmove", "wheel"].forEach((ev) => window.addEventListener(ev, () => { lastTouch = Date.now(); }, { passive: true }));
    $("#to-top").onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { syncWakeLock(); refresh(); refreshVoices(); GIA.tick(true); } });
    GIA.onChange = paintLive;
    setInterval(refreshVoices, 60 * 1000);

    loadLatest();
    if ("serviceWorker" in navigator) {
      // có bản giao diện mới (service worker mới tiếp quản) → tải lại 1 lần để dùng ngay
      const hadController = !!navigator.serviceWorker.controller;
      let reloaded = false;
      navigator.serviceWorker.addEventListener("controllerchange", () => {
        if (hadController && !reloaded && TTS.state === "idle" && !pod.g) { reloaded = true; location.reload(); }
      });
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }
  }

  init();
})();
