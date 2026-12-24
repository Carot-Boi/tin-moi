/**
 * Thông báo về điện thoại (Web Push), Cloudflare Worker + một Durable Object, đều miễn phí.
 *
 * - Web gọi /push/key, /push/sub, /push/unsub, /push/test để bật, tắt, gửi thử.
 * - Có người đăng ký thì cứ 10 phút đọc data/thong-bao.json của web (pipeline/notify.py) và gửi tin chưa gửi.
 * - Chỉ lưu địa chỉ nhận thông báo do trình duyệt cấp và mục đã chọn. Không lưu tên, email, IP.
 * - Khoá ký VAPID tự tạo ở lần chạy đầu và nằm trong Durable Object, không có trong kho code.
 */
import { newVapid, send, unb64u } from "./webpush.js";

export const TOPICS = ["gia", "nong", "bantin"];
const EVERY = 10 * 60 * 1000, HOUR = 3.6e6;
const MAX_SUBS = 300, MAX_HOT_PER_DAY = 3;
const FRESH_H = { gia: 24, nong: 5, bantin: 4 };     // tin quá cũ thì thôi, không gửi muộn
// chỉ gửi tới máy chủ thông báo thật của các trình duyệt, không cho mượn Worker gọi địa chỉ khác
const HOSTS = [/^fcm\.googleapis\.com$/, /^([\w-]+\.)*push\.apple\.com$/, /^([\w-]+\.)*push\.services\.mozilla\.com$/, /^([\w-]+\.)*notify\.windows\.com$/];

export function cleanSub(x) {
  try {
    const u = new URL(x.endpoint);
    if (u.protocol !== "https:" || u.port || x.endpoint.length > 1000 || !HOSTS.some((r) => r.test(u.hostname))) return null;
    if (unb64u(x.keys.p256dh).length !== 65 || unb64u(x.keys.auth).length !== 16) return null;
    const topics = TOPICS.filter((t) => (x.topics || []).includes(t));
    return { endpoint: u.href, keys: { p256dh: x.keys.p256dh, auth: x.keys.auth }, topics };
  } catch { return null; }
}

const vnHour = (now) => (new Date(now).getUTCHours() + 7) % 24;
const vnDay = (now) => new Date(now + 7 * HOUR).toISOString().slice(0, 10);

/** Chọn tin cần gửi lúc này. `sent`: mã → lúc gửi. `hot`: {day, n} số tin rất nóng đã gửi hôm nay. */
export function pickEvents(events, sent, hot, now) {
  const out = [], night = vnHour(now) >= 22 || vnHour(now) < 6;
  let n = hot && hot.day === vnDay(now) ? hot.n : 0;
  for (const e of events) {
    if (!TOPICS.includes(e.topic) || sent[e.id] || (e.group && sent[e.group])) continue;
    if (now - Date.parse(e.at) > FRESH_H[e.topic] * HOUR) continue;
    if (night && e.topic !== "gia") continue;              // đêm chỉ báo giá xăng dầu
    if (e.topic === "nong" && n >= MAX_HOT_PER_DAY) continue;
    if (e.topic === "nong") n++;
    if (e.group) sent = { ...sent, [e.group]: now };       // một sự kiện chỉ báo một lần mỗi ngày
    out.push(e);
  }
  return { send: out, hot: { day: vnDay(now), n } };
}

const json = (o, status = 200) => Response.json(o, { status, headers: { "cache-control": "no-store" } });
const idOf = async (endpoint) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(endpoint)))].map((b) => b.toString(16).padStart(2, "0")).join("");

export class Hub {
  constructor(ctx, env) { this.db = ctx.storage; this.env = env; }

  async vapid() {
    let v = await this.db.get("vapid");
    if (!v) await this.db.put("vapid", v = await newVapid());
    return v;
  }
  async subs() { return this.db.list({ prefix: "sub:" }); }
  async events() {
    const r = await fetch(`${this.env.SITE}/data/thong-bao.json?t=${Date.now()}`);
    return r.ok ? r.json() : [];
  }

  async fetch(req) {
    const path = new URL(req.url).pathname;
    if (path === "/push/key" && req.method === "GET") return json({ key: (await this.vapid()).pub });
    if (req.method !== "POST") return json({ error: "không có" }, 404);
    const raw = await req.text();
    if (raw.length > 4000) return json({ error: "quá dài" }, 413);
    let body;
    try { body = JSON.parse(raw); } catch { return json({ error: "sai dạng" }, 400); }
    const sub = cleanSub(body);
    if (!sub) return json({ error: "địa chỉ nhận thông báo không hợp lệ" }, 400);
    const key = `sub:${await idOf(sub.endpoint)}`;

    if (path === "/push/unsub" || (path === "/push/sub" && !sub.topics.length)) {
      await this.db.delete(key);
      return json({ ok: true });
    }
    if (path === "/push/sub") {
      const all = await this.subs(), old = all.get(key);
      if (!old && all.size >= MAX_SUBS) return json({ error: "đã đủ số máy đăng ký" }, 503);
      // người đầu tiên đăng ký: coi như đã gửi các tin đang có, chỉ báo tin từ đây về sau
      if (!all.size) await this.mark(await this.events().catch(() => []));
      await this.db.put(key, { ...old, ...sub, at: old?.at || Date.now() });
      if (await this.db.getAlarm() === null) await this.db.setAlarm(Date.now() + EVERY);
      return json({ ok: true, topics: sub.topics });
    }
    if (path === "/push/test") {
      const saved = await this.db.get(key);
      if (!saved) return json({ error: "máy này chưa bật thông báo" }, 404);
      if (Date.now() - (saved.tested || 0) < 15000) return json({ error: "chờ một chút rồi thử lại" }, 429);
      await this.db.put(key, { ...saved, tested: Date.now() });
      const r = await send(saved, { title: "Tin Mới", body: "Thông báo đã hoạt động trên máy này.", url: "/#/", tag: "thu" }, await this.vapid(), this.env.SITE);
      return r.ok ? json({ ok: true }) : json({ error: `máy chủ thông báo trả lời ${r.status}` }, 502);
    }
    return json({ error: "không có" }, 404);
  }

  async mark(events, now = Date.now()) {
    const sent = (await this.db.get("sent")) || {};
    for (const e of events) { sent[e.id] = now; if (e.group) sent[e.group] = now; }
    for (const k of Object.keys(sent)) if (now - sent[k] > 72 * HOUR) delete sent[k];
    await this.db.put("sent", sent);
  }

  async alarm() {
    const subs = await this.subs();
    if (!subs.size) return;                                 // không còn ai đăng ký thì nghỉ hẳn
    await this.db.setAlarm(Date.now() + EVERY);             // hẹn lượt sau trước, lượt này lỗi cũng không đứt
    const now = Date.now();
    const todo = pickEvents(await this.events(), (await this.db.get("sent")) || {}, await this.db.get("hot"), now);
    if (!todo.send.length) return;
    await this.mark(todo.send, now);                        // ghi trước khi gửi: thà sót còn hơn báo lặp
    await this.db.put("hot", todo.hot);
    const vapid = await this.vapid();
    for (const e of todo.send) {
      const to = [...subs].filter(([, s]) => s.topics.includes(e.topic));
      for (let i = 0; i < to.length; i += 6) {
        await Promise.all(to.slice(i, i + 6).map(async ([key, s]) => {
          try {
            const r = await send(s, { title: e.title, body: e.body, url: e.url, tag: e.id }, vapid, this.env.SITE);
            if (r.status === 404 || r.status === 410) await this.db.delete(key);   // máy đã gỡ hoặc tắt thông báo
            else if (!r.ok) console.log("gửi lỗi", r.status, await r.text());
          } catch (err) { console.log("gửi lỗi", String(err)); }
        }));
      }
    }
  }
}

export default {
  async fetch(req, env) {
    return env.HUB.get(env.HUB.idFromName("tin-moi")).fetch(req);
  },
};
