import assert from "node:assert/strict";
import test from "node:test";
import { b64u, encrypt, newVapid, unb64u, vapidHeader } from "../push/webpush.js";
import { Hub, cleanSub, pickEvents } from "../push/index.js";

// Ví dụ mẫu trong RFC 8291, mục 5
const UA = { p256dh: "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4", auth: "BTBZMqHH6r4Tts7J_aSIgg" };

test("mã hoá đúng từng byte như ví dụ của RFC 8291", async () => {
  const pub = unb64u("BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8");
  const jwk = { kty: "EC", crv: "P-256", x: b64u(pub.slice(1, 33)), y: b64u(pub.slice(33)), d: "yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw" };
  const alg = { name: "ECDH", namedCurve: "P-256" };
  const pair = { privateKey: await crypto.subtle.importKey("jwk", jwk, alg, false, ["deriveBits"]), publicKey: await crypto.subtle.importKey("raw", pub, alg, true, []) };
  const out = await encrypt("When I grow up, I want to be a watermelon", UA, { pair, salt: unb64u("DGv6ra1nlYgDCS1FRnbzlw") });
  assert.equal(b64u(out), "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN");
});

test("chữ ký VAPID kiểm được bằng khoá công khai", async () => {
  const v = await newVapid();
  const [, t, k] = (await vapidHeader("https://fcm.googleapis.com/fcm/send/x", v, "https://s.dev")).match(/^vapid t=(.+), k=(.+)$/);
  const [head, body, sig] = t.split(".");
  assert.equal(k, v.pub);
  assert.equal(JSON.parse(Buffer.from(body, "base64url")).aud, "https://fcm.googleapis.com");
  const key = await crypto.subtle.importKey("raw", unb64u(k), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
  assert.ok(await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, key, unb64u(sig), new TextEncoder().encode(`${head}.${body}`)));
});

const good = { endpoint: "https://fcm.googleapis.com/fcm/send/abc", keys: UA, topics: ["gia", "nong", "lạ"] };
test("chỉ nhận địa chỉ thông báo thật", () => {
  assert.deepEqual(cleanSub(good).topics, ["gia", "nong"]);
  for (const endpoint of ["http://fcm.googleapis.com/x", "https://evil.com/x", "https://fcm.googleapis.com.evil.com/x", "https://fcm.googleapis.com:8443/x", "https://169.254.169.254/"]) assert.equal(cleanSub({ ...good, endpoint }), null);
  assert.equal(cleanSub({ ...good, keys: { p256dh: "AAAA", auth: UA.auth } }), null);
  for (const endpoint of ["https://web.push.apple.com/Q", "https://updates.push.services.mozilla.com/wpush/v2/x", "https://wns2-sg2p.notify.windows.com/w/"]) assert.ok(cleanSub({ ...good, endpoint }));
});

const T = Date.parse("2026-12-24T08:30:00Z");   // 15:30 giờ VN
const ev = (id, topic, minAgo, group = "") => ({ id, topic, at: new Date(T - minAgo * 60000).toISOString(), group, title: id, body: "", url: "/" });
test("chọn tin: không lặp, không gửi muộn, mỗi sự kiện một lần, tối đa 3 tin nóng mỗi ngày", () => {
  const ids = (l, sent = {}, hot, now = T) => pickEvents(l, sent, hot, now).send.map((e) => e.id);
  assert.deepEqual(ids([ev("g", "gia", 30), ev("n", "nong", 20)]), ["g", "n"]);
  assert.deepEqual(ids([ev("g", "gia", 30)], { g: 1 }), []);
  assert.deepEqual(ids([ev("cũ", "nong", 400)]), []);
  assert.deepEqual(ids([ev("a", "nong", 9, "k"), ev("b", "nong", 8, "k")]), ["a"]);
  assert.deepEqual(ids([1, 2, 3, 4, 5].map((i) => ev(`n${i}`, "nong", i))), ["n1", "n2", "n3"]);
  assert.deepEqual(ids([ev("x", "nong", 1)], {}, { day: "2026-12-24", n: 3 }), []);
  assert.deepEqual(ids([ev("x", "nong", 1)], {}, { day: "2026-12-23", n: 3 }), ["x"]);
  const night = Date.parse("2026-12-24T16:00:00Z");  // 23:00
  assert.deepEqual(ids([{ ...ev("n", "nong", 0), at: new Date(night).toISOString() }, { ...ev("g", "gia", 0), at: new Date(night).toISOString() }], {}, null, night), ["g"]);
});

class Store extends Map {
  alarm = null;
  async list({ prefix }) { return new Map([...this].filter(([k]) => k.startsWith(prefix))); }
  async put(k, v) { this.set(k, structuredClone(v)); }
  async getAlarm() { return this.alarm; }
  async setAlarm(t) { this.alarm = t; }
}
test("đăng ký → gửi đúng mục → máy đã gỡ thì xoá → hết người thì nghỉ", async (t) => {
  const now = new Date();
  const e = (id, topic) => ({ id, topic, at: now.toISOString(), title: id, body: "b", url: "/", group: "" });
  let feed = [e("gia:cũ", "gia")], pushes = [], gone = false;
  t.mock.method(globalThis, "fetch", async (u) => {
    if (String(u).includes("thong-bao.json")) return Response.json(feed);
    pushes.push(String(u));
    return new Response(null, { status: gone ? 410 : 201 });
  });
  const db = new Store(), hub = new Hub({ storage: db }, { SITE: "https://s.dev" });
  const call = async (p, b, method = "POST") => { const r = await hub.fetch(new Request(`https://s.dev${p}`, { method, body: b && JSON.stringify(b) })); return [r.status, await r.json()]; };
  const [, { key }] = await call("/push/key", null, "GET");
  assert.equal(unb64u(key).length, 65);
  assert.equal((await call("/push/key", null, "GET"))[1].key, key);            // khoá không đổi
  assert.equal((await call("/push/test", good))[0], 404);
  assert.equal((await call("/push/sub", { ...good, topics: ["gia"] }))[0], 200);
  assert.ok(db.alarm);
  await hub.alarm();
  assert.equal(pushes.length, 0);                                              // tin có từ trước lúc đăng ký: không gửi
  feed = [...feed, e("gia:mới", "gia"), e("bantin:1", "bantin")];
  await hub.alarm(); await hub.alarm();
  assert.equal(pushes.length, 1);                                              // đúng mục đã chọn, không gửi lặp
  assert.equal((await call("/push/test", good))[0], 200);
  assert.equal((await call("/push/test", good))[0], 429);
  assert.equal((await call("/push/sub", { ...good, endpoint: "https://evil.com/" }))[0], 400);
  gone = true; feed = [e("gia:nữa", "gia")];
  await hub.alarm();
  assert.equal((await hub.subs()).size, 0);
  db.alarm = null; await hub.alarm();
  assert.equal(db.alarm, null);
});
