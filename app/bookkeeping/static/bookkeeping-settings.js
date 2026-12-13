// bookkeeping-settings — 我的视图 (2.0 批次 4c: 挖财我的页) + 更新日志视图。
// 我的页: 暗色用户横幅 (账号名 (/api/me) + 陪伴N天 (账本最早一笔起算, 含已删
// — 账本真正的起点) + 头像首字圆) + 快捷行四格 (明细/导入/导出/周期账 —
// 导入导出 = CSV 本地往返: 导出全量未删账落文件, 导入按表头认列走记一笔
// 同款落账路 (uuid + dirty + persist + 同步), 数据主权不落服务器新接口)
// + 列表 (类别管理/标签管理/月预算 (写 bk-budget-v1, 封面预算条读它)/
// 更新日志/版本/退出登录)。
// 1.15.0 沿袭: 大标题/返回钮/右划退役 (底部 tab 栏就是路); 更新日志是层级
// 深处, 标题+返回钮照旧。
"use strict";
// 类别管理/标签管理/更新日志的入口是 data-push 钮 — 推层委托在 bookkeeping-push.js。
/* global entries, dirty, persist, render, scheduleSync, pushView,
          todayStr, uuid, creatorName */
/* exported renderChangelogView, renderSettingsView */

// ---------- CSV 往返 (导出/导入) ----------

// 字段序 (导出表头, 导入按表头名认列): 日期,时间,金额,类型,类别,备注,标签,记录人
const MN_CSV_HEAD = ["日期", "时间", "金额", "类型", "类别", "备注", "标签", "记录人"];

function mnCsvLine(vals) {        // RFC4180 引号规则: 含逗号/引号/换行的字段包引号
  return vals.map(v => {
    const s = String(v ?? "");
    return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
  }).join(",");
}

function mnParseCsv(text) {       // 迷你解析器 (引号/双写引号/CRLF), 空行跳过
  const rows = [];
  let row = [], cell = "", q = false;
  const t = text.replace(/^\uFEFF/, "");   // Excel 导出的 BOM
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (q) {
      if (c === '"') {
        if (t[i + 1] === '"') { cell += '"'; i++; }
        else q = false;
      } else cell += c;
    } else if (c === '"') q = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && t[i + 1] === "\n") i++;
      row.push(cell); cell = "";
      if (row.some(x => x !== "")) rows.push(row);
      row = [];
    } else cell += c;
  }
  row.push(cell);
  if (row.some(x => x !== "")) rows.push(row);
  return rows;
}

function mnExportCsv() {          // 全量未删账 → CSV 下载 (BOM 让 Excel 认中文)
  const lines = [mnCsvLine(MN_CSV_HEAD)];
  for (const e of entries) {
    if (e.deleted) continue;
    lines.push(mnCsvLine([e.date, e.time || "", Number(e.amount).toFixed(2),
      e.kind === "income" ? "收入" : "支出", e.category || "", e.note || "",
      (e.tags || []).join("|"), creatorName(e)]));
  }
  const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `记账导出-${todayStr().replaceAll("-", "")}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
  return lines.length - 1;
}

function mnImportCsv(text) {      // 按表头认列 → 记一笔同款落账路; 返回导入笔数
  const rows = mnParseCsv(text);
  if (!rows.length) return 0;
  const head = rows[0].map(h => h.trim());
  const ci = {};
  for (const name of MN_CSV_HEAD) ci[name] = head.indexOf(name);
  if (ci["日期"] < 0 || ci["金额"] < 0) return 0;   // 表头认不出: 拒收 (不瞎猜)
  const cell = (r, name, dflt = "") => {
    const i = ci[name];
    return i >= 0 && i < r.length ? r[i].trim() : dflt;
  };
  let n = 0;
  for (const r of rows.slice(1)) {
    const date = cell(r, "日期");
    const amount = parseFloat(cell(r, "金额"));
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !(amount > 0)) continue;
    entries.push({
      id: uuid(), date, time: cell(r, "时间"),
      amount: Math.round(amount * 100) / 100,
      kind: cell(r, "类型").includes("收") ? "income" : "expense",
      category: cell(r, "类别"), note: cell(r, "备注"),
      tags: cell(r, "标签").split("|").filter(Boolean),
      deleted: false, updatedAt: new Date().toISOString()
    });
    n++;
  }
  if (n) {
    for (const e of entries.slice(-n)) dirty.add(e.id);   // 大批量不走展开 (arg 上限)
    persist(); render(); scheduleSync();
  }
  return n;
}

// ------------------------------------------------------------ 我的
async function renderSettingsView(target) {
  // 陪伴天数: 最早一笔 (含已删 — 迁库/重录也算起点) 到今天, 当天起算 1
  let since = "";
  for (const e of entries) if (e.date && (!since || e.date < since)) since = e.date;
  const days = since
    ? Math.max(1, Math.floor((Date.now() - new Date(since + "T00:00:00").getTime()) / 86400000) + 1)
    : 0;

  target.innerHTML = `
    <div class="mn-banner">
      <div class="mn-me"><b id="me-name">…</b>
        <span id="me-days">${days ? `陪伴${days}天` : "开始记第一笔账吧"}</span></div>
      <i class="mn-avatar" id="me-avatar">…</i>
    </div>
    <div class="mn-quick">
      <button type="button" data-q="ledger">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4.5 6.5h2M4.5 12h2M4.5 17.5h2M10 6.5h9.5M10 12h9.5M10 17.5h9.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        <span>明细</span></button>
      <button type="button" data-q="import">
        <svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v10M12 14l-3.4-3.4M12 14l3.4-3.4"/><path d="M4.5 15.5v2.5a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-2.5"/></g></svg>
        <span>导入</span></button>
      <button type="button" data-q="export">
        <svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 14V4M12 4L8.6 7.4M12 4l3.4 3.4"/><path d="M4.5 15.5v2.5a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-2.5"/></g></svg>
        <span>导出</span></button>
      <button type="button" data-q="cyc">
        <svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12a7 7 0 0 1 12-4.9M19 12a7 7 0 0 1-12 4.9"/><path d="M17 4.5v3h-3M7 19.5v-3h3"/></g></svg>
        <span>周期账</span></button>
    </div>
    <div class="mn-io-note" id="mn-note" hidden></div>
    <input type="file" id="mn-file" accept=".csv,text/csv" hidden>
    <div class="card">
      <button type="button" class="row" data-push="categories"><span class="lbl">类别管理</span><span class="chev">›</span></button>
      <button type="button" class="row" data-push="receipts"><span class="lbl">截图记账</span><span class="chev">›</span></button>
      <button type="button" class="row" data-push="tags"><span class="lbl">标签管理</span><span class="chev">›</span></button>
      <div class="row"><span class="lbl">月预算</span>
        <input id="mn-budget" class="mn-budget" inputmode="decimal"
               placeholder="未设置" value="${localStorage.getItem("bk-budget-v1") || ""}"></div>
      <button type="button" class="row" data-push="changelog"><span class="lbl">更新日志</span><span class="chev">›</span></button>
      <div class="row"><span class="lbl">版本</span><span class="val" id="ver">…</span></div>
    </div>
    <div class="card">
      <button type="button" class="row danger" id="logout">退出登录</button>
    </div>`;
  const note = target.querySelector("#mn-note");
  const say = msg => { note.textContent = msg; note.hidden = false; };

  fetch("/api/me")                      // 门厅会话接口: 菜单那行账号信息同源
    .then(r => {
      // 骨架先弹出、数据后到 (用户点名): 层不是页面, 登录墙拦不到它 —
      // 401 自己回登录页, 账号行照旧占位兜底
      if (r.status === 401) location.replace("/bookkeeping/login");
      return r.ok ? r.json() : null;
    })
    .then(me => {
      if (!me || !me.name || !target.isConnected) return;
      target.querySelector("#me-name").textContent = me.name;
      target.querySelector("#me-avatar").textContent = me.name.slice(0, 1).toUpperCase();
    })
    .catch(() => { /* 断网: 行内容着占位 */ });
  fetch("/bookkeeping/changelog/api/entries")   // 版本号 = 版本线第一条
    .then(r => (r.ok ? r.json() : null))
    .then(vs => {
      if (vs && vs[0] && target.isConnected) target.querySelector("#ver").textContent = vs[0].version;
    })
    .catch(() => { /* 断网: 版本行内容着占位 */ });

  // 快捷行: 明细/周期账推层; 导出即落文件; 导入走藏着的 file 框
  target.querySelector(".mn-quick").addEventListener("click", e => {
    const btn = e.target.closest("button[data-q]");
    if (!btn) return;
    if (btn.dataset.q === "ledger") pushView("ledger");
    else if (btn.dataset.q === "cyc") pushView("cyc");
    else if (btn.dataset.q === "export") say(`已导出 ${mnExportCsv()} 笔账目`);
    else target.querySelector("#mn-file").click();
  });
  target.querySelector("#mn-file").addEventListener("change", () => {
    const file = target.querySelector("#mn-file");
    const f = file.files && file.files[0];
    if (!f) return;
    f.text().then(text => {
      const n = mnImportCsv(text);
      say(n ? `已导入 ${n} 笔账目` : "没有可导入的账目 (表头需含 日期/金额 列)");
      file.value = "";           // 同名文件再选也触发 change
    });
  });

  // 月预算: 写 bk-budget-v1 (封面预算条读它), 改完即重铺封面
  const budget = target.querySelector("#mn-budget");
  budget.addEventListener("change", () => {
    const v = parseFloat(budget.value) || 0;
    budget.value = v > 0 ? String(v) : "";
    if (v > 0) localStorage.setItem("bk-budget-v1", String(v));
    else localStorage.removeItem("bk-budget-v1");
    render();
  });

  target.querySelector("#logout").addEventListener("click", () => {
    fetch("/bookkeeping/api/logout", { method: "POST" })
      .catch(() => { /* 清 cookie 在服务端, 失败也照走 (cookie 可能已没了) */ })
      .finally(() => { location.href = "/bookkeeping/login"; });
  });
}

// ------------------------------------------------------------ 更新日志
// 层内视图 (原是独立页 /bookkeeping/changelog): 拉同一个条目接口铺版本卡,
// 与记账页同文档, 记账状态不动。样式在 bookkeeping-panes.css (.cl-entries)。
const KIND_CLS = { "新增": "add", "改进": "imp", "修复": "fix" };

async function renderChangelogView(target) {
  const esc = s => String(s ?? "").replace(/[&<>"']/g,
    c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  target.innerHTML = '<div class="pane-title">更新日志</div>'
    + '<div class="state"><div class="spin"></div>正在读取版本历史…</div>';
  let versions = null;
  try {
    const r = await fetch("/bookkeeping/changelog/api/entries", { cache: "no-store" });
    if (r.status === 401) { location.replace("/bookkeeping/login"); return; }
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    versions = await r.json();
  } catch (_error) {
    if (!target.isConnected) return;   // 等数据的空档层已收走
    target.innerHTML = '<div class="pane-title">更新日志</div>'
      + '<div class="state"><div>加载失败, 检查网络后重试</div>'
      + '<button type="button" class="retry-btn">重试</button></div>';
    target.querySelector(".retry-btn").addEventListener(
      "click", () => renderChangelogView(target));
    return;
  }
  if (!target.isConnected) return;
  if (!versions.length) {
    target.innerHTML = '<div class="pane-title">更新日志</div>'
      + '<div class="state">还没有版本记录</div>';
    return;
  }
  target.innerHTML = `
    <div class="pane-title">更新日志</div>
    <div class="cl-entries">
      ${versions.map((v) => `
        <div class="ver">
          <div class="v-head">
            <span class="v-badge">${esc(v.version)}</span>
            <span class="v-date">${esc(v.date)}</span>
          </div>
          <ul class="v-items">${v.items.map((it) => `
            <li><span class="k k-${KIND_CLS[it.kind] || "imp"}">${esc(it.kind)}</span>
                <span class="t">${esc(it.text)}</span></li>`).join("")}
          </ul>
        </div>`).join("")}
    </div>`;
}
