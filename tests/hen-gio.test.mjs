import assert from "node:assert/strict";
import test from "node:test";
import worker from "../worker/index.js";

// GitHub giả: trả lời lần lấy tin và lần đọc giọng gần nhất, ghi lại lần bấm chạy
async function run(news, voice, { newsStatus = 200, cron = "*/2 * * * *", at = "2026-12-23T03:00:00Z" } = {}) {
  const calls = [];
  const real = globalThis.fetch;
  globalThis.fetch = async (url, init = {}) => {
    if (init.method === "POST") { calls.push(url); return new Response(null, { status: 204 }); }
    if (url.includes("update.yml")) return Response.json({ workflow_runs: news }, { status: newsStatus });
    return Response.json({ workflow_runs: voice });
  };
  try {
    const jobs = [];
    await worker.scheduled({ cron, scheduledTime: Date.parse(at) }, { OWNER: "o", GH_TOKEN: "t" }, { waitUntil: (x) => { jobs.push(x); } });
    await Promise.all(jobs);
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

// tuổi của lượt lấy tin trước tính theo đồng hồ thật nên dùng "N phút trước"
const ago = (min) => [{ event: "workflow_dispatch", created_at: new Date(Date.now() - min * 60000).toISOString(), updated_at: "2026-12-24T00:00:00Z" }];
const newsCalls = async (min, cron, at) => (await run(ago(min), [voice("23:00:00")], { cron, at })).filter((u) => u.includes("/tin-moi/")).length;

test("thứ Năm 15:10 lấy tin thêm một lượt, chỉ một lần", async () => {
  assert.equal(await newsCalls(43, "*/2 * * * *", "2026-12-31T08:10:00Z"), 1);
  assert.equal(await newsCalls(43, "*/2 * * * *", "2026-12-31T08:12:00Z"), 0);
  assert.equal(await newsCalls(43, "*/2 * * * *", "2026-12-30T08:10:00Z"), 0);   // thứ Tư
  assert.equal(await newsCalls(3, "*/2 * * * *", "2026-12-31T08:10:00Z"), 0);    // GitHub vừa tự chạy
});
test("lượt 15:27 thứ Năm vẫn chạy sau lượt 15:10; giờ khác thì giữ khoảng cách 50 phút", async () => {
  assert.equal(await newsCalls(17, "27 * * * *", "2026-12-31T08:27:00Z"), 1);
  assert.equal(await newsCalls(17, "27 * * * *", "2026-12-31T09:27:00Z"), 0);
  assert.equal(await newsCalls(60, "27 * * * *", "2026-12-31T09:27:00Z"), 1);
});
