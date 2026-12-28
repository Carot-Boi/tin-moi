/* Link chia sẻ một tin: /tin/<ngày>/<mã tin>
 * Zalo, Facebook, Messenger đọc trang này để hiện tiêu đề + tóm tắt; người bấm vào được chuyển ngay
 * sang trang đọc tin trên web (#/tin/<mã>?d=<ngày>). /push/*: bật, tắt thông báo (Worker trong push/). Các địa chỉ khác không qua đây (xem _routes.json).
 */
const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

// Tìm đúng một tin trong file của ngày đó. Cắt chuỗi thay vì đọc cả file JSON (~700 KB) để nhẹ máy chủ.
function findArticle(text, id) {
  const at = text.indexOf(`"id": "${id}"`);
  if (at < 0) return null;
  const next = text.indexOf('\n  "id": "', at + 10);
  const part = text.slice(at, next < 0 ? undefined : next);
  const field = (k) => {
    const m = part.match(new RegExp(`"${k}": ("(?:[^"\\\\]|\\\\.)*")`));
    try { return m ? JSON.parse(m[1]) : ""; } catch { return ""; }
  };
  return { title: field("title_vi"), summary: field("summary_vi") };
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    // bật, tắt thông báo: chuyển sang Worker tin-moi-thong-bao; chỉ nhận yêu cầu từ chính web này
    if (url.pathname.startsWith("/push/")) {
      const origin = req.headers.get("origin");
      if (!env.PUSH || (origin && origin !== url.origin)) return Response.json({ error: "chưa dùng được" }, { status: origin && origin !== url.origin ? 403 : 503 });
      return env.PUSH.fetch(req);
    }
    const m = url.pathname.match(/^\/tin\/(\d{4}-\d{2}-\d{2})\/([0-9a-f]{16})\/?$/);
    if (!m) return Response.redirect(`${url.origin}/`, 302);
    const [, day, id] = m;
    let a = null;
    try {
      const r = await env.ASSETS.fetch(new URL(`/data/articles/${day}.json`, url));
      if (r.ok) a = findArticle(await r.text(), id);
    } catch { /* không đọc được → vẫn chuyển sang web */ }
    const to = `/#/tin/${id}?d=${day}`;
    const title = esc(a && a.title) || "Tin Mới";
    const desc = esc(a && a.summary.replace(/\s+/g, " ").slice(0, 220)) || "Tin tức trong và ngoài nước, dịch và tóm tắt sang tiếng Việt";
    const html = `<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title} | Tin Mới</title>
<meta name="description" content="${desc}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Tin Mới">
<meta property="og:title" content="${title}">
<meta property="og:description" content="${desc}">
<meta property="og:url" content="${url.origin}${url.pathname}">
<meta property="og:image" content="${url.origin}/icons/icon-512.png">
<script>location.replace(${JSON.stringify(to)});</script>
<noscript><meta http-equiv="refresh" content="0;url=${to}"></noscript>
</head><body><p><a href="${to}">${title}</a></p><p>${desc}</p></body></html>`;
    return new Response(html, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=600", "x-content-type-options": "nosniff" } });
  },
};
