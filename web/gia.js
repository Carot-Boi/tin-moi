/* Giá trực tiếp, trình duyệt hỏi thẳng dữ liệu công khai của các sàn (không cần khoá, không qua máy chủ của mình):
 * - Dầu Brent (BZ), WTI (CL), vàng thế giới (XAU): hợp đồng vĩnh cửu tính bằng USDT, chạy 24/7.
 * - Tiền số: giá giao ngay cặp USDT (Coinbase: USD).
 * - Vàng trong nước: bảng giá của SJC và PNJ.
 * app.js đặt [data-q="BZ"] (giá của sàn đầu tiên còn trả lời) hoặc [data-q="BZ@okx"] (đúng sàn đó) vào trang; vòng lặp chỉ hỏi
 * những mã đang có trên trang, và chỉ khi trang đang mở trước mắt.
 */
(function () {
  const PERP = ["BZ", "CL", "XAU"];
  const EVERY = 5000, EVERY_CMP = 15000, FRESH = 45000;
  const num = (x) => { const n = parseFloat(x); return Number.isFinite(n) && n > 0 ? n : null; };
  const quote = (last, open) => { last = num(last); open = num(open); return last && { last, pct: open ? ((last - open) / open) * 100 : null }; };
  async function get(url) {
    const r = await fetch(url, { signal: AbortSignal.timeout(4000) });
    if (!r.ok) throw new Error(`${url}: ${r.status}`);
    return r.json();
  }
  // hỏi từng mã, mã nào lỗi thì bỏ mã đó
  async function each(keys, one) {
    const out = {};
    await Promise.all(keys.map(async (k) => { try { const q = await one(k); if (q) out[k] = q; } catch { /* sàn không có mã này hoặc đang lỗi */ } }));
    return out;
  }

  const EX = {
    binance: { name: "Binance", async load(keys) {
      const spot = keys.filter((k) => !PERP.includes(k));
      const [perp, coins] = await Promise.all([
        each(keys.filter((k) => PERP.includes(k)), async (k) => { const d = await get(`https://fapi.binance.com/fapi/v1/ticker/24hr?symbol=${k}USDT`); return quote(d.lastPrice, d.openPrice); }),
        spot.length ? get(`https://data-api.binance.vision/api/v3/ticker/24hr?type=MINI&symbols=${encodeURIComponent(JSON.stringify(spot.map((k) => `${k}USDT`)))}`).catch(() => []) : [],
      ]);
      coins.forEach((d) => { const q = quote(d.lastPrice, d.openPrice); if (q) perp[d.symbol.replace(/USDT$/, "")] = q; });
      return perp;
    } },
    okx: { name: "OKX", load: (keys) => each(keys, async (k) => {
      const d = (await get(`https://www.okx.com/api/v5/market/ticker?instId=${k}-USDT${PERP.includes(k) ? "-SWAP" : ""}`)).data[0];
      return quote(d.last, d.open24h);
    }) },
    bybit: { name: "Bybit", load: (keys) => each(keys, async (k) => {
      const d = (await get(`https://api.bybit.com/v5/market/tickers?category=${PERP.includes(k) ? "linear" : "spot"}&symbol=${k}USDT`)).result.list[0];
      return quote(d.lastPrice, d.prevPrice24h);
    }) },
    coinbase: { name: "Coinbase", load: (keys) => each(keys.filter((k) => !PERP.includes(k)), async (k) => {
      const d = await get(`https://api.exchange.coinbase.com/products/${k}-USD/stats`);
      return quote(d.last, d.open);
    }) },
  };
  const BACKUP = ["binance", "okx", "bybit"];

  const GIA = {
    EX,
    COINS: { BTC: "Bitcoin", ETH: "Ethereum", BNB: "BNB", XRP: "XRP", SOL: "Solana", TRX: "TRON", DOGE: "Dogecoin", ADA: "Cardano", LINK: "Chainlink", XLM: "Stellar", LTC: "Litecoin", AVAX: "Avalanche" },
    quotes: {},          // sàn → mã → { last, pct, at }
    asked: new Set(),    // các mã đã hỏi xong ít nhất một lần (chưa hỏi thì đừng báo mất kết nối)
    onChange: null,

    // "BZ" → giá mới nhất của sàn đầu tiên còn sống; "BZ@okx" → đúng sàn đó
    find(q) {
      const [k, ex] = q.split("@");
      if (ex) return (this.quotes[ex] || {})[k] || null;
      const all = BACKUP.map((e) => (this.quotes[e] || {})[k] && { ...this.quotes[e][k], ex: e }).filter(Boolean);
      return all.find((x) => Date.now() - x.at < FRESH) || all.sort((a, b) => b.at - a.at)[0] || null;
    },
    fresh(q) { const x = this.find(q); return !!x && Date.now() - x.at < FRESH; },

    async pull(ex, keys) {
      if (!keys.length) return {};
      let got = {};
      try { got = await EX[ex].load(keys); } catch { /* cả sàn không trả lời */ }
      const at = Date.now(), box = (this.quotes[ex] ||= {});
      Object.entries(got).forEach(([k, v]) => { box[k] = { ...v, at }; });
      if (Object.keys(got).length) this.onChange?.(); // sàn nào trả lời trước thì hiện trước
      return got;
    },

    busy: false, again: false, lastCmp: 0, timer: 0,
    async tick(force) {
      const want = [...new Set([...document.querySelectorAll("[data-q]")].map((e) => e.dataset.q))];
      if (!want.length || document.visibilityState !== "visible") return;
      if (this.busy) { this.again ||= !!force; return; } // vừa mở thêm bảng khi đang hỏi dở: hỏi xong thì hỏi tiếp ngay
      const now = Date.now();
      this.busy = true;
      try {
        let done = want.filter((q) => !q.includes("@"));
        const main = want.filter((q) => !q.includes("@"));
        const cmp = {};
        if (force || now - this.lastCmp >= EVERY_CMP) {
          want.filter((q) => q.includes("@")).forEach((q) => { const [k, ex] = q.split("@"); (cmp[ex] ||= []).push(k); });
          if (Object.keys(cmp).length) this.lastCmp = now;
          done = want;
        }
        const keys = [...new Set([...main, ...(cmp.binance || [])])];
        delete cmp.binance;
        await Promise.all([
          (async () => {   // Binance trước; mã nào không có thì hỏi sàn dự phòng
            let miss = keys;
            for (const ex of BACKUP) {
              const got = await this.pull(ex, miss);
              miss = main.filter((k) => miss.includes(k) && !got[k]);
              if (!miss.length) break;
            }
          })(),
          ...Object.entries(cmp).map(([ex, ks]) => this.pull(ex, ks)),
        ]);
        done.forEach((q) => this.asked.add(q));
      } finally { this.busy = false; }
      this.onChange?.();
      if (this.again) { this.again = false; this.tick(true); }
    },
    start() {
      if (!this.timer) this.timer = setInterval(() => this.tick(), EVERY);
      this.tick(true);
    },

    // Giá đóng cửa từng giờ trong 7 ngày: [[mốc thời gian, giá], …]
    async candles(k) {
      const perp = PERP.includes(k);
      try {
        const host = perp ? "https://fapi.binance.com/fapi/v1" : "https://data-api.binance.vision/api/v3";
        return (await get(`${host}/klines?symbol=${k}USDT&interval=1h&limit=168`)).map((c) => [c[0], +c[4]]);
      } catch {
        return (await get(`https://www.okx.com/api/v5/market/candles?instId=${k}-USDT${perp ? "-SWAP" : ""}&bar=1H&limit=168`)).data.map((c) => [+c[0], +c[4]]).reverse();
      }
    },

    // Bảng giá vàng trong nước, cùng dạng với market.gold do pipeline/market.py ghi (đồng/lượng)
    async gold() {
      const ok = (rows) => rows.filter((x) => x.buy >= 2e7 && x.sell >= x.buy && x.sell <= 1e9);
      const out = {};
      await Promise.all([
        get("https://sjc.com.vn/GoldPrice/Services/PriceService.ashx").then((d) => {
          const hcm = d.data.filter((r) => r.BranchName === "Hồ Chí Minh");
          const items = ok([["Vàng miếng SJC", /^Vàng SJC 1L/], ["Vàng nhẫn SJC 99,99%", /^Vàng nhẫn SJC 99,99% 1 chỉ/]].flatMap(([name, re]) => {
            const r = hcm.find((x) => re.test(x.TypeName));
            return r ? [{ name, buy: +r.BuyValue, sell: +r.SellValue }] : [];
          }));
          if (items.length) out.sjc = { as_of: d.latestDate, items };
        }).catch(() => {}),
        get("https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price?zone=00").then((d) => {
          const items = ok([["Vàng miếng SJC tại PNJ", "SJC"], ["Vàng nhẫn PNJ 999.9", "N24K"]].flatMap(([name, code]) => {
            const r = d.data.find((x) => x.masp === code);
            return r ? [{ name, buy: r.giamua * 1e4, sell: r.giaban * 1e4 }] : [];
          }));
          if (items.length) out.pnj = { as_of: d.updateDate, items };
        }).catch(() => {}),
      ]);
      return out;
    },
  };
  window.GIA = GIA;
})();
