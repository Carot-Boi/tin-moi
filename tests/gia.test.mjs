import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const code = readFileSync(new URL("../web/gia.js", import.meta.url), "utf8");
// Trang giả có các ô giá `want`; mạng giả trả lời theo `net(url)` (ném lỗi = sàn bị chặn)
function page(want, net) {
  const urls = [];
  const w = { document: { visibilityState: "visible", querySelectorAll: () => want.map((q) => ({ dataset: { q } })) },
    AbortSignal, Date, URL, encodeURIComponent, setInterval: () => 1,
    fetch: async (u) => { urls.push(u); return { ok: true, json: async () => net(u) }; } };
  w.window = w;
  vm.runInNewContext(code, w);
  return { GIA: w.GIA, urls, w };
}
const fut = { lastPrice: "88.15", openPrice: "88.49" };
const okx = { data: [{ last: "88.17", open24h: "88.49" }] };

test("lấy giá và phần trăm 24 giờ từ Binance, không hỏi sàn khác khi đã đủ", async () => {
  const { GIA, urls } = page(["BZ", "BTC"], (u) => (u.includes("fapi") ? fut : [{ symbol: "BTCUSDT", lastPrice: "49500", openPrice: "47000" }]));
  await GIA.tick();
  assert.equal(GIA.find("BZ").last, 88.15);
  assert.equal(GIA.find("BZ").pct.toFixed(2), "-0.38");
  assert.equal(GIA.find("BTC").ex, "binance");
  assert.equal(urls.length, 2);
});
test("Binance bị chặn thì sang OKX", async () => {
  const { GIA } = page(["BZ"], (u) => { if (u.includes("binance")) throw new Error("chặn"); return okx; });
  await GIA.tick();
  assert.equal(GIA.find("BZ").ex, "okx");
  assert.ok(GIA.fresh("BZ"));
});
test("mọi sàn đều lỗi thì không có giá nhưng đã đánh dấu là hỏi rồi", async () => {
  const { GIA } = page(["BZ"], () => { throw new Error("mất mạng"); });
  await GIA.tick();
  assert.equal(GIA.find("BZ"), null);
  assert.ok(GIA.asked.has("BZ"));
});
test("mở thêm bảng so sàn khi đang hỏi dở thì được hỏi ngay sau đó", async () => {
  const want = ["BZ"];
  const { GIA } = page(want, (u) => (u.includes("fapi") ? fut : okx));
  const first = GIA.tick();
  want.push("BZ@okx");
  GIA.tick(true);
  await first;
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(GIA.find("BZ@okx").last, 88.17);
});
test("trang không mở trước mắt thì không hỏi sàn", async () => {
  const { GIA, urls, w } = page(["BZ"], () => fut);
  w.document.visibilityState = "hidden";
  await GIA.tick();
  assert.equal(urls.length, 0);
});
