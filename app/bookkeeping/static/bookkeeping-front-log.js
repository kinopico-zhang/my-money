// bookkeeping-front-log — 前端打点发送器 (1.18.12): 排障不再瞎猜。
// 用户令「多加一些前端的日志」—— 关键节点 (开机版本/看图成败/同步成败/
// 运行错) 单发 POST /api/front-log → data/front-doctor.jsonl (2MB 滚动,
// 服务器配方同 my-music playback-doctor)。事件稀疏不刷屏; 失败不重试
// (遥测丢一笔下一笔照样看得见故事)。装车序最早 (boot 之前就能报)。
/* exported logFront */
"use strict";

function logFront(line, detail) {
  try {
    fetch("/bookkeeping/api/front-log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      keepalive: true,
      body: JSON.stringify({
        ua: String(navigator.userAgent || "").slice(0, 200),
        events: [{ t: Date.now(), line: String(line).slice(0, 24),
                   detail: String(detail || "").slice(0, 200) }],
      }),
    }).catch(() => {});
  } catch (_e) { /* 打点发不出去不影响记账 */ }
}

// 运行错也进档: iOS PWA 里的炸裂没有控制台可看, 打进 jsonl 才有现场
addEventListener("error", (event) => {
  if (!event || !event.message) return;    // 资源加载失败不算
  const where = String(event.filename || "").split("/").pop();
  logFront("js-error", `${where}:${event.lineno || 0} ${event.message}`);
});
addEventListener("unhandledrejection", (event) => {
  const reason = event && event.reason;
  logFront("js-rejection",
           reason && reason.message ? `${reason.name}: ${reason.message}`
           : String(reason));
});
