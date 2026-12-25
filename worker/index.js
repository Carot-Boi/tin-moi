/**
 * Bộ hẹn giờ dự phòng (Cloudflare Worker, Cron Triggers miễn phí).
 *
 * Lịch tự chạy của GitHub Actions có lúc trễ hoặc bỏ qua. Worker này đến giờ thì hỏi GitHub
 * lần chạy gần nhất của workflow; nếu đã lâu chưa chạy thì bấm "Run workflow" thay (workflow_dispatch).
 * Cứ 2 phút còn xem web vừa có tin mới chưa: có thì gọi kho tin-moi-giong đọc ngay, không đợi lịch 30 phút.
 * Thứ Năm 15 giờ là kỳ điều hành giá xăng dầu: lấy tin thêm một lượt lúc 15:10, rồi vẫn chạy lượt 15:27 như thường
 * (phòng khi Bộ Công Thương đăng giá sau 15:10).
 * Khoá GitHub (GH_TOKEN) chỉ có quyền Actions trên 2 kho tin-moi và tin-moi-giong.
 */
const JOBS = {
  // cron: [kho, file workflow, số phút tối thiểu kể từ lần chạy trước]
  "27 * * * *": ["tin-moi", "update.yml", 50],   // GitHub tự chạy phút 07; trễ quá 20 phút thì bấm hộ
  "20,50 * * * *": ["tin-moi-giong", "voices.yml", 20],
  "45 1,13 * * *": ["tin-moi", "kiem-tra.yml", 60],   // 8:45, 20:45 giờ VN: tự kiểm tra web
};

const AFTER_NEWS = "*/2 * * * *";
const NEWS = "27 * * * *";
const PRICE_GAP_MIN = 10;

// Đang trong giờ công bố giá: thứ Năm, 15 giờ Việt Nam (8 giờ UTC). Đổi ngày thì đổi cả market.cycle_weekday trong settings.yaml
function priceHour(ms) {
  const d = new Date(ms);
  return d.getUTCDay() === 4 && d.getUTCHours() === 8;
}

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
  return dispatch(env, repo, workflow);
}

async function dispatch(env, repo, workflow) {
  const d = await gh(env, `${repo}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    body: JSON.stringify({ ref: "main" }),
  });
  return d.status === 204 ? `${repo}: đã gọi chạy` : `${repo}: gọi chạy lỗi HTTP ${d.status} ${await d.text()}`;
}

// Lượt lấy tin xong sau lần gọi đọc giọng gần nhất → có tin chưa đọc
async function voicesAfterNews(env) {
  const [news, voices] = await Promise.all([
    gh(env, "tin-moi/actions/workflows/update.yml/runs?status=success&per_page=5"),
    gh(env, "tin-moi-giong/actions/workflows/voices.yml/runs?per_page=1"),
  ]);
  if (!news.ok || !voices.ok) return `giọng: không đọc được lần chạy (HTTP ${news.status}/${voices.status})`;
  const done = (await news.json()).workflow_runs?.find((x) => x.event !== "push");
  const last = (await voices.json()).workflow_runs?.[0];
  if (!done || (last && Date.parse(last.created_at) >= Date.parse(done.updated_at))) return "giọng: không có tin mới";
  return dispatch(env, "tin-moi-giong", "voices.yml");
}

export default {
  async scheduled(event, env, ctx) {
    const price = priceHour(event.scheduledTime);
    if (event.cron === AFTER_NEWS) {
      if (price && new Date(event.scheduledTime).getUTCMinutes() === 10)
        ctx.waitUntil(maybeDispatch(env, "tin-moi", "update.yml", PRICE_GAP_MIN).then((msg) => console.log("giá thứ Năm", msg)));
      return ctx.waitUntil(voicesAfterNews(env).then((msg) => console.log(msg)));
    }
    let job = JOBS[event.cron];
    if (price && event.cron === NEWS) job = [job[0], job[1], PRICE_GAP_MIN];
    if (job) ctx.waitUntil(maybeDispatch(env, ...job).then((msg) => console.log(event.cron, msg)));
  },
  async fetch() {
    return new Response("Tin Mới – bộ hẹn giờ dự phòng đang chạy.\n", { headers: { "content-type": "text/plain; charset=utf-8" } });
  },
};
