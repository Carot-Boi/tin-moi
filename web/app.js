/* Giao diện Tin Mới
 * - Tải data/latest.json (tin 3 ngày + bản tin + tình trạng nguồn), hoặc data/articles/<ngày>.json.
 * - Lọc chủ đề / theo dõi từ khoá / đã lưu, tìm kiếm, sắp xếp "nổi bật" (điểm + độ mới) hoặc mới nhất.
 * - Đọc tin bằng TTS (tts.js), giữ màn hình sáng khi đọc, phím tắt.
 * - Lưu cục bộ (localStorage): cài đặt, từ khoá theo dõi, tin đã lưu, tin đã xem, lần truy cập trước.
 */
(function () {
  const $ = (s, root = document) => root.querySelector(s);
  const TZ = "Asia/Ho_Chi_Minh";
  const PAGE = 30;
  const LS = {
    font: "tm.font", theme: "tm.theme", wake: "tm.wake", watch: "tm.watch",
    saved: "tm.saved", read: "tm.read", lastVisit: "tm.lastVisit",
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
    category: "all",       // all | <chủ đề> | _focus (xăng dầu) | _watch | _saved | _new
    sort: "hot",
    query: "",
    day: "",
    visible: [],
    shown: PAGE,
    watch: store.get(LS.watch, []),
    saved: store.get(LS.saved, {}),          // id → bài (để xem lại cả khi bài đã cũ)
    read: new Set(store.get(LS.read, [])),
    lastVisit: store.get(LS.lastVisit, null),
  };

  /* ── Tiện ích ── */
  function flag(cc) {
    if (!cc || cc.length !== 2) return "🌐";
    return String.fromCodePoint(...[...cc.toUpperCase()].map((c) => 0x1f1a5 + c.charCodeAt(0)));
  }
  function parts(iso) {
    const f = new Intl.DateTimeFormat("vi-VN", { timeZone: TZ, hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", hour12: false });
    const o = Object.fromEntries(f.formatToParts(new Date(iso)).map((p) => [p.type, p.value]));
    return o;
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
  function safeUrl(u) {
    try { const url = new URL(u); return /^https?:$/.test(url.protocol) ? url.href : "#"; } catch { return "#"; }
  }
  function norm(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d");
  }
  function nfcDeep(o) {
    if (typeof o === "string") return o.normalize("NFC");
    if (Array.isArray(o)) return o.map(nfcDeep);
    if (o && typeof o === "object") return Object.fromEntries(Object.entries(o).map(([k, v]) => [k, nfcDeep(v)]));
    return o;
  }
  function hotScore(a) {
    const ageH = (Date.now() - new Date(a.published_at).getTime()) / 3.6e6;
    return (a.importance || 5) + 0.4 * Math.min((a.related || []).length, 4) - ageH / 12;
  }
  function srcOf(id) { return (state.data?.sources || {})[id] || { name: id }; }

  let toastTimer;
  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 2500);
  }
  function showNotice(msg) { const n = $("#notice"); n.textContent = msg || ""; n.hidden = !msg; }

  function markRead(id) {
    if (state.read.has(id)) return;
    state.read.add(id);
    const arr = [...state.read];
    store.set(LS.read, arr.slice(-3000));
    document.querySelector(`.card[data-id="${id}"]`)?.classList.add("is-read");
  }

  function watchHit(a) {
    if (!state.watch.length) return null;
    const hay = norm(`${a.title_vi} ${a.summary_vi} ${(a.keywords || []).join(" ")} ${a.title_orig}`);
    return state.watch.find((k) => hay.includes(norm(k))) || null;
  }
  function isNew(a) { return state.lastVisit && a.fetched_at > state.lastVisit; }

  /* ── Tải dữ liệu ── */
  async function fetchJSON(path) {
    const r = await fetch(path, { cache: "no-cache" });
    if (!r.ok) throw new Error(`${path}: ${r.status}`);
    return nfcDeep(await r.json());
  }

  async function loadLatest() {
    try {
      state.data = await fetchJSON("data/latest.json");
    } catch {
      $("#list").innerHTML = '<p class="empty">Chưa tải được dữ liệu tin.<br>Kiểm tra kết nối mạng, hoặc hệ thống chưa chạy lần nào.</p>';
      $("#updated").textContent = "chưa có dữ liệu";
      return;
    }
    state.articles = state.data.articles || [];
    TTS.serverVoice = (state.data.tts || {}).voice || "";
    TTS.loadAudioIndex((state.data.tts || {}).server); // danh sách tin đã có giọng đọc sẵn
    renderHeader();
    renderDays();
    // mặc định mở bản tin sáng/tối mới nhất; báo cáo tuần mở từ nút trong mục ⛽ hoặc danh sách bên dưới
    renderDigest(Math.max(0, (state.data.digests || []).findIndex((g) => g.kind !== "weekly")));
    renderSystem();
    render();
    // ghi nhận lần truy cập sau vài giây (để các tin "Mới" còn hiển thị trong phiên này)
    setTimeout(() => store.set(LS.lastVisit, state.data.updated_at), 4000);
  }

  async function loadDay(day) {
    state.day = day;
    state.shown = PAGE;
    if (!day) {
      state.articles = state.data.articles || [];
    } else {
      try { state.articles = await fetchJSON(`data/articles/${day}.json`); } catch {
        toast(`Không tải được tin ngày ${day}`);
        state.articles = [];
      }
    }
    render();
  }

  /* ── Đầu trang ── */
  function renderHeader() {
    $("#today").textContent = new Date().toLocaleDateString("vi-VN", { timeZone: TZ, weekday: "long", day: "2-digit", month: "2-digit", year: "numeric" });
    const d = state.data;
    $("#updated").textContent = `Cập nhật ${fmtDateTime(d.updated_at)}`;
    const hours = (Date.now() - new Date(d.updated_at).getTime()) / 3.6e6;
    if (hours > 6) showNotice(`Đã ${Math.floor(hours)} giờ chưa có lần cập nhật mới. Hệ thống có thể đang gặp lỗi (xem Cài đặt → Tình trạng nguồn tin).`);
    const newCount = (d.articles || []).filter(isNew).length;
    const b = $("#btn-new");
    if (newCount) {
      b.textContent = `${newCount} tin mới`;
      b.hidden = false;
      b.onclick = () => { state.category = "_new"; state.sort = "new"; $("#sort").value = "new"; state.shown = PAGE; render(); };
    }
  }

  function renderDays() {
    const sel = $("#day");
    for (const day of state.data.days || []) {
      const o = document.createElement("option");
      o.value = day;
      o.textContent = fmtDay(day);
      sel.appendChild(o);
    }
  }

  /* ── Bản tin ── */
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

  // Mục lục bản tin: bấm một tin → podcast nhảy tới đoạn đó (không có podcast thì đọc bằng giọng máy từ tin đó)
  function playDigestAt(g, articleId) {
    const ch = ((g.audio || {}).chapters || []).find((c) => c.article_id === articleId);
    const audio = podAudio();
    if (ch && !$("#podcast").hidden) {
      TTS.stop();
      toast("Đang mở podcast…");
      seekablePodcast().then(() => {
        const go = () => { audio.currentTime = ch.start; audio.play().catch(() => {}); };
        if (audio.readyState >= 1) go(); else { audio.addEventListener("loadedmetadata", go, { once: true }); audio.load(); }
      });
      return;
    }
    const q = digestQueue(g);
    startPlayback(q, Math.max(0, q.findIndex((x) => x.id === `dg:${articleId}`)));
  }

  function renderDigest(idx = 0) {
    const list = state.data.digests || [];
    const box = $("#digest");
    if (!list.length) { box.hidden = true; return; }
    const g = list[idx];
    box.hidden = false;
    $("#digest-title").textContent = g.title;
    const focusItems = g.focus_items || [];
    const words = [g.intro, ...g.items.map((i) => i.text), ...focusItems.map((i) => i.text), g.outro].join(" ").split(/\s+/).length;
    const mins = g.audio ? Math.max(1, Math.round(g.audio.duration_s / 60)) : Math.max(1, Math.round(words / 150));
    const extra = focusItems.length ? ` + ${focusItems.length} tin ${(state.data.focus || {}).name || ""}`.trimEnd() : "";
    const weekly = g.kind === "weekly";
    $("#digest-kicker").textContent = weekly ? `📊 Báo cáo tuần ${(state.data.focus || {}).name || ""}`.trimEnd() : "🎧 Bản tin để nghe";
    $("#digest-meta").textContent = weekly
      ? `${g.items.length} phần, tổng hợp từ ${g.articles || "nhiều"} tin · ${g.audio ? "podcast" : "khoảng"} ${mins} phút`
      : `${g.items.length} tin nóng${extra} · ${g.audio ? "podcast" : "khoảng"} ${mins} phút · viết lúc ${fmtTime(g.created_at)}`;
    $("#digest-intro").textContent = g.intro;

    const chapters = Object.fromEntries(((g.audio || {}).chapters || []).map((c) => [c.article_id, c.start]));
    const toc = $("#digest-toc");
    toc.innerHTML = "";
    const tocItem = (it, label, cls) => {
      const li = document.createElement("li");
      if (cls) li.className = cls;
      const b = document.createElement("button");
      b.type = "button";
      b.className = "toc-btn";
      b.title = "Nghe từ tin này";
      const t = document.createElement("span");
      t.className = "toc-time";
      t.textContent = it.article_id in chapters ? fmtDur(chapters[it.article_id]) : "▶";
      const h = document.createElement("span");
      h.className = "toc-title";
      h.textContent = label;
      b.append(t, h);
      b.onclick = () => playDigestAt(g, it.article_id);
      li.appendChild(b);
      toc.appendChild(li);
    };
    g.items.forEach((it, k) => tocItem(it, `${k + 1}. ${it.headline}`));
    if (focusItems.length) {
      const head = document.createElement("li");
      head.className = "toc-section";
      head.textContent = `${(state.data.focus || {}).icon || ""} ${g.focus_title}`.trim();
      toc.appendChild(head);
      focusItems.forEach((it) => tocItem(it, it.headline, "toc-focus"));
    }

    const ol = $("#digest-items");
    ol.innerHTML = "";
    const fullItem = (it) => {
      const li = document.createElement("li");
      const h = document.createElement("strong");
      h.textContent = it.headline;
      const p = document.createElement("p");
      p.textContent = it.text;
      li.append(h, p);
      ol.appendChild(li);
    };
    g.items.forEach(fullItem);
    if (focusItems.length) {
      const sec = document.createElement("li");
      sec.className = "digest-section";
      sec.textContent = `${(state.data.focus || {}).icon || ""} ${g.focus_title}`.trim();
      ol.appendChild(sec);
      focusItems.forEach(fullItem);
    }
    $("#digest-outro").textContent = g.outro || "";
    renderPodcast(g);
    const others = $("#digest-others");
    others.innerHTML = "";
    list.forEach((x, k) => {
      if (k === idx) return;
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip";
      b.textContent = x.title;
      b.onclick = () => renderDigest(k);
      others.appendChild(b);
    });
  }

  /* Podcast MP3 (giọng neural) — có thì ưu tiên, không có thì đọc bằng giọng máy */
  const podAudio = () => $("#podcast-audio");
  function fmtDur(s) { return `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`; }

  function renderPodcast(g) {
    const audio = podAudio();
    const box = $("#podcast");
    const btn = $("#btn-digest-play");
    const useTTS = () => { audio.pause(); startPlayback(digestQueue(g), 0); };
    if (!g.audio) {
      box.hidden = true;
      if (!audio.paused) audio.pause();
      btn.textContent = "▶ Nghe bản tin";
      btn.onclick = useTTS;
      return;
    }
    box.hidden = false;
    if (audio.dataset.src !== g.audio.file) {
      audio.pause();
      audio.src = g.audio.file;
      audio.dataset.src = g.audio.file;
      audio.dataset.title = g.title;
    }
    const v = g.audio.voice || "";
    const voice = v.includes("NamMinh") ? "giọng nam Nam Minh" : v.includes("HoaiMy") ? "giọng nữ Hoài My" : v ? `giọng ${v}` : "giọng tự nhiên";
    $("#podcast-info").textContent = `🎙 Podcast ${fmtDur(g.audio.duration_s)} · ${voice}`;
    const dl = $("#podcast-dl");
    dl.href = g.audio.file;
    dl.setAttribute("download", `${g.id}.mp3`);
    $("#btn-digest-tts").onclick = useTTS;
    btn.onclick = () => { if (audio.paused) audio.play().catch(() => useTTS()); else audio.pause(); };
    syncPodcastButton();
  }

  // Cloudflare Pages không trả từng đoạn file (Range) nên trình duyệt không tua được file MP3 trên trang.
  // Tải trọn file podcast một lần (vài MB) rồi phát từ bộ nhớ: tua và nhảy theo mục lục đều được.
  const podBlobs = {};
  function seekablePodcast() {
    const audio = podAudio();
    const file = audio.dataset.src;
    if (!file) return Promise.resolve();
    if (!podBlobs[file]) {
      podBlobs[file] = fetch(file).then((r) => { if (!r.ok) throw new Error(r.status); return r.blob(); })
        .then((b) => URL.createObjectURL(b));
      podBlobs[file].catch(() => { delete podBlobs[file]; });
    }
    return podBlobs[file].then((url) => {
      if (audio.dataset.src !== file || audio.src === url) return;
      const t = audio.currentTime;
      const playing = !audio.paused;
      audio.src = url;
      audio.addEventListener("loadedmetadata", () => { audio.currentTime = t; if (playing) audio.play().catch(() => {}); }, { once: true });
    }).catch(() => {});
  }

  function syncPodcastButton() {
    const audio = podAudio();
    if ($("#podcast").hidden) return;
    $("#btn-digest-play").textContent = audio.paused ? "▶ Nghe podcast" : "⏸ Tạm dừng";
  }

  function initPodcast() {
    const audio = podAudio();
    audio.addEventListener("play", () => {
      TTS.stop(); // không đọc chồng hai giọng
      seekablePodcast(); // tải trọn file ở nền để tua được
      if ("mediaSession" in navigator) {
        try {
          navigator.mediaSession.metadata = new MediaMetadata({ title: audio.dataset.title || "Bản tin", artist: "Tin Mới", artwork: [{ src: "icons/icon-512.png", sizes: "512x512", type: "image/png" }] });
          navigator.mediaSession.setActionHandler("play", () => audio.play());
          navigator.mediaSession.setActionHandler("pause", () => audio.pause());
          navigator.mediaSession.setActionHandler("seekbackward", () => { audio.currentTime = Math.max(0, audio.currentTime - 15); });
          navigator.mediaSession.setActionHandler("seekforward", () => { audio.currentTime = Math.min(audio.duration || 1e9, audio.currentTime + 15); });
        } catch { /* không hỗ trợ */ }
      }
      syncPodcastButton();
    });
    audio.addEventListener("pause", syncPodcastButton);
    audio.addEventListener("ended", syncPodcastButton);
    audio.addEventListener("error", () => {
      // file MP3 chưa có / lỗi → ẩn trình phát, dùng giọng máy
      if (!audio.getAttribute("src")) return;
      $("#podcast").hidden = true;
      $("#btn-digest-play").textContent = "▶ Nghe bản tin";
      toast("Chưa tải được podcast, dùng giọng máy");
    });
  }

  /* ── Bộ lọc ── */
  function baseList() {
    if (state.category === "_saved") return Object.values(state.saved);
    return state.articles;
  }

  function applyFilters() {
    const q = norm(state.query.trim());
    let list = baseList();
    if (q) list = list.filter((a) => norm(`${a.title_vi} ${a.summary_vi} ${(a.keywords || []).join(" ")} ${a.title_orig} ${srcOf(a.source_id).name}`).includes(q));
    const base = list;
    if (state.category === "_focus") list = list.filter((a) => a.focus);
    else if (state.category === "_watch") list = list.filter(watchHit);
    else if (state.category === "_new") list = list.filter(isNew);
    else if (!state.category.startsWith("_") && state.category !== "all") list = list.filter((a) => a.category === state.category);
    list = [...list];
    if (state.sort === "hot") list.sort((a, b) => hotScore(b) - hotScore(a));
    else list.sort((a, b) => b.published_at.localeCompare(a.published_at));
    return { base, list };
  }

  function renderChips(base) {
    const cats = state.data.categories || {};
    const counts = {};
    base.forEach((a) => { counts[a.category] = (counts[a.category] || 0) + 1; });
    const chips = $("#chips");
    chips.innerHTML = "";
    const mk = (key, label, n, cls = "") => {
      const b = document.createElement("button");
      b.className = `chip ${cls}`;
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", String(state.category === key));
      b.textContent = label;
      if (n !== undefined) {
        const s = document.createElement("span");
        s.className = "n";
        s.textContent = n;
        b.appendChild(s);
      }
      b.onclick = () => { state.category = key; state.story = null; state.shown = PAGE; render(); window.scrollTo({ top: 0, behavior: "smooth" }); };
      chips.appendChild(b);
    };
    mk("all", "Tất cả", state.category === "_saved" ? undefined : state.articles.length);
    const focus = state.data.focus || {};
    if (focus.name) mk("_focus", `${focus.icon || "📌"} ${focus.name}`, state.articles.filter((a) => a.focus).length, "chip-focus");
    const nStories = (state.data.stories || []).length;
    if (nStories) mk("_stories", "🕒 Dòng thời gian", nStories, "chip-special");
    if (state.watch.length) mk("_watch", "⭐ Theo dõi", state.articles.filter(watchHit).length, "chip-special");
    const nNew = state.articles.filter(isNew).length;
    if (nNew) mk("_new", "🆕 Mới", nNew, "chip-special");
    const nSaved = Object.keys(state.saved).length;
    if (nSaved) mk("_saved", "🔖 Đã lưu", nSaved, "chip-special");
    Object.entries(cats).forEach(([k, label]) => { if (counts[k]) mk(k, label, counts[k]); });
  }

  /* ── Bảng giá xăng dầu (đầu mục ⛽) ── */
  const fmtNum = (n, d = 0) => Number(n).toLocaleString("vi-VN", { minimumFractionDigits: d, maximumFractionDigits: d });
  const fmtDM = (iso) => { const [y, m, d] = iso.slice(0, 10).split("-"); return `${d}/${m}`; };
  const WEEKDAY = ["Chủ nhật", "thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy"];
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function signed(n, d = 0) { return `${n > 0 ? "▲ +" : n < 0 ? "▼ −" : "■ "}${fmtNum(Math.abs(n), d)}`; }
  function trendCls(n) { return n > 0 ? "up" : n < 0 ? "down" : "flat"; }

  // Đường giá 30 ngày (một chuỗi, một trục), rê chuột/chạm để xem giá từng ngày
  function sparkline(c) {
    const pts = c.series || [];
    const box = el("div", "spark");
    if (pts.length < 2) return box;
    const W = 220, H = 52, P = 5;
    const vals = pts.map((p) => p[1]);
    const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
    const x = (i) => P + (i * (W - 2 * P)) / (pts.length - 1);
    const y = (v) => H - P - ((v - lo) * (H - 2 * P)) / span;
    const NS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `Giá ${c.name} ${pts.length} phiên gần nhất: thấp nhất ${fmtNum(lo, 2)}, cao nhất ${fmtNum(hi, 2)} USD/thùng`);
    const line = document.createElementNS(NS, "polyline");
    line.setAttribute("points", pts.map((p, i) => `${x(i).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" "));
    line.setAttribute("class", "spark-line");
    const guide = document.createElementNS(NS, "line");
    guide.setAttribute("class", "spark-guide");
    guide.setAttribute("y1", 0); guide.setAttribute("y2", H);
    const dot = document.createElementNS(NS, "circle");
    dot.setAttribute("class", "spark-dot");
    dot.setAttribute("r", 4);
    svg.append(guide, line, dot);
    const tip = el("div", "spark-tip muted small");
    const show = (i) => {
      const [d, v] = pts[i];
      dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(v));
      guide.setAttribute("x1", x(i)); guide.setAttribute("x2", x(i));
      guide.style.opacity = i === pts.length - 1 ? 0 : 1;
      tip.textContent = `${fmtDM(d)}: ${fmtNum(v, 2)} USD`;
    };
    const reset = () => { show(pts.length - 1); tip.textContent = `${pts.length} phiên · thấp ${fmtNum(lo, 2)} · cao ${fmtNum(hi, 2)}`; };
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

  function renderMarket() {
    const box = $("#market");
    const m = (state.data || {}).market || {};
    const show = state.category === "_focus" && !state.query && !state.day && (m.crude || m.retail || m.fx);
    box.hidden = !show;
    if (!show) return;
    box.innerHTML = "";
    const head = el("div", "market-head");
    head.append(el("h2", "market-title", "⛽ Bảng giá xăng dầu"));
    if (m.next_cycle) {
      const d = new Date(`${m.next_cycle}T12:00:00+07:00`);
      head.append(el("span", "market-next", `Kỳ điều hành tới: ${WEEKDAY[d.getUTCDay()]} ${fmtDM(m.next_cycle)} (dự kiến)`));
    }
    box.append(head);

    const r = m.retail;
    if (r && r.items && r.items.length) {
      const sec = el("div", "market-retail");
      sec.append(el("div", "market-sub", `Giá bán lẻ trong nước · áp dụng từ ${fmtTime(r.effective)} ${fmtDM(r.effective)}`));
      const table = el("table", "retail-table");
      const thead = el("thead");
      const hr = el("tr");
      ["Mặt hàng", "Giá (đồng)", "So với kỳ trước"].forEach((h) => hr.append(el("th", "", h)));
      thead.append(hr);
      const tb = el("tbody");
      r.items.forEach((it) => {
        const tr = el("tr");
        tr.append(el("td", "", it.name), el("td", "num", fmtNum(it.price)), el("td", `num ${trendCls(it.change)}`, signed(it.change)));
        tb.append(tr);
      });
      table.append(thead, tb);
      sec.append(table);
      const src = el("p", "muted small market-src");
      src.append(`Theo `);
      const a = el("a", "", r.source);
      a.href = safeUrl(r.url); a.target = "_blank"; a.rel = "noopener noreferrer";
      src.append(a, " (Claude đọc từ bài báo; giá tối đa vùng 1, nên đối chiếu thông báo chính thức)");
      sec.append(src);
      box.append(sec);
    } else {
      box.append(el("p", "muted small", "Chưa có giá bán lẻ: sẽ tự cập nhật khi có bài báo về kỳ điều hành giá tiếp theo."));
    }

    const grid = el("div", "market-grid");
    ["brent", "wti"].forEach((k) => {
      const c = (m.crude || {})[k];
      if (!c) return;
      const card = el("div", "crude");
      const top = el("div", "crude-top");
      top.append(el("span", "crude-name", `Dầu ${c.name}`), el("span", "crude-date muted small", `giá ngày ${fmtDM(c.date)}`));
      const val = el("div", "crude-val");
      val.append(el("b", "", fmtNum(c.value, 2)), el("span", "muted small", " USD/thùng"));
      const chg = el("div", "crude-chg small");
      chg.append(el("span", trendCls(c.change), `${signed(c.change, 2)} (${fmtNum(c.change_pct, 1)}%)`));
      if (c.week_change_pct !== null && c.week_change_pct !== undefined) chg.append(el("span", "muted", ` · 7 ngày ${c.week_change_pct > 0 ? "+" : ""}${fmtNum(c.week_change_pct, 1)}%`));
      card.append(top, val, chg, sparkline(c));
      grid.append(card);
    });
    if (m.fx) {
      const card = el("div", "crude fx");
      const top = el("div", "crude-top");
      top.append(el("span", "crude-name", "Tỷ giá USD"), el("span", "crude-date muted small", "Vietcombank"));
      const val = el("div", "crude-val");
      val.append(el("b", "", fmtNum(m.fx.sell)), el("span", "muted small", " đồng (bán ra)"));
      card.append(top, val, el("div", "muted small", `Mua chuyển khoản ${fmtNum(m.fx.transfer)} · tiền mặt ${fmtNum(m.fx.buy)}`));
      grid.append(card);
    }
    box.append(grid);

    const weeklyIdx = (state.data.digests || []).findIndex((g) => g.kind === "weekly");
    const foot = el("div", "market-foot");
    if (weeklyIdx >= 0) {
      const b = el("button", "secondary-btn", `📊 ${state.data.digests[weeklyIdx].title}`);
      b.type = "button";
      b.onclick = () => { renderDigest(weeklyIdx); $("#digest").scrollIntoView({ behavior: "smooth" }); };
      foot.append(b);
    }
    foot.append(el("span", "muted small", "Giá dầu thô: FRED/EIA (giá giao ngay, chậm 1–3 ngày). Báo cáo tuần xăng dầu có vào tối Chủ nhật."));
    box.append(foot);
  }

  /* ── Dòng thời gian sự kiện kéo dài ── */
  let storiesFull = null;
  async function loadStories() {
    if (!storiesFull) {
      try { storiesFull = await fetchJSON("data/stories.json"); } catch { storiesFull = []; }
    }
    return storiesFull;
  }
  function openStory(id) {
    state.category = "_stories";
    state.story = id;
    state.shown = PAGE;
    render();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  async function renderStories() {
    const container = $("#list");
    const list = (state.data.stories || []);
    $("#btn-more").hidden = true;
    $("#btn-play-all").disabled = true;
    container.innerHTML = "";
    if (!state.story) {
      $("#count").textContent = `${list.length} dòng sự kiện`;
      if (!list.length) { container.innerHTML = '<p class="empty">Chưa có sự kiện kéo dài nào (cần ít nhất 3 tin trong 2 ngày).</p>'; return; }
      container.append(el("p", "muted small story-intro", "Các sự kiện diễn biến nhiều ngày, gom theo thời gian. Bấm để xem từ đầu đến nay."));
      list.forEach((s) => {
        const b = el("button", "story-card");
        b.type = "button";
        b.append(el("span", "story-name", `${s.focus && state.data.focus ? `${state.data.focus.icon} ` : ""}${s.name}`),
          el("span", "muted small", `${s.count} tin · mới nhất ${timeAgo(s.last)}`));
        b.onclick = () => openStory(s.id);
        container.append(b);
      });
      return;
    }
    const full = (await loadStories()).find((s) => s.id === state.story);
    if (state.category !== "_stories") return; // người dùng đã chuyển mục khi đang tải
    container.innerHTML = "";
    const back = el("button", "linklike story-back", "← Tất cả dòng sự kiện");
    back.type = "button";
    back.onclick = () => { state.story = null; render(); };
    container.append(back);
    if (!full) { container.append(el("p", "empty", "Không tải được dòng thời gian này.")); return; }
    $("#count").textContent = `${full.count} tin`;
    container.append(el("h2", "story-title", full.name),
      el("p", "muted small", `${full.count} tin trong ${full.days} ngày · từ ${fmtDay(full.first.slice(0, 10))} đến ${fmtDateTime(full.last)}`));
    const ol = el("ol", "tl");
    let lastDay = "";
    [...full.items].reverse().forEach((a) => {
      const day = new Date(a.published_at).toLocaleDateString("vi-VN", { timeZone: TZ, weekday: "long", day: "2-digit", month: "2-digit" });
      if (day !== lastDay) { ol.append(el("li", "tl-day", day)); lastDay = day; }
      const li = el("li", "tl-item");
      const meta = el("div", "tl-meta muted small", `${fmtTime(a.published_at)} · ${flag(srcOf(a.source_id).country)} ${srcOf(a.source_id).name}`);
      const t = el("a", "tl-title", a.title_vi);
      t.href = safeUrl(a.url); t.target = "_blank"; t.rel = "noopener noreferrer";
      li.append(meta, t, el("p", "tl-sum", a.summary_vi));
      ol.append(li);
    });
    container.append(ol);
  }

  /* ── Danh sách ── */
  function render() {
    if (!state.data) return;
    let { base, list } = applyFilters();
    const isSpecial = state.category.startsWith("_");
    if (!isSpecial && state.category !== "all" && !base.some((a) => a.category === state.category)) {
      state.category = "all";
      ({ base, list } = applyFilters());
    }
    renderChips(state.category === "_saved" ? base : applyFiltersBaseForChips());
    renderMarket();
    document.body.classList.toggle("view-stories", state.category === "_stories");
    if (state.category === "_stories") { state.visible = []; renderStories(); return; }
    state.visible = list;

    const container = $("#list");
    container.innerHTML = "";
    $("#count").textContent = `${list.length} tin`;
    $("#btn-play-all").disabled = !list.length;
    if (!list.length) {
      const msg = {
        _saved: "Chưa lưu tin nào. Bấm 🔖 trên thẻ tin để lưu.",
        _watch: "Chưa có tin nào khớp từ khoá theo dõi.",
        _new: "Không có tin mới từ lần trước.",
        _focus: "Chưa có tin thuộc mục này trong 3 ngày gần nhất.",
      }[state.category] || "Không có tin phù hợp.";
      container.innerHTML = `<p class="empty">${msg}</p>`;
      $("#btn-more").hidden = true;
      return;
    }
    const frag = document.createDocumentFragment();
    list.slice(0, state.shown).forEach((a, i) => frag.appendChild(cardNode(a, i)));
    container.appendChild(frag);
    const more = $("#btn-more");
    more.hidden = list.length <= state.shown;
    more.textContent = `Xem thêm (${list.length - state.shown} tin)`;
    highlightReading();
  }

  function applyFiltersBaseForChips() {
    // số đếm trên các chip chủ đề dựa trên danh sách sau tìm kiếm
    const q = norm(state.query.trim());
    if (!q) return state.articles;
    return state.articles.filter((a) => norm(`${a.title_vi} ${a.summary_vi} ${(a.keywords || []).join(" ")} ${a.title_orig}`).includes(q));
  }

  function cardNode(a, i) {
    const cats = state.data.categories || {};
    const src = srcOf(a.source_id);
    const node = $("#tpl-card").content.firstElementChild.cloneNode(true);
    node.dataset.id = a.id;
    if (i === 0 && state.sort === "hot" && state.category === "all" && !state.query) node.classList.add("lead");
    if (state.read.has(a.id)) node.classList.add("is-read");
    $(".flag", node).textContent = flag(src.country);
    $(".source", node).textContent = src.name;
    $(".label", node).textContent = src.label || "";
    const t = $(".time", node);
    t.dateTime = a.published_at;
    t.textContent = timeAgo(a.published_at);
    t.title = fmtDateTime(a.published_at);
    if (isNew(a)) $(".tag-new", node).hidden = false;
    const hit = watchHit(a);
    if (hit) { const w = $(".tag-watch", node); w.hidden = false; w.textContent = `⭐ ${hit}`; node.classList.add("watched"); }
    if (a.importance >= 8) $(".tag-hot", node).hidden = false;
    if (a.focus && state.data.focus) {
      const t = $(".tag-focus", node);
      t.hidden = false;
      t.textContent = `${state.data.focus.icon || ""} ${state.data.focus.name}`.trim();
    }
    $(".title", node).textContent = a.title_vi;
    if (src.lang && src.lang !== "vi" && a.title_orig) $(".orig", node).textContent = a.title_orig;
    $(".summary", node).textContent = a.summary_vi;
    if (a.related && a.related.length) {
      const box = $(".related-links", node);
      a.related.forEach((r, k) => {
        if (k) box.append(" · ");
        const link = document.createElement("a");
        const rs = srcOf(r.source_id);
        link.textContent = `${flag(rs.country)} ${rs.name}`;
        link.href = safeUrl(r.url);
        link.title = r.title_orig || "";
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        box.appendChild(link);
      });
      $(".related", node).hidden = false;
    }
    if (a.perspectives) {
      $(".persp", node).hidden = false;
      $(".persp-text", node).textContent = a.perspectives;
    }
    const story = a.story && (state.data.stories || []).find((s) => s.name === a.story || s.id === a.story.toLowerCase().replace(/[–—]/g, "-").split(/\s+/).join(" "));
    if (story) {
      const p = $(".story-tag", node);
      p.hidden = false;
      const b = $(".story-btn", p);
      b.textContent = `🕒 ${story.name} · ${story.count} tin`;
      b.onclick = () => openStory(story.id);
    }
    $(".cat", node).textContent = cats[a.category] || a.category;
    $(".kw", node).textContent = (a.keywords || []).slice(0, 3).join(" · ");
    const orig = $(".btn-orig", node);
    orig.href = safeUrl(a.url);
    orig.addEventListener("click", () => markRead(a.id));
    $(".btn-listen", node).onclick = () => playFrom(i);
    const save = $(".btn-save", node);
    const syncSave = () => {
      const on = !!state.saved[a.id];
      save.setAttribute("aria-pressed", String(on));
      save.title = on ? "Bỏ lưu" : "Lưu tin";
    };
    syncSave();
    save.onclick = () => {
      if (state.saved[a.id]) { delete state.saved[a.id]; toast("Đã bỏ lưu"); } else { state.saved[a.id] = a; toast("Đã lưu tin 🔖"); }
      store.set(LS.saved, state.saved);
      syncSave();
      if (state.category === "_saved") render(); else renderChips(applyFiltersBaseForChips());
    };
    $(".btn-share", node).onclick = () => share(a);
    return node;
  }

  async function share(a) {
    const url = safeUrl(a.url);
    const text = `${a.title_vi}\n\n${a.summary_vi}`;
    if (navigator.share) {
      try { await navigator.share({ title: a.title_vi, text, url }); } catch { /* người dùng huỷ */ }
      return;
    }
    try {
      await navigator.clipboard.writeText(`${a.title_vi}\n${a.summary_vi}\n${url}`);
      toast("Đã chép tin vào bộ nhớ tạm");
    } catch { toast("Không chia sẻ được trên trình duyệt này"); }
  }

  /* ── Đọc tin ── */
  // "lúc 7 giờ 5 ngày 9 tháng 12" theo giờ Việt Nam (đọc lên cho rõ tin đăng khi nào)
  function spokenTime(iso) {
    if (!iso) return "";
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
      timeZone: "Asia/Ho_Chi_Minh", hour: "numeric", minute: "numeric", day: "numeric", month: "numeric", hourCycle: "h23",
    }).formatToParts(new Date(iso)).map((x) => [x.type, x.value]));
    return `lúc ${+p.hour} giờ ${+p.minute ? +p.minute + " " : ""}ngày ${+p.day} tháng ${+p.month}`;
  }

  function speechItem(a) {
    const src = srcOf(a.source_id);
    const others = (a.related || []).map((r) => srcOf(r.source_id).name).filter(Boolean);
    const also = others.length ? ` Cùng đưa tin: ${others.join(", ")}.` : "";
    const when = spokenTime(a.published_at);
    return { id: a.id, title: a.title_vi, text: `Tin từ ${src.name}${when ? `, đăng ${when}` : ""}. ${a.title_vi}. ${a.summary_vi}${also}` };
  }

  function startPlayback(queue, start) {
    if (!podAudio().paused) podAudio().pause();
    if (!TTS.available) return toast("Trình duyệt này không hỗ trợ đọc văn bản");
    const natural = TTS.server && TTS.natural;
    if (!TTS.voice && !natural) toast("Máy chưa có giọng tiếng Việt — xem hướng dẫn trong Cài đặt ⚙");
    TTS.playList(queue, start);
  }

  function playFrom(i) { startPlayback(state.visible.map(speechItem), i); }

  function highlightReading() {
    const cur = TTS.current();
    document.querySelectorAll(".card.reading").forEach((c) => c.classList.remove("reading"));
    if (cur && TTS.state !== "idle") document.querySelector(`.card[data-id="${cur.id}"]`)?.classList.add("reading");
  }

  /* Giữ màn hình sáng khi đang đọc (đa số điện thoại dừng đọc khi tắt màn hình) */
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

  function syncMediaSession(cur) {
    if (!("mediaSession" in navigator)) return;
    try {
      if (cur) navigator.mediaSession.metadata = new MediaMetadata({ title: cur.title, artist: "Tin Mới", artwork: [{ src: "icons/icon-512.png", sizes: "512x512", type: "image/png" }] });
      navigator.mediaSession.playbackState = TTS.state === "playing" ? "playing" : TTS.state === "paused" ? "paused" : "none";
    } catch { /* không hỗ trợ */ }
  }

  let lastScrolled = null;
  TTS.onChange((t) => {
    const cur = t.current();
    $("#player").hidden = t.state === "idle" || !cur;
    document.body.classList.toggle("has-player", t.state !== "idle" && !!cur);
    if (cur) {
      $("#player-title").textContent = cur.title;
      $("#player-pos").textContent = `${t.idx + 1}/${t.queue.length}`;
      $("#player-state").textContent = t.loading ? "Đang tải giọng…" : t.mode === "audio" ? `🎙 ${t.serverVoice || "Giọng tự nhiên"}` : "Đang đọc";
      if (lastScrolled !== cur.id) {
        lastScrolled = cur.id;
        const el = document.querySelector(`.card[data-id="${cur.id}"]`);
        if (el) { el.scrollIntoView({ behavior: "smooth", block: "center" }); markRead(cur.id); }
      }
    }
    $("#p-toggle").textContent = t.state === "paused" ? "▶" : "⏸";
    $("#p-toggle").setAttribute("aria-label", t.state === "paused" ? "Tiếp tục" : "Tạm dừng");
    $("#p-rate").textContent = `${t.rate.toFixed(1)}×`;
    highlightReading();
    fillVoices();
    syncWakeLock();
    syncMediaSession(cur);
  });
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") syncWakeLock(); });

  /* ── Cài đặt ── */
  function applyPrefs() {
    document.documentElement.dataset.font = store.get(LS.font, "m");
    document.documentElement.dataset.theme = store.get(LS.theme, "auto");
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
    hint.textContent = "Mẹo: mở trang bằng trình duyệt Microsoft Edge để có giọng Hoài My tự nhiên (giống podcast) cho mọi tin.";
    TTS.voices.forEach((v) => {
      const o = document.createElement("option");
      o.value = v.voiceURI;
      o.textContent = `${v.name}${v.localService ? "" : " (online)"}`;
      if (TTS.voice && v.voiceURI === TTS.voice.voiceURI) o.selected = true;
      sel.appendChild(o);
    });
  }

  function renderWatchList() {
    const box = $("#kw-list");
    box.innerHTML = "";
    if (!state.watch.length) { box.innerHTML = '<span class="muted small">Chưa có từ khoá.</span>'; return; }
    state.watch.forEach((k) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip kw-chip";
      b.textContent = `${k} ✕`;
      b.title = "Bỏ theo dõi";
      b.onclick = () => { state.watch = state.watch.filter((x) => x !== k); store.set(LS.watch, state.watch); renderWatchList(); render(); };
      box.appendChild(b);
    });
  }

  function addWatch() {
    const inp = $("#kw-input");
    const vals = inp.value.split(",").map((s) => s.trim()).filter(Boolean);
    vals.forEach((v) => { if (!state.watch.some((x) => norm(x) === norm(v))) state.watch.push(v); });
    store.set(LS.watch, state.watch);
    inp.value = "";
    renderWatchList();
    render();
  }

  function renderSystem() {
    const d = state.data;
    const r = d.run || {};
    const errs = Object.entries(d.source_status || {}).filter(([, v]) => v.error);
    $("#run-info").textContent =
      `Lần chạy gần nhất: ${fmtDateTime(d.updated_at)} · lấy ${r.fetched ?? "?"} tin, mới ${r.new ?? "?"}, ` +
      `tóm tắt ${r.summarized ?? "?"} · ${r.duration_s ?? "?"} giây · AI: ${r.provider ?? "?"}` +
      (errs.length ? ` · ${errs.length} nguồn lỗi` : " · mọi nguồn hoạt động");
    const ul = $("#source-list");
    ul.innerHTML = "";
    Object.entries(d.sources || {}).forEach(([id, s]) => {
      const st = (d.source_status || {})[id];
      const li = document.createElement("li");
      li.className = st?.error ? "bad" : "";
      li.textContent = `${flag(s.country)} ${s.name}`;
      const sp = document.createElement("span");
      sp.textContent = st ? (st.error ? `lỗi: ${st.error}` : `${st.count} tin`) : "–";
      li.appendChild(sp);
      ul.appendChild(li);
    });
  }

  function initSettings() {
    const dlg = $("#settings");
    $("#btn-settings").onclick = () => {
      fillVoices();
      $("#set-rate").value = TTS.rate;
      $("#rate-val").textContent = `${TTS.rate.toFixed(1)}×`;
      $("#set-font").value = store.get(LS.font, "m");
      $("#set-theme").value = store.get(LS.theme, "auto");
      $("#set-wake").checked = store.get(LS.wake, true);
      $("#natural-row").hidden = !TTS.server;
      $("#set-natural").checked = TTS.natural;
      $("#natural-name").textContent = TTS.serverVoice || "giọng tự nhiên";
      renderWatchList();
      dlg.showModal();
    };
    $("#set-voice").onchange = (e) => TTS.setVoice(e.target.value);
    $("#set-rate").oninput = (e) => {
      const r = parseFloat(e.target.value);
      TTS.setRate(r);
      $("#rate-val").textContent = `${r.toFixed(1)}×`;
      $("#p-rate").textContent = `${r.toFixed(1)}×`;
    };
    $("#set-font").onchange = (e) => { store.set(LS.font, e.target.value); applyPrefs(); };
    $("#set-theme").onchange = (e) => { store.set(LS.theme, e.target.value); applyPrefs(); };
    $("#set-wake").onchange = (e) => { store.set(LS.wake, e.target.checked); syncWakeLock(); };
    $("#set-natural").onchange = (e) => TTS.setNatural(e.target.checked);
    $("#kw-add").onclick = addWatch;
    $("#kw-input").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); addWatch(); } });
    $("#btn-test-voice").onclick = () => TTS.playList([{ id: "_test", title: "Nghe thử", text: "Xin chào. Đây là giọng đọc tin tức tiếng Việt của Tin Mới." }]);
  }

  /* ── Phím tắt ── */
  function initKeys() {
    document.addEventListener("keydown", (e) => {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
      if ($("#settings").open) return;
      if (e.key === "/" && !typing) { e.preventDefault(); $("#search").focus(); return; }
      if (typing) { if (e.key === "Escape") e.target.blur(); return; }
      if (e.key === " ") {
        e.preventDefault();
        if (TTS.state === "idle") playFrom(0); else TTS.toggle();
      } else if (e.key === "ArrowRight" && TTS.state !== "idle") { TTS.next(); }
      else if (e.key === "ArrowLeft" && TTS.state !== "idle") { TTS.prev(); }
      else if (e.key === "Escape") { TTS.stop(); }
    });
  }

  /* ── Khởi động ── */
  function init() {
    applyPrefs();
    initSettings();
    initPodcast();
    initKeys();
    $("#sort").onchange = (e) => { state.sort = e.target.value; state.shown = PAGE; render(); };
    $("#day").onchange = (e) => loadDay(e.target.value);
    let timer;
    $("#search").oninput = (e) => { clearTimeout(timer); timer = setTimeout(() => { state.query = e.target.value; state.shown = PAGE; render(); }, 200); };
    $("#btn-play-all").onclick = () => playFrom(0);
    $("#btn-more").onclick = () => { state.shown += PAGE; render(); };
    $("#p-toggle").onclick = () => TTS.toggle();
    $("#p-next").onclick = () => TTS.next();
    $("#p-prev").onclick = () => TTS.prev();
    $("#p-stop").onclick = () => TTS.stop();
    const rates = [0.8, 1.0, 1.2, 1.4, 1.6, 1.8];
    $("#p-rate").onclick = () => {
      const next = rates.find((r) => r > TTS.rate + 0.05) || rates[0];
      TTS.setRate(next);
      $("#p-rate").textContent = `${next.toFixed(1)}×`;
      toast(`Tốc độ đọc ${next.toFixed(1)}× (áp dụng từ câu sau)`);
    };
    const toTop = $("#to-top");
    window.addEventListener("scroll", () => { toTop.hidden = window.scrollY < 900; }, { passive: true });
    toTop.onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });
    document.addEventListener("visibilitychange", () => {
      // quay lại app sau thời gian dài → tải tin mới
      if (document.visibilityState === "visible" && state.data && !state.day && TTS.state === "idle" &&
          Date.now() - new Date(state.data.updated_at).getTime() > 30 * 60 * 1000) {
        location.reload();
      }
    });
    if ("mediaSession" in navigator) {
      try {
        navigator.mediaSession.setActionHandler("play", () => TTS.resume());
        navigator.mediaSession.setActionHandler("pause", () => TTS.pause());
        navigator.mediaSession.setActionHandler("nexttrack", () => TTS.next());
        navigator.mediaSession.setActionHandler("previoustrack", () => TTS.prev());
      } catch { /* không hỗ trợ */ }
    }
    loadLatest();
    if ("serviceWorker" in navigator) {
      // có bản giao diện mới (service worker mới tiếp quản) → tải lại 1 lần để dùng ngay
      const hadController = !!navigator.serviceWorker.controller;
      let reloaded = false;
      navigator.serviceWorker.addEventListener("controllerchange", () => {
        if (hadController && !reloaded && TTS.state === "idle") { reloaded = true; location.reload(); }
      });
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }
  }

  init();
})();
