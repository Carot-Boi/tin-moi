/**
 * Bộ hẹn giờ dự phòng (Cloudflare Worker, Cron Triggers miễn phí).
 *
 * Lịch tự chạy của GitHub Actions có lúc trễ hoặc bỏ qua. Worker này đến giờ thì hỏi GitHub
 * lần chạy gần nhất của workflow; nếu đã lâu chưa chạy thì bấm "Run workflow" thay (workflow_dispatch).
 * Khoá GitHub (GH_TOKEN) chỉ có quyền Actions trên 2 kho tin-moi và tin-moi-giong.
 */
const JOBS = {
  // cron: [kho, file workflow, số phút tối thiểu kể từ lần chạy trước]
  "27 * * * *": ["tin-moi", "update.yml", 50],   // GitHub tự chạy phút 07; trễ quá 20 phút thì bấm hộ
  "20,50 * * * *": ["tin-moi-giong", "voices.yml", 20],
  "45 1,13 * * *": ["tin-moi", "kiem-tra.yml", 60],   // 8:45, 20:45 giờ VN: tự kiểm tra web
};

const gh = (env, path, init = {}) =>
  fetch(`https://api.github.com/repos/${env.OWNER}/${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "tin-moi-hen-gio",
      ...(init.headers || {}),
    },
  });

async function maybeDispatch(env, repo, workflow, minGapMin) {
  const r = await gh(env, `${repo}/actions/workflows/${workflow}/runs?per_page=10`);
  if (!r.ok) return `${repo}: không đọc được lần chạy (HTTP ${r.status})`;
  // lượt do sửa giao diện (push) chỉ đưa web lên, không lấy tin → không tính là vừa chạy
  const last = (await r.json()).workflow_runs?.find((x) => x.event !== "push");
  const ageMin = last ? (Date.now() - Date.parse(last.created_at)) / 60000 : Infinity;
  if (ageMin < minGapMin) return `${repo}: vừa chạy ${Math.round(ageMin)} phút trước, bỏ qua`;
  const d = await gh(env, `${repo}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    body: JSON.stringify({ ref: "main" }),
  });
  return d.status === 204 ? `${repo}: đã gọi chạy` : `${repo}: gọi chạy lỗi HTTP ${d.status} ${await d.text()}`;
}

export default {
  async scheduled(event, env, ctx) {
    const job = JOBS[event.cron];
    if (job) ctx.waitUntil(maybeDispatch(env, ...job).then((msg) => console.log(event.cron, msg)));
  },
  async fetch() {
    return new Response("Tin Mới – bộ hẹn giờ dự phòng đang chạy.\n", { headers: { "content-type": "text/plain; charset=utf-8" } });
  },
};
