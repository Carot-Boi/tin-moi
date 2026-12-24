import assert from "node:assert/strict";
import test from "node:test";
import worker from "../worker/index.js";

// GitHub giả: trả lời lần lấy tin và lần đọc giọng gần nhất, ghi lại lần bấm chạy
async function run(news, voice, { newsStatus = 200 } = {}) {
  const calls = [];
  const real = globalThis.fetch;
  globalThis.fetch = async (url, init = {}) => {
    if (init.method === "POST") { calls.push(url); return new Response(null, { status: 204 }); }
    if (url.includes("update.yml")) return Response.json({ workflow_runs: news }, { status: newsStatus });
    return Response.json({ workflow_runs: voice });
  };
  try {
    let p;
    await worker.scheduled({ cron: "*/2 * * * *" }, { OWNER: "o", GH_TOKEN: "t" }, { waitUntil: (x) => { p = x; } });
    await p;
  } finally { globalThis.fetch = real; }
  return calls;
}
const news = (t, event = "schedule") => ({ event, updated_at: `2026-12-24T${t}Z` });
const voice = (t) => ({ created_at: `2026-12-24T${t}Z` });

test("vừa lấy tin xong thì gọi đọc giọng ngay", async () => {
  const calls = await run([news("07:29:26")], [voice("07:20:25")]);
  assert.equal(calls.length, 1);
  assert.match(calls[0], /tin-moi-giong\/actions\/workflows\/voices\.yml\/dispatches$/);
});
test("đã gọi rồi thì không gọi lại", async () => {
  assert.equal((await run([news("07:29:26")], [voice("07:30:05")])).length, 0);
});
test("lượt chỉ sửa giao diện không tính là có tin mới", async () => {
  assert.equal((await run([news("08:00:00", "push"), news("07:29:26")], [voice("07:30:05")])).length, 0);
});
test("GitHub lỗi thì không gọi bừa", async () => {
  assert.equal((await run([], [voice("07:30:05")], { newsStatus: 502 })).length, 0);
});
