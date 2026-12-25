/* Service worker: lưu giao diện để mở nhanh và xem được khi mất mạng.
 * Giao diện: cache trước. Dữ liệu tin (data/): mạng trước, mất mạng thì dùng bản đã lưu.
 * "__BUILD__" được thay bằng mốc thời gian mỗi lần build → điện thoại tự nhận bản mới.
 */
const CACHE = "tinmoi-__BUILD__";
const SHELL = ["./", "index.html", "style.css", "app.js", "tts.js", "gia.js", "minh-hoa.svg", "manifest.webmanifest", "icons/icon.svg", "icons/icon-192.png", "icons/icon-512.png"];

self.addEventListener("install", (e) => {
  // cache: "reload" → luôn lấy bản mới từ máy chủ, không lấy bản cũ trong bộ nhớ đệm HTTP
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(SHELL.map((u) => new Request(u, { cache: "reload" }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("tinmoi-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.includes("/audio/")) return; // MP3: để trình duyệt tự xử lý (tua, tải từng phần)

  if (url.pathname.includes("/data/")) {
    e.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((c) => c.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  e.respondWith(caches.match(req).then((hit) => hit || fetch(req)));
});

// Thông báo do Worker tin-moi-thong-bao gửi: { title, body, url, tag }
self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data.json(); } catch { /* không có nội dung → thông báo chung */ }
  e.waitUntil(self.registration.showNotification(d.title || "Tin Mới", {
    body: d.body || "Có tin mới", tag: d.tag, icon: "icons/icon-192.png", data: { url: d.url || "/#/" }, lang: "vi",
  }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = new URL(e.notification.data.url, location.origin);
  if (url.origin !== location.origin) return;
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
    const open = list.find((c) => new URL(c.url).origin === location.origin);
    if (!open) return self.clients.openWindow(url.href);
    open.postMessage({ goto: url.hash });
    return open.focus();
  }));
});
