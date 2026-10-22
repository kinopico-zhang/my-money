// bookkeeping-stats — 报表页 (2.0 批次 4a, 挖财 v13.1.6 同构推倒重写)。
// 旧机器 (五档范围弹层/筛选树/圆环引标/自创下钻, 1217 行) 整个退役 — 口径
// 计算的骨架 (范围 → [from,to] + 步进器只往过去) 沿用, 版面与交互全按
// 2026-10-21 逐项操作实录复刻 (/tmp/wacai-re/report-interactions.md):
//   顶部长条随页滚: chips [全部|年|月|更多] + 选择器行 (全部 = 起止两枚日
//   期钮; 更多 = 季/周/日粒度菜单, 选中后第 4 槽改叫粒度名) + 右缘浮动
//   高级筛选钮; ‹ › 步进只往过去, 最新段 › 禁。
//   维度 tab 4 枚 (趋势/大类/小类/标签): 每 tab 段纵叠, 构成按维度而异 —
//   趋势 = 支出/收入/结余趋势 (折线/柱状 + 日排行); 大类/小类 = 支出/收入/
//   流向 (饼图 + 排行 + 双流向箱); 标签 = 支出/收入/结余 (流向在挖财是会
//   员墙, 给结余)。
//   排行默认 3 行 + 点击展开/收起; 排行行点按 → 动作面板 [趋势统计|账单明
//   细] → 类别趋势页 (品名胶囊 = 类别选择器, 选后原地换装) / 类别账单页
//   (底栏 [回收站|趋势|记一笔] 两页互链); 趋势日行点按 → 当日账单页。
//   趋势图点按 = 游标定位 (竖线 + 圆点 + 顶部两行浮标); 拖拽不跟手。
//   分享 → 底部面板 [隐藏金额|取消|保存图片|分享] (海报机器在
//   bookkeeping-report-shot.js, 亮色版)。
// 范围/筛选/粒度菜单/日历选日/动作面板/分享面板做成共用件, 明细层
// (bookkeeping-ledger.js 批次 4b) 同一副。经典脚本按 bookkeeping.html 里
// 的顺序加载, 跨模块引用走全局。
"use strict";
/* global esc, WEEK, pad, todayStr, curMonth, catIcon, creatorName, entries,
          dirty, persist, loadLS, saveLS, pushStack, pushView, closePushStack,
          openSheet, bindEntryList, monthAdd, lgAmt, buildReportCanvas, render,
          scheduleSync */
/* exported renderStatsView, renderCatTrendView, renderCatBillView,
            renderDayBillView, renderFlowMonthView, renderPickView,
            renderRecycleView, RP_GRAN, repRangeOf, repSegLabel, repSegText,
            repDefRange, bkFilterLoad, bkFilterSave, repHasFilter,
            repFilterMatch, openGranMenu, openRangeCal, openFilterSheet,
            openActSheet, openShareSheet, sheetClose,
            repSelHtml, repSelSync, bindRepSel, bindRepChips, repChipsSync,
            repFltBadge, repScopeList, repBuckets, bucketFill, trendSvg,
            flatRowHtml, confirmSheet, RP_CHK, RP_CHK_OFF, RP_ICON_FLT,
            RP_ICON_BATCH */

// ---------- 共用小件 (报表/明细层/类别趋势页同一副) ----------

const RP_GRAN = [["quarter", "季"], ["week", "周"], ["day", "日"]];

// 图表色板 (挖财调性: 橘领衔暖色打头, 蓝绿紫跟后)
const RP_COLORS = ["#FF7A40", "#FFB25E", "#F6C445", "#5B8FF9", "#5AD8A6",
                   "#6DC8EC", "#9270CA", "#FF9D8A", "#3FC1C9", "#C0A16B",
                   "#7B8CE8", "#E8684A"];
const RP_KIND_COLOR = { expense: "#DE4A3F", income: "#32B572", balance: "#7699D7" };

const RP_CHEV_L = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
  '<path d="M15 5.5L9 12L15 18.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
  'stroke-linecap="round" stroke-linejoin="round"/></svg>';
const RP_CHEV_R = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
  '<path d="M9 5.5L15 12L9 18.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
  'stroke-linecap="round" stroke-linejoin="round"/></svg>';
// 方块图标 (段头右侧 44x44): 图表切换 (折线/柱状各一副) / 明细 / 分享
const RP_ICON_LINE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 18L9.5 10l4 4.5L20 6" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const RP_ICON_BAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 19V11M12 19V5M19 19v-6" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>';
const RP_ICON_LIST = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4.5 6.5h2M4.5 12h2M4.5 17.5h2M10 6.5h9.5M10 12h9.5M10 17.5h9.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
const RP_ICON_SHARE = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="12" r="2.6"/><circle cx="17.5" cy="5.5" r="2.6"/><circle cx="17.5" cy="18.5" r="2.6"/><path d="M8.4 10.8l6.7-4M8.4 13.2l6.7 4"/></g></svg>';
const RP_ICON_FLT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16l-6 7v5.5l-4 2V13z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>';
const RP_ICON_CHART = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 19.5h16"/><path d="M6 16V9.5M11.5 16V5M17 16v-4.5"/></g></svg>';
const RP_ICON_BATCH = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4.5" width="16" height="15.5" rx="2.5"/><path d="M8 3.5v3.5M16 3.5v3.5M7.6 12.5l2.2 2.2 4.4-4.4"/></g></svg>';
const RP_X_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" fill="none"/></svg>';
const RP_CHK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const RP_CHK_OFF = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.6" fill="none" stroke="currentColor" stroke-width="2"/></svg>';

function pdate(s) {          // "YYYY-MM-DD" → 本地 Date (零点)
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
}
function isoD(d) {           // Date → "YYYY-MM-DD"
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
function mdShort(s) {        // "2026-10-21" → "10/21" (轴标/周段标)
  return `${+s.slice(5, 7)}/${+s.slice(8, 10)}`;
}

// 底装弹框 (.bk-sheet) 开合共用件: 开时把整栈抬到 tab 栏之上 (#push-stack.over,
// panes.css 的抬栈规矩), 收时别的框还开着就不落栈
function sheetOpen(sheet) {
  sheet.hidden = false;
  document.getElementById("push-stack").classList.add("over");
  requestAnimationFrame(() => sheet.classList.add("on"));
}
function sheetClose(sheet, after) {
  sheet.classList.remove("on");
  setTimeout(() => {
    sheet.hidden = true;
    const pane = sheet.parentElement;
    if (!pane || !pane.querySelector(".bk-sheet.on"))
      document.getElementById("push-stack").classList.remove("over");
    if (after) after();
  }, 260);
}
function sheetHtml(bodyHtml, footHtml, headTitle) {   // 弹框骨架 (头/身/脚;
  // 无题不铺头 — 动作/确认/筛选面板自带语境, 头行反而碍事)
  return '<div class="bs-mask"></div><div class="bs-panel">' +
    (headTitle
      ? `<div class="bs-head"><span>${headTitle}</span>` +
        `<button type="button" class="cm-x bs-x" aria-label="关闭">${RP_X_SVG}</button></div>`
      : "") +
    `<div class="bs-body">${bodyHtml}</div>` +
    (footHtml ? `<div class="bs-foot">${footHtml}</div>` : "") +
    "</div>";
}

// ---------- 范围机器 (报表/明细层/类别趋势页同一副语义) ----------
// st = { mode: "all"|"year"|"month"|"gran", gran: "quarter"|"week"|"day",
//        shift: 离当前段几步 (只往过去存, 0 = 当前段),
//        from/to: mode=all 的起止日 }

function repDefRange() {     // 全部档默认区间 = 账本最早一笔 ~ 今天
  let min = "";
  for (const e of entries)
    if (!e.deleted && e.date && (!min || e.date < min)) min = e.date;
  return [min || todayStr(), todayStr()];
}

function monthBounds(d) {    // d 所在月 → [月初, 月末]
  const s = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-01`;
  return [s, `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()}`];
}

function repRangeOf(st) {    // 口径状态 → [from, to] (含两端)
  const now = new Date();
  if (st.mode === "all") {
    const [a, b] = repDefRange();
    return [st.from || a, st.to || b];
  }
  if (st.mode === "year") {
    const y = now.getFullYear() - st.shift;
    return [`${y}-01-01`, `${y}-12-31`];
  }
  if (st.mode === "month") {
    const b = new Date(now.getFullYear(), now.getMonth() - st.shift, 1);
    return monthBounds(b);
  }
  if (st.gran === "day") {   // 日: 今天往回 shift 天, 单日区间
    const b = new Date(now.getFullYear(), now.getMonth(), now.getDate() - st.shift);
    const d = isoD(b);
    return [d, d];
  }
  if (st.gran === "week") {  // 周: 周一~周日 (含今天的周往回 shift 圈)
    const b = new Date(now.getFullYear(), now.getMonth(), now.getDate() - st.shift * 7);
    const s = new Date(b.getFullYear(), b.getMonth(), b.getDate() - (b.getDay() + 6) % 7);
    return [isoD(s), isoD(new Date(s.getFullYear(), s.getMonth(), s.getDate() + 6))];
  }
  // 季: 自然季 (1-3/4-6/7-9/10-12), shift = 往回几个季
  const now2 = new Date();
  const qAbs = (now2.getFullYear() * 4 + Math.floor(now2.getMonth() / 3)) - st.shift;
  const y = Math.floor(qAbs / 4), q = qAbs % 4;
  return [isoD(new Date(y, q * 3, 1)), isoD(new Date(y, q * 3 + 3, 0))];
}

function repSegLabel(st) {   // 选择器行里的段标签 (步进器中间那块)
  const [from, to] = repRangeOf(st);
  if (st.mode === "all") return `${from.replaceAll("-", "/")}~${to.replaceAll("-", "/")}`;
  if (st.mode === "year") return `${new Date().getFullYear() - st.shift}年`;
  if (st.mode === "month") {
    const d = new Date(new Date().getFullYear(), new Date().getMonth() - st.shift, 1);
    return `${d.getFullYear()}/${d.getMonth() + 1}`;
  }
  if (st.gran === "day") return `${from.replaceAll("-", "/")}`;
  if (st.gran === "week") return `${mdShort(from)}~${mdShort(to)}`;
  return `${mdShort(from)}~${mdShort(to)}`;   // 季 = 日期区间
}

function repSegText(st) {    // 段头文案里的段名 (`2026年10月，支出共计…`)
  const [from, to] = repRangeOf(st);
  if (st.mode === "all") return `${from.replaceAll("-", "/")}~${to.replaceAll("-", "/")}`;
  if (st.mode === "year") return `${new Date().getFullYear() - st.shift}年`;
  if (st.mode === "month") {
    const d = new Date(new Date().getFullYear(), new Date().getMonth() - st.shift, 1);
    return `${d.getFullYear()}年${d.getMonth() + 1}月`;
  }
  if (st.gran === "day") {
    const d = pdate(from);
    return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`;
  }
  if (st.gran === "week") return `${from.slice(0, 4)}/${mdShort(from)}~${mdShort(to)}`;
  const q = Math.floor(pdate(from).getMonth() / 3) + 1;
  return `${pdate(from).getFullYear()}年第${q}季度`;
}

// ---------- 筛选机器 (报表/明细层共用; 挖财高级筛选面板) ----------
// 存法: {cats: [类别全路径], tags: [标签], src: ["manual","cyc"]}; 空集 = 不筛。
// 类别选大类罩子类 (匹配 = 全等或大类/ 前缀); 来源 = 周期账按确定性 id
// "{规则}:{日子}" 认 (recurring.js 的入账约定), 其余算手工录入。

function bkFilterLoad() {
  const f = loadLS("bk-filter-v1", null);
  return { cats: new Set(f && f.cats || []),
           tags: new Set(f && f.tags || []),
           src: new Set(f && f.src && f.src.length ? f.src : ["manual", "cyc"]) };
}
function bkFilterSave(f) {
  saveLS("bk-filter-v1", { cats: [...f.cats], tags: [...f.tags],
                           src: [...(f.src.size ? f.src : ["manual", "cyc"])] });
}
function repHasFilter(f) {
  return f.cats.size > 0 || f.tags.size > 0 ||
         !(f.src.has("manual") && f.src.has("cyc"));
}
function repFilterMatch(e, f) {
  if (f.cats.size) {
    let hit = false;
    for (const c of f.cats)
      if (e.category === c || (e.category || "").startsWith(c + "/")) { hit = true; break; }
    if (!hit) return false;
  }
  if (f.tags.size && !(e.tags || []).some(t => f.tags.has(t))) return false;
  const isCyc = typeof e.id === "string" && e.id.includes(":");
  if (!f.src.has(isCyc ? "cyc" : "manual")) return false;
  return true;
}

// 类别全集 (筛选/选择类别页同一副): 树里有就按树 (大类下挂小类), 没有按
// 账本现搭; 输出 [{kind, name, subs: []}] ×2
function rpCatGroups() {
  const t = loadLS("bk-categories-v2", null);
  const pick = (kind, list) => (list || []).map(g => ({ kind, name: g.name, subs: (g.children || []).map(c => c.name || c) }));
  if (t && (t.expense || t.income))
    return [...pick("expense", t.expense), ...pick("income", t.income)];
  const seen = new Map();
  for (const e of entries) {
    if (e.deleted || !e.category) continue;
    const kind = e.kind === "income" ? "income" : "expense";
    const [top, sub] = e.category.split("/");
    if (!seen.has(kind + "|" + top)) seen.set(kind + "|" + top, { kind, name: top, subs: new Set() });
    if (sub) seen.get(kind + "|" + top).subs.add(sub);
  }
  return [...seen.values()].map(g => ({ kind: g.kind, name: g.name, subs: [...g.subs] }));
}
function rpAllTags() {       // 标签全集 = 账本里用过的
  const out = new Set();
  for (const e of entries) if (!e.deleted) for (const t of e.tags || []) out.add(t);
  return [...out].sort((a, b) => a.localeCompare(b, "zh"));
}

// ---------- 更多粒度菜单 (chips 第 4 槽): 内容区浮出 [季|周|日] ----------

function openGranMenu(pane, anchor, onPick, items, head) {
  const old = pane.querySelector(".rp-gmenu");
  if (old) { old.remove(); return; }   // 再点 = 收起
  const menu = document.createElement("div");
  menu.className = "rp-gmenu";
  menu.innerHTML = `<i>${head || "周期"}</i>` +
    (items || RP_GRAN).map(([g, n]) => `<button type="button" data-g="${g}">${n}</button>`).join("");
  pane.appendChild(menu);
  const r = anchor.getBoundingClientRect(), pr = pane.getBoundingClientRect();
  menu.style.left = Math.max(8, Math.min(r.left - pr.left - 40, pr.width - 130)) + "px";
  menu.style.top = (r.bottom - pr.top + 6) + "px";
  let away = null;    // 互相引用 (close 摘监听 ↔ away 调 close): let 先占名
  const close = () => { menu.remove(); document.removeEventListener("pointerdown", away, true); };
  away = ev => { if (!menu.contains(ev.target)) close(); };
  menu.addEventListener("click", ev => {
    const b = ev.target.closest("button[data-g]");
    if (!b) return;
    close();
    onPick(b.dataset.g);
  });
  setTimeout(() => document.addEventListener("pointerdown", away, true), 0);
}

// ---------- 日历选日 (全部档的起/止日期钮): 单月网格 + ‹› 翻月 ----------

function openRangeCal(pane, opts, onPick) {
  const sheet = document.createElement("div");
  sheet.className = "bk-sheet";
  let mon = (opts.init || todayStr()).slice(0, 7);
  let pick = opts.init || todayStr();
  sheet.innerHTML = sheetHtml(
    '<div class="month-nav rp-cal-nav">' +
    `<button type="button" class="rp-prev" aria-label="上月">${RP_CHEV_L}</button>` +
    '<span class="m-title rp-cal-title"></span>' +
    `<button type="button" class="rp-next" aria-label="下月">${RP_CHEV_R}</button></div>` +
    `<div class="bc-week">${WEEK.map(w => `<span>${w}</span>`).join("")}</div>` +
    '<div class="rp-cal-grid"></div>',
    '<button type="button" class="ghost" data-a="x">取消</button>' +
    '<button type="button" class="main" data-a="ok">确定</button>', opts.title || "选择日期");
  pane.appendChild(sheet);
  const grid = sheet.querySelector(".rp-cal-grid");
  const draw = () => {
    const [y, m] = mon.split("-").map(Number);
    sheet.querySelector(".rp-cal-title").textContent = `${y}年${m}月`;
    const first = new Date(y, m - 1, 1).getDay();
    const days = new Date(y, m, 0).getDate();
    let html = "";
    for (let i = 0; i < first; i++) html += '<div class="rp-cal-day blank"></div>';
    for (let d = 1; d <= days; d++) {
      const date = `${mon}-${pad(d)}`;
      html += `<button type="button" class="rp-cal-day${date === pick ? " on" : ""}" data-date="${date}">${d}</button>`;
    }
    grid.innerHTML = html;
  };
  grid.addEventListener("click", ev => {
    const b = ev.target.closest("button[data-date]");
    if (b) { pick = b.dataset.date; draw(); }
  });
  sheet.querySelector(".rp-cal-nav").addEventListener("click", ev => {
    const b = ev.target.closest("button");
    if (b) { mon = monthAdd(mon, b.classList.contains("rp-prev") ? -1 : 1); draw(); }
  });
  sheet.querySelector(".bs-foot").addEventListener("click", ev => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    sheetClose(sheet, () => { if (b.dataset.a === "ok") onPick(pick); sheet.remove(); });
  });
  sheet.querySelector(".bs-mask").addEventListener("click", () => sheetClose(sheet, () => sheet.remove()));
  sheet.querySelector(".bs-x").addEventListener("click", () => sheetClose(sheet, () => sheet.remove()));
  draw();
  sheetOpen(sheet);
}

// ---------- 高级筛选面板: [取消|高级筛选] + 行 (类别/标签/来源) + [重置|确定] ----------
// rows 参数裁行 (类别趋势页不带类别行 — 类别已是页面口径; 标签趋势页同理)。
// 确定 才落盘; 行里点进的选择类别/标签页直接改草稿, 回来面板行跟着亮。

let RP_FLT = null;           // 开着的那张筛选面板 (选择类别页回来要重铺它的行)

function openFilterSheet(pane, rows, onChange) {
  const draft = { cats: new Set(bkFilterLoad().cats), tags: new Set(bkFilterLoad().tags),
                  src: new Set(bkFilterLoad().src) };
  const sheet = document.createElement("div");
  sheet.className = "bk-sheet";
  sheet.innerHTML = sheetHtml(
    '<div class="rp-frows"></div>' +
    '<div class="rp-fsrc"><i>来源</i><div class="rp-fchips">' +
    '<button type="button" data-s="manual">手工录入</button>' +
    '<button type="button" data-s="cyc">周期账</button></div></div>',
    '<button type="button" class="ghost" data-a="reset">重置</button>' +
    '<button type="button" class="main" data-a="ok">确定</button>');
  pane.appendChild(sheet);
  const close = apply => {
    sheetClose(sheet, () => {
      sheet.remove();
      if (RP_FLT && RP_FLT.sheet === sheet) RP_FLT = null;
      if (apply) { bkFilterSave(draft); onChange(); }
    });
  };
  const rowLabel = (set, all) => set.size ? `${set.size}个` : all;
  const build = () => {
    let html = "";
    if (rows.cats)
      html += `<button type="button" class="rp-frow" data-row="cats"><span>类别</span>` +
        `<b>${rowLabel(draft.cats, "全部")}</b>${RP_CHEV_R}</button>`;
    if (rows.tags)
      html += `<button type="button" class="rp-frow" data-row="tags"><span>标签</span>` +
        `<b>${rowLabel(draft.tags, "全部")}</b>${RP_CHEV_R}</button>`;
    sheet.querySelector(".rp-frows").innerHTML = html;
    sheet.querySelectorAll(".rp-fchips button").forEach(
      b => b.classList.toggle("on", draft.src.has(b.dataset.s)));
  };
  sheet.addEventListener("click", ev => {
    const row = ev.target.closest("button[data-row]");
    if (row) {   // 类别/标签行 → 选择页 (草稿改在页里, 回来重铺 — 选页盖在
      const kind = row.dataset.row;   // 面板上头, 重铺在底下先做好, 收页即见)
      window.RP_PICK = { single: false, kind, title: kind === "cats" ? "选择类别" : "选择标签",
                         get: () => draft[kind],
                         set: v => { draft[kind] = v; build(); } };
      pushView("pick");
      return;
    }
    const chip = ev.target.closest(".rp-fchips button");
    if (chip) {
      const s = chip.dataset.s;
      draft.src.has(s) ? draft.src.delete(s) : draft.src.add(s);
      if (!draft.src.size) draft.src.add(s);   // 来源至少留一个 (全摘 = 没账可看)
      build();
      return;
    }
    const b = ev.target.closest(".bs-foot button");
    if (b) {
      if (b.dataset.a === "ok") { close(true); return; }
      draft.cats.clear(); draft.tags.clear(); draft.src = new Set(["manual", "cyc"]);
      build();
      return;
    }
    if (ev.target.closest(".bs-mask, .bs-x")) close(false);
  });
  RP_FLT = { sheet, rebuild: build };
  build();
  sheetOpen(sheet);
}

// ---------- 动作面板 (排行行点按): [趋势统计|账单明细|取消] ----------

function openActSheet(pane, title, actions, onPick) {
  const sheet = document.createElement("div");
  sheet.className = "bk-sheet rp-act-sheet";
  sheet.innerHTML = sheetHtml(
    `<div class="rp-act-t">${esc(title)}</div>` +
    actions.map(([k, n]) => `<button type="button" class="rp-act" data-k="${k}">${n}</button>`).join("") +
    '<button type="button" class="rp-act rp-act-x">取消</button>', "");
  pane.appendChild(sheet);
  const close = pick => sheetClose(sheet, () => { sheet.remove(); if (pick) onPick(pick); });
  sheet.addEventListener("click", ev => {
    const b = ev.target.closest("button.rp-act");
    if (b) { close(b.classList.contains("rp-act-x") ? null : b.dataset.k); return; }
    if (ev.target.closest(".bs-mask, .bs-x")) close(null);
  });
  sheetOpen(sheet);
}

// ---------- 分享面板: [隐藏金额 开关|取消|保存图片|分享] ----------
// posterFn(hideAmt) → 海报数据 (report-shot 的口径); 无预览 (挖财同款)。

function openShareSheet(pane, posterFn) {
  const sheet = document.createElement("div");
  sheet.className = "bk-sheet";
  let hideAmt = false;
  sheet.innerHTML = sheetHtml(
    '<div class="rp-share-tg"><span>隐藏金额</span><button type="button" class="rp-sw" ' +
    'role="switch" aria-checked="false" aria-label="隐藏金额"><i></i></button></div>',
    '<button type="button" class="ghost" data-a="x">取消</button>' +
    '<button type="button" class="ghost" data-a="save">保存图片</button>' +
    '<button type="button" class="main" data-a="share">分享</button>', "分享");
  pane.appendChild(sheet);
  const emit = async mode => {
    const rep = posterFn(hideAmt);
    if (!rep) return;
    const blob = await new Promise(res => buildReportCanvas(rep).toBlob(res, "image/png"));
    if (!blob) return;
    const file = new File([blob], "报表.png", { type: "image/png" });
    if (mode === "share" && navigator.canShare && navigator.canShare({ files: [file] })) {
      try { await navigator.share({ files: [file] }); } catch (_e) { /* 半路收了 */ }
      return;
    }
    const a = document.createElement("a");   // 保存 (分享单里也有「存储图像」)
    a.href = URL.createObjectURL(blob);
    a.download = `报表-${curMonth()}.png`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  };
  sheet.addEventListener("click", ev => {
    if (ev.target.closest(".rp-share-tg")) {
      hideAmt = !hideAmt;
      const sw = sheet.querySelector(".rp-sw");
      sw.classList.toggle("on", hideAmt);
      sw.setAttribute("aria-checked", hideAmt);
      return;
    }
    const b = ev.target.closest(".bs-foot button");
    if (b) {
      if (b.dataset.a === "x") { sheetClose(sheet, () => sheet.remove()); return; }
      emit(b.dataset.a);
      return;
    }
    if (ev.target.closest(".bs-mask, .bs-x")) sheetClose(sheet, () => sheet.remove());
  });
  sheetOpen(sheet);
}

// ---------- 数据计算 (口径 → 段落用的序列/分组) ----------

function repScopeList(st, flt) {  // 口径+筛选 → 账目列表 (新→旧)
  const [from, to] = repRangeOf(st);
  const out = [];
  for (const e of entries)
    if (!e.deleted && e.date >= from && e.date <= to && repFilterMatch(e, flt)) out.push(e);
  return out.sort((a, b) => (b.date + (b.time || "")).localeCompare(a.date + (a.time || "")));
}

// 趋势序列: 跨度 ≤ 70 天按日分桶, 否则按月 (挖财月档图表 = 日粒度,
// 全部档跨年 = 月粒度); 桶带收/支双值, 三种段 (支/收/结余) 各取各的
function repBuckets(from, to) {
  const days = Math.round((pdate(to) - pdate(from)) / 86400000) + 1;
  const monthly = days > 70;
  const map = new Map();     // key → {key, label, full, inc, exp, n}
  let d = pdate(from);
  const end = pdate(to);
  while (d <= end) {
    if (monthly) {
      const key = `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
      map.set(key, { key, label: `${d.getMonth() + 1}月`, full: `${d.getFullYear()}年${d.getMonth() + 1}月`,
                     inc: 0, exp: 0, n: 0 });
      d = new Date(d.getFullYear(), d.getMonth() + 1, 1);
    } else {
      const key = isoD(d);
      map.set(key, { key, label: String(d.getDate()), full: `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`,
                     inc: 0, exp: 0, n: 0 });
      d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1);
    }
  }
  return { monthly, buckets: map };
}
function bucketFill(bm, list) {
  for (const e of list) {
    const b = bm.buckets.get(e.date) || bm.buckets.get((e.date || "").slice(0, 7));
    if (!b) continue;
    if (e.kind === "income") b.inc += e.amount; else b.exp += e.amount;
    b.n++;
  }
  return [...bm.buckets.values()];
}
function bucketVal(b, kind) {
  return kind === "income" ? b.inc : kind === "expense" ? b.exp : b.inc - b.exp;
}

// 维度分组: top = 大类 / sub = 全路径 / tag = 标签 (多标签笔在各标签各记
// 一次); 无标签伪行退役 (2026-10-22 用户令「标签支出不显示无标签」) —
// 标签维度只排真标签, 无标签笔不掺进任何段 (支出/收入/结余同口径)
function repDimRows(list, dim, kind) {
  const want = kind === "income" ? "income" : "expense";
  const rows = [];           // [{name, amt, n, inc, exp}]
  const byName = new Map();
  const add = (name, e) => {
    let r = byName.get(name);
    if (!r) { r = { name, amt: 0, n: 0, inc: 0, exp: 0 }; byName.set(name, r); rows.push(r); }
    if (e.kind === "income") { r.inc += e.amount; r.amt += e.amount; }
    else { r.exp += e.amount; r.amt += e.amount; }
    r.n++;
  };
  for (const e of list) {
    if (e.kind !== want) continue;
    if (dim === "tag") {
      if (e.tags && e.tags.length) for (const t of e.tags) add(t, e);
    } else if (dim === "top") add(String(e.category || "其他").split("/")[0], e);
    else add(String(e.category || "其他"), e);
  }
  rows.sort((a, b) => b.amt - a.amt);
  return rows;
}

// ---------- 图表 (SVG) ----------

// 趋势折线/柱状: 签名轴 (结余可负), 点按 = 游标 (竖线+圆点+顶部两行浮标);
// opts.h/opts.pt = 明细层迷你图的矮个版 (不带游标头顶留白)
function trendSvg(buckets, kind, type, opts = {}) {
  const W = 340, H = opts.h || 200, PL = 34, PR = 12, PT = opts.pt || 30, PB = 20;
  const iw = W - PL - PR, ih = H - PT - PB;
  const color = RP_KIND_COLOR[kind];
  const vs = buckets.map(b => bucketVal(b, kind));
  const hi = Math.max(0.01, ...vs), lo = Math.min(0, ...vs);
  const y = v => PT + ih - ((v - lo) / (hi - lo || 1)) * ih;
  const x = i => PL + (buckets.length <= 1 ? iw / 2 : (i / (buckets.length - 1)) * iw);
  const y0 = y(0);
  let inner = "";
  if (type === "bar") {
    const bw = Math.max(3, Math.min(22, iw / buckets.length * 0.52));
    buckets.forEach((b, i) => {
      const v = vs[i];
      if (!v) return;
      const by = y(v);
      inner += `<rect x="${(x(i) - bw / 2).toFixed(1)}" y="${Math.min(by, y0).toFixed(1)}" ` +
        `width="${bw.toFixed(1)}" height="${Math.max(1.5, Math.abs(y0 - by)).toFixed(1)}" ` +
        `rx="1.5" fill="${color}"${v < 0 ? ' opacity=".45"' : ""}/>`;
    });
  } else {
    const pts = buckets.map((b, i) => `${x(i).toFixed(1)},${y(vs[i]).toFixed(1)}`);
    if (vs.some(v => v !== 0))
      inner += `<path d="M${pts[0]}L${pts.join("L")}" fill="none" stroke="${color}" stroke-width="2.4" ` +
        `stroke-linecap="round" stroke-linejoin="round"/>` +
        `<path d="M${pts[0]}L${pts.join("L")}L${x(buckets.length - 1).toFixed(1)},${y0.toFixed(1)}` +
        `L${x(0).toFixed(1)},${y0.toFixed(1)}Z" fill="${color}" opacity=".08"/>`;
    if (buckets.length <= 32)
      buckets.forEach((b, i) => {
        if (vs[i] === 0) return;
        inner += `<circle cx="${x(i).toFixed(1)}" cy="${y(vs[i]).toFixed(1)}" r="2.6" fill="#fff" ` +
          `stroke="${color}" stroke-width="1.8"/>`;
      });
  }
  // 轴: 零线 + 两条淡刻度 (带轴标), x 轴取 4 个刻度
  let axis = `<line x1="${PL}" y1="${y0.toFixed(1)}" x2="${W - PR}" y2="${y0.toFixed(1)}" stroke="#ECECEC" stroke-width="1"/>`;
  for (const f of [1, 0.5]) {
    const v = lo + (hi - lo) * f, yy = y(v);
    if (Math.abs(yy - y0) < 14) continue;
    axis += `<line x1="${PL}" y1="${yy.toFixed(1)}" x2="${W - PR}" y2="${yy.toFixed(1)}" stroke="#F2F2F2"/>` +
      `<text x="${PL - 5}" y="${(yy + 3).toFixed(1)}" text-anchor="end" class="ax">${lgAmt(v)}</text>`;
  }
  const ticks = buckets.length <= 1 ? [0] :
    [...new Set([0, Math.floor((buckets.length - 1) / 3), Math.floor((buckets.length - 1) * 2 / 3), buckets.length - 1])];
  for (const i of ticks)
    axis += `<text x="${x(i).toFixed(1)}" y="${H - 5}" text-anchor="middle" class="ax">${buckets[i].label}</text>`;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="趋势图">` +
    `<g class="rp-scrub" opacity="0"><line y1="${PT - 4}" y2="${H - PB}" stroke="#999" stroke-dasharray="3 3"/>` +
    `<circle r="4" fill="${color}" stroke="#fff" stroke-width="1.6"/></g>${axis}${inner}</svg>`;
}

// 游标接线: 点按落在最近数据点上 (拖拽不跟手 — 只认单点, 挖财实测)
function bindScrub(container, buckets, kind) {
  const svg = container.querySelector("svg");
  const scrub = svg && svg.querySelector(".rp-scrub");
  const tip = container.querySelector(".rp-tip");
  if (!svg || !scrub || !buckets.length) return;
  const xs = i => {
    const W = 340, PL = 34, PR = 12, iw = W - PL - PR;
    return buckets.length <= 1 ? PL + iw / 2 : PL + (i / (buckets.length - 1)) * iw;
  };
  container.addEventListener("click", ev => {
    const r = svg.getBoundingClientRect();
    const fx = ((ev.clientX - r.left) / r.width) * 340;
    let best = 0, bd = 1e9;
    buckets.forEach((b, i) => {
      const d = Math.abs(xs(i) - fx);
      if (d < bd) { bd = d; best = i; }
    });
    const b = buckets[best], v = bucketVal(b, kind);
    const line = scrub.querySelector("line"), dot = scrub.querySelector("circle");
    line.setAttribute("x1", xs(best)); line.setAttribute("x2", xs(best));
    dot.setAttribute("cx", xs(best));
    const y = 30 + 150 * (1 - (v - Math.min(0, ...buckets.map(x => bucketVal(x, kind)))) /
      (Math.max(0.01, ...buckets.map(x => bucketVal(x, kind))) - Math.min(0, ...buckets.map(x => bucketVal(x, kind))) || 1));
    dot.setAttribute("cy", y);
    scrub.setAttribute("opacity", "1");
    tip.hidden = false;
    tip.innerHTML = `<i>${esc(b.full)}</i><b>${v < 0 ? "-" : ""}${lgAmt(Math.abs(v))}</b>`;
    const px = (xs(best) / 340) * r.width;
    tip.style.left = Math.max(0, Math.min(px - tip.offsetWidth / 2, r.width - tip.offsetWidth)) + "px";
  });
}

// 饼图 (静态 — 挖财饼无交互, 交互全在排行行): 环形 + 白缝 + 圆心两行
function pieSvg(rows, kind, total) {
  const C = 120, RO = 100, RI = 66;
  const parts = rows.filter(r => r.amt > 0);
  let inner = "";
  if (!parts.length || !total) {
    inner = `<circle cx="${C}" cy="${C}" r="${(RO + RI) / 2}" fill="none" stroke="#ECECEC" stroke-width="${RO - RI}"/>`;
  } else {
    let a = -Math.PI / 2;
    parts.forEach((r, i) => {
      const span = (r.amt / total) * Math.PI * 2;
      const a2 = a + span;
      const large = span > Math.PI ? 1 : 0;
      const p = (rad, ang) => `${(C + rad * Math.cos(ang)).toFixed(2)} ${(C + rad * Math.sin(ang)).toFixed(2)}`;
      inner += `<path d="M${p(RO, a)}A${RO} ${RO} 0 ${large} 1 ${p(RO, a2)}L${p(RI, a2)}` +
        `A${RI} ${RI} 0 ${large} 0 ${p(RI, a)}Z" fill="${RP_COLORS[i % RP_COLORS.length]}" ` +
        `stroke="#fff" stroke-width="2"/>`;
      a = a2;
    });
  }
  const lb = kind === "income" ? "总收入" : kind === "balance" ? "总结余" : "总支出";
  return `<svg viewBox="0 0 240 240" role="img" aria-label="饼图">${inner}` +
    `<text x="${C}" y="${C - 4}" text-anchor="middle" class="pc-l">${lb}</text>` +
    `<text x="${C}" y="${C + 18}" text-anchor="middle" class="pc-v">${lgAmt(total)}</text></svg>`;
}

// 流向箱 (桑基式): dir=in = 类别带在左汇到右总额; dir=out = 左总额散到右类别带。
// 带高按份额摊, 下限 18px (塞不下标签), 撑超列高就整体等比压 (保底 9px);
// 总额带按份额竖切给每条流, 带与切片用贝塞尔连成飘带; 标签贴带旁两行。
function flowBoxSvg(rows, total, dir, headLabel) {
  const W = 340, H = 156, BW = 22, GAP = 6, PAD = 8;
  const all = rows.filter(r => r.amt > 0);
  const parts = all.slice(0, 6);
  const rest = all.slice(6);
  if (rest.length)
    parts.push({ name: "其他", amt: rest.reduce((s, r) => s + r.amt, 0) });
  if (!parts.length || !total)
    return `<div class="rp-fbox"><div class="rp-fbox-t">${headLabel}流向</div><div class="rp-fbox-empty">暂无数据</div></div>`;
  const colH = H - PAD * 2;
  const vh = parts.map(r => Math.max(18, (r.amt / total) * colH));
  const vTot = vh.reduce((s, h) => s + h, 0) + GAP * (parts.length - 1);
  const k = vTot > colH ? (colH - GAP * (parts.length - 1)) /
    (vTot - GAP * (parts.length - 1)) : 1;
  const bands = [];
  let y = PAD;
  parts.forEach((r, i) => { bands.push({ ...r, y, h: Math.max(9, vh[i] * k) }); y += Math.max(9, vh[i] * k) + GAP; });
  const xl = dir === "in" ? 4 : W - 4 - BW;        // 多头带那侧
  const xr = dir === "in" ? W - 4 - BW : 4;        // 总额带那侧
  const tY = PAD + colH * 0.16, tH = colH * 0.68;
  let svg = `<rect x="${xr}" y="${tY}" width="${BW}" height="${tH}" rx="3" fill="#CACACC"/>`;
  let labels = "";
  let cu = 0;
  // 飘带两端的 x: 各贴自己那侧色块的贴线边 (in: 类别带右缘 → 总额带左缘;
  // out 镜像: 类别带左缘 → 总额带右缘 — 2.0 导航重排批修, 之前 out 没镜像,
  // 飘带两头各插进色带 22px, 曲线与两边色块错位)
  const x1 = dir === "in" ? 4 + BW : W - 4 - BW, x2 = dir === "in" ? W - 4 - BW : 4 + BW;
  const c1 = x1 + (x2 - x1) * 0.45, c2 = x2 - (x2 - x1) * 0.45;
  bands.forEach((b, i) => {
    const c = RP_COLORS[i % RP_COLORS.length];
    const sY = tY + tH * (cu / total), sH = tH * (b.amt / total);
    cu += b.amt;
    svg += `<rect x="${xl}" y="${b.y.toFixed(1)}" width="${BW}" height="${b.h.toFixed(1)}" rx="3" fill="${c}"/>`;
    svg += `<path d="M${x1} ${b.y.toFixed(1)}C${c1} ${b.y.toFixed(1)},${c2} ${sY.toFixed(1)},` +
      `${x2} ${sY.toFixed(1)}L${x2} ${(sY + sH).toFixed(1)}C${c2} ${(sY + sH).toFixed(1)},` +
      `${c1} ${(b.y + b.h).toFixed(1)},${x1} ${(b.y + b.h).toFixed(1)}Z" fill="${c}" opacity=".28"/>`;
    const tx = dir === "in" ? xl + BW + 7 : xl - 7;
    const anchor = dir === "in" ? "start" : "end";
    labels += `<text x="${tx}" y="${(b.y + 9).toFixed(1)}" text-anchor="${anchor}" class="fb-n">${esc(b.name)}</text>` +
      `<text x="${tx}" y="${(b.y + 21).toFixed(1)}" text-anchor="${anchor}" class="fb-v">${lgAmt(b.amt)}</text>`;
  });
  const ttx = dir === "in" ? xr - 7 : xr + BW + 7;
  const ta = dir === "in" ? "end" : "start";
  labels += `<text x="${ttx}" y="${(tY + tH / 2 - 2).toFixed(1)}" text-anchor="${ta}" class="fb-n">${headLabel}</text>` +
    `<text x="${ttx}" y="${(tY + tH / 2 + 13).toFixed(1)}" text-anchor="${ta}" class="fb-v">${lgAmt(total)}</text>`;
  return `<div class="rp-fbox"><div class="rp-fbox-t">${headLabel}流向</div>` +
    `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${headLabel}流向">${svg}${labels}</svg></div>`;
}

// ---------- 排行行 (默认 3 行 + 点击展开/收起; ≤3 行无折叠器) ----------

// rows: [{name, amt, n, pct, tail}] — tail = 结余行的「收 x 支 y」/趋势日行的笔数
function ranksHtml(rows, open) {
  const shown = open ? rows : rows.slice(0, 3);
  let html = rows.length ? "" : '<div class="rp-ranks-e">暂无数据</div>';
  for (const r of shown) {
    const neg = r.amt < 0;
    html += `<button type="button" class="rp-rank" data-rk="${esc(r.key || r.name)}">` +
      `<span class="rk-nm">${esc(r.name)}</span>` +
      `<b class="rk-a${neg ? " neg" : ""}">${neg ? "-" : ""}${lgAmt(Math.abs(r.amt))}</b>` +
      (r.tail ? `<span class="rk-m">${esc(r.tail)}</span>`
              : `<span class="rk-m">${r.n}笔</span>`) +
      (r.pct != null ? `<span class="rk-p">${r.pct}</span>` : "") +
      "</button>";
  }
  if (rows.length > 3)
    html += `<button type="button" class="rp-xp" data-xp="1">${open ? "点击收起" : "点击展开"}</button>`;
  return html;
}

// ---------- 头部共用件 (报表页/明细层同一副: chips + 选择器行 + 筛选钮) ----------

function repSelHtml(st) {   // 选择器行 (全部 = 起止两枚日期钮, 其余 = ‹ 段 ›)
  if (st.mode === "all") {
    const [a, b] = [st.from || repDefRange()[0], st.to || repDefRange()[1]];
    return `<div class="rp-dates">` +
      `<button type="button" class="rp-date" data-end="from">${a.replaceAll("-", "/")}</button><span>~</span>` +
      `<button type="button" class="rp-date" data-end="to">${b.replaceAll("-", "/")}</button></div>`;
  }
  return '<div class="month-nav rp-step">' +
    `<button type="button" class="rp-prev" aria-label="早一段">${RP_CHEV_L}</button>` +
    '<span class="m-title"></span>' +
    `<button type="button" class="rp-next" aria-label="晚一段">${RP_CHEV_R}</button></div>`;
}

function repSelSync(selIn, st) {   // 铺选择器行 + 段标签/步进态 (两页 refresh 都走这)
  selIn.innerHTML = repSelHtml(st);
  if (st.mode !== "all") {
    const step = selIn.querySelector(".rp-step");
    step.querySelector(".m-title").textContent = repSegLabel(st);
    step.querySelector(".rp-next").disabled = st.shift <= 0;   // 步数只往过去存
  }
}

function bindRepSel(pane, selEl, st, onChange) {   // 起止日期钮 (日历选日) / ‹ › 步进
  selEl.addEventListener("click", e => {
    if (st.mode === "all") {
      const d = e.target.closest("button.rp-date");
      if (!d) return;
      openRangeCal(pane, { title: d.dataset.end === "from" ? "起始日期" : "结束日期",
                           init: d.textContent.replaceAll("/", "-") }, pick => {
        const other = d.dataset.end === "from" ? (st.to || repDefRange()[1]) : (st.from || repDefRange()[0]);
        if (d.dataset.end === "from") { st.from = pick < other ? pick : other; st.to = pick < other ? other : pick; }
        else { st.to = pick > other ? pick : other; st.from = pick > other ? other : pick; }
        onChange();
      });
      return;
    }
    const nav = e.target.closest("button");
    if (!nav || !nav.classList.contains("rp-prev") && !nav.classList.contains("rp-next")) return;
    const next = st.shift + (nav.classList.contains("rp-prev") ? 1 : -1);
    if (next < 0) return;       // › 到当前段为止 (只往过去翻)
    st.shift = next; onChange();
  });
}

function bindRepChips(pane, chipsEl, st, onChange) {   // chips [全部|年|月|更多]
  chipsEl.addEventListener("click", e => {
    const b = e.target.closest("button[data-mode]");
    if (!b) return;
    if (b.dataset.mode === "gran") {   // 更多 = 粒度菜单 (选中后第 4 槽改叫粒度名)
      openGranMenu(pane, b, g => {
        st.mode = "gran"; st.gran = g; st.shift = 0; onChange();
      });
      return;
    }
    if (b.dataset.mode === st.mode) return;
    st.mode = b.dataset.mode; st.shift = 0;   // 换口径从头数
    onChange();
  });
}

function repChipsSync(chipsEl, st) {   // 亮灯 + 第 4 槽粒度名 (gran 档第 4 槽是它亮)
  const granName = (RP_GRAN.find(g => g[0] === st.gran) || ["", "更多"])[1];
  chipsEl.querySelectorAll("button").forEach(b => {
    b.classList.toggle("on", st.mode === "gran" ? b.dataset.mode === "gran"
      : b.dataset.mode === st.mode);
    if (b.dataset.mode === "gran") b.textContent = st.mode === "gran" ? granName : "更多";
  });
}

function repFltBadge(btn) {    // 筛选钮角标: 活着的筛选项数 (类别/标签/来源各记 1)
  const f = bkFilterLoad();
  const b = btn.querySelector(".rp-flt-n");
  b.hidden = !repHasFilter(f);
  b.textContent = String((f.cats.size ? 1 : 0) + (f.tags.size ? 1 : 0) +
                          (f.src.has("manual") && f.src.has("cyc") ? 0 : 1));
}

// ---------- 报表页 ----------

const RP_LIVE = [];          // 开着的报表族层 (bk-render 跟着重铺; 拆了摘)
const RP_TABS = [["trend", "趋势"], ["top", "大类"], ["sub", "小类"], ["tag", "标签"]];
const RP_SECS = {   // 每 tab 的段纵叠 (构成按维度而异 — 挖财终版核实)
  trend: [{ k: "expense", t: "支出趋势" }, { k: "income", t: "收入趋势" }, { k: "balance", t: "结余趋势" }],
  top: [{ k: "expense", t: "大类支出" }, { k: "income", t: "大类收入" }, { k: "flow", t: "大类流向" }],
  sub: [{ k: "expense", t: "小类支出" }, { k: "income", t: "小类收入" }, { k: "flow", t: "小类流向" }],
  tag: [{ k: "expense", t: "标签支出" }, { k: "income", t: "标签收入" }, { k: "balance", t: "标签结余" }],
};

function renderStatsView(target) {
  const pane = target.parentElement;
  const q = s => target.querySelector(s);
  // 趋势默认柱状 (2026-10-22 用户令「报表的趋势改成柱状图」), 折线留方块钮
  // 手切; 落盘键 v2→v3 — save 是全量落盘, 老键存过 line 默认会盖住新默认
  const saved = loadLS("bk-report-v3", null) || {};
  const st = { mode: "month", gran: "day", shift: 0, from: "", to: "",
               dim: "trend", ...saved,
               chart: { expense: "bar", income: "bar", balance: "bar", ...(saved.chart || {}) } };
  const save = () => saveLS("bk-report-v3", st);
  const secOpen = { expense: false, income: false, balance: false, flow: false };
  let secData = [];           // 段数据缓存 (行点按 → 动作面板要回查类别/桶)

  target.innerHTML =
    '<div class="rp-head">' +
      '<div class="rp-bar"><div class="lg-chips rp-chips" role="group" aria-label="统计口径">' +
        '<button type="button" data-mode="all">全部</button>' +
        '<button type="button" data-mode="year">年</button>' +
        '<button type="button" data-mode="month">月</button>' +
        '<button type="button" data-mode="gran">更多</button>' +
      '</div></div>' +
      '<div class="rp-sel"><div class="rp-sel-in"></div>' +
        '<button type="button" class="rp-flt" aria-label="高级筛选">' + RP_ICON_FLT +
        '<i class="rp-flt-n" hidden></i></button></div>' +
      '<div class="rp-tabs" role="tablist">' +
        RP_TABS.map(([d, n]) => `<button type="button" role="tab" data-dim="${d}">${n}</button>`).join("") +
      '</div>' +
    '</div>' +
    '<div class="rp-body"></div>';

  const fltBtn = q(".rp-flt");

  // 段 HTML: 段头 (两行文案 + 方块) + 图 (折线/柱状/饼/流向箱) + 排行/日行
  function sectionHtml(sec, list, from, to) {
    const seg = repSegText(st);
    let sub = "", squares = "", chart = "", ranks = "", extra = "";
    if (st.dim === "trend") {
      const bm = bucketFill(repBuckets(from, to), list);
      const v = k => bm.reduce((s, b) => s + bucketVal(b, k), 0);
      const nOf = k => list.filter(e => k === "balance" || e.kind === k).length;
      if (sec.k === "balance") sub = `${seg}，总结余${v("balance") < 0 ? "-" : ""}${lgAmt(Math.abs(v("balance")))}`;
      else sub = `${seg}，${sec.k === "expense" ? "支出" : "收入"}共计${nOf(sec.k)}笔，` +
        `总${sec.k === "expense" ? "支出" : "收入"}${lgAmt(v(sec.k))}`;
      squares = `<button type="button" data-act="chart" aria-label="图表切换">${
        st.chart[sec.k] === "line" ? RP_ICON_BAR : RP_ICON_LINE}</button>` +
        `<button type="button" data-act="detail" aria-label="明细">${RP_ICON_LIST}</button>` +
        `<button type="button" data-act="share" aria-label="分享">${RP_ICON_SHARE}</button>`;
      chart = `<div class="rp-chart" data-sk="${sec.k}">${trendSvg(bm, sec.k, st.chart[sec.k])}` +
        `<div class="rp-tip" hidden></div></div>`;
      const rows = bm.filter(b => bucketVal(b, sec.k) !== 0)
        .sort((a, b) => Math.abs(bucketVal(b, sec.k)) - Math.abs(bucketVal(a, sec.k)))
        .map(b => {
          const val = bucketVal(b, sec.k);
          return { name: b.label, amt: val, key: b.key,
                   tail: sec.k === "balance"
                     ? `收 ${lgAmt(b.inc)} 支 ${lgAmt(b.exp)}` : `${b.n}笔` };
        });
      ranks = `<div class="rp-ranks">${ranksHtml(rows, secOpen[sec.k])}</div>`;
      secData.push({ kind: sec.k, buckets: bm, rows,
                     monthly: Math.round((pdate(to) - pdate(from)) / 86400000) > 70 });
    } else if (sec.k === "flow") {
      const inc = repDimRows(list, st.dim, "income"), exp = repDimRows(list, st.dim, "expense");
      sub = `收入 ${lgAmt(inc.reduce((s, r) => s + r.amt, 0))}<br>支出 ${lgAmt(exp.reduce((s, r) => s + r.amt, 0))}`;
      squares = `<button type="button" class="rp-fbtn" data-act="flowmon">逐月流向</button>` +
        `<button type="button" data-act="share" aria-label="分享">${RP_ICON_SHARE}</button>`;
      chart = `<div class="rp-flows">${flowBoxSvg(inc, inc.reduce((s, r) => s + r.amt, 0), "in", "收入")}` +
        `${flowBoxSvg(exp, exp.reduce((s, r) => s + r.amt, 0), "out", "支出")}</div>`;
      secData.push({ kind: "flow" });
    } else {
      const rows = repDimRows(list, st.dim, sec.k);
      const total = rows.reduce((s, r) => s + r.amt, 0);
      let disp;               // 排行行的展示态 (展开/收起重铺直接用它)
      if (sec.k === "balance") {
        const nets = tagNets(list);
        sub = `${seg}，总结余${nets.total < 0 ? "-" : ""}${lgAmt(Math.abs(nets.total))}`;
        chart = "";
        disp = nets.rows.map(r => ({ name: r.name, amt: r.net, key: r.name,
          tail: `收 ${lgAmt(r.inc)} 支 ${lgAmt(r.exp)}` }));
      } else {
        sub = `${seg}，${sec.k === "expense" ? "支出" : "收入"}共计${rows.reduce((s, r) => s + r.n, 0)}笔，` +
          `总${sec.k === "expense" ? "支出" : "收入"}${lgAmt(total)}`;
        chart = `<div class="rp-pie">${pieSvg(rows, sec.k, total)}</div>`;
        disp = rows.map(r => ({ name: r.name, amt: r.amt, n: r.n,
          key: r.name, pct: total ? (r.amt / total * 100).toFixed(2) + "%" : "" }));
      }
      ranks = `<div class="rp-ranks">${ranksHtml(disp, secOpen[sec.k])}</div>`;
      squares = `<button type="button" data-act="detail" aria-label="明细">${RP_ICON_LIST}</button>` +
        `<button type="button" data-act="share" aria-label="分享">${RP_ICON_SHARE}</button>`;
      secData.push({ kind: sec.k, rows: disp });
    }
    return `<section class="rp-sec" data-sk="${sec.k}">` +
      `<div class="rp-sh"><div class="rp-t"><b>${sec.t}</b><span class="rp-sub">${sub}</span></div>` +
      `<div class="rp-sq">${squares}</div></div>${chart}${ranks}${extra}</section>`;
  }

  // 标签结余行 (标签维度第三段): 名 | 净额 | 收 x 支 y
  function tagNets(list) {
    const m = new Map();
    const add = (name, e) => {
      let r = m.get(name);
      if (!r) { r = { name, net: 0, inc: 0, exp: 0 }; m.set(name, r); }
      if (e.kind === "income") { r.inc += e.amount; r.net += e.amount; }
      else { r.exp += e.amount; r.net -= e.amount; }
    };
    for (const e of list) {          // 无标签不入结余 (同 repDimRows 口径)
      if (e.tags && e.tags.length) for (const t of e.tags) add(t, e);
    }
    const rows = [...m.values()].sort((a, b) => Math.abs(b.net) - Math.abs(a.net));
    return { rows, total: rows.reduce((s, r) => s + r.net, 0) };
  }

  function bodyHtml() {       // 当前维度 → 段纵叠
    const [from, to] = repRangeOf(st);
    const list = repScopeList(st, bkFilterLoad());
    secData = [];
    return RP_SECS[st.dim].map(sec => sectionHtml(sec, list, from, to)).join("");
  }

  function refresh(keepScroll) {
    const y = keepScroll ? target.scrollTop : 0;
    repChipsSync(q(".rp-chips"), st);
    repSelSync(q(".rp-sel-in"), st);
    target.querySelectorAll(".rp-tabs button").forEach(
      b => b.classList.toggle("on", b.dataset.dim === st.dim));
    repFltBadge(fltBtn);
    q(".rp-body").innerHTML = bodyHtml();
    q(".rp-body").querySelectorAll(".rp-chart").forEach(c => {
      const sd = secData.find(s => s.kind === c.dataset.sk);
      if (sd) bindScrub(c, sd.buckets, sd.kind);
    });
    target.scrollTop = y;
  }

  // ---- 头部事件: chips / 选择器 / 筛选 / 维度 tab (chips·选择器·筛选 = 共用件) ----
  bindRepChips(pane, q(".rp-chips"), st, () => { save(); refresh(false); });
  bindRepSel(pane, q(".rp-sel"), st, () => { save(); refresh(false); });
  fltBtn.addEventListener("click", () =>
    openFilterSheet(pane, { cats: true, tags: true }, () => refresh(true)));
  q(".rp-tabs").addEventListener("click", e => {
    const b = e.target.closest("button[data-dim]");
    if (!b || b.dataset.dim === st.dim) return;
    st.dim = b.dataset.dim; save(); refresh(false);
  });

  // ---- 段内事件 (委托): 方块 / 排行行 / 日行 / 展开 ----
  q(".rp-body").addEventListener("click", e => {
    const sq = e.target.closest(".rp-sq button, .rp-fbtn");
    if (sq) {
      const sec = sq.closest(".rp-sec"), sk = sec.dataset.sk;
      const act = sq.dataset.act;
      if (act === "chart") {           // 折线↔柱状 (即切即重绘, 各段各记)
        st.chart[sk] = st.chart[sk] === "line" ? "bar" : "line";
        save(); refresh(true);
      } else if (act === "detail") {   // 携口径跳明细层
        window.LG_HANDOFF = { mode: st.mode, gran: st.gran, shift: st.shift,
                              from: st.from, to: st.to };
        pushView("ledger");
      } else if (act === "share") {
        openShareSheet(pane, hide => reportPoster(hide));
      } else if (act === "flowmon") {  // 逐月流向 → 推入页 (月步进 + 品名胶囊)
        window.FM = { dim: st.dim };
        pushView("flow-month");
      }
      return;
    }
    const xp = e.target.closest("button.rp-xp");
    if (xp) {                          // 折叠器: 只重铺这一段的排行
      const sec = xp.closest(".rp-sec");
      secOpen[sec.dataset.sk] = !secOpen[sec.dataset.sk];
      const sd = secData.find(s => s.kind === sec.dataset.sk);
      const box = sec.querySelector(".rp-ranks");
      if (sd && sd.rows) box.innerHTML = ranksHtml(sd.rows, secOpen[sec.dataset.sk]);
      return;
    }
    const row = e.target.closest("button.rp-rank");
    if (!row) return;
    const sec = row.closest(".rp-sec");
    const sd = secData.find(s => s.kind === sec.dataset.sk);
    if (!sd) return;
    if (sd.buckets) {                  // 趋势日行 → 当日账单页 (月桶不跳 — 明细层看整月)
      if (!sd.monthly) { window.DB = { date: row.dataset.rk }; pushView("day-bill"); }
      return;
    }
    // 维度排行行 → 动作面板 [趋势统计|账单明细]
    const name = row.dataset.rk;
    openActSheet(pane, name, [["trend", "趋势统计"], ["bill", "账单明细"]], pick => {
      const handoff = st.dim === "tag" ? { tag: name, cat: null } : { cat: name, tag: null };
      if (pick === "trend") {
        window.CT = { ...handoff, kind: sd.kind === "flow" ? "expense" : sd.kind,
                      dim: st.dim, scope: { ...st } };
        pushView("cat-trend");
      } else {
        window.CB = { ...handoff, kind: sd.kind === "flow" ? "expense" : sd.kind,
                      dim: st.dim, from: repRangeOf(st)[0], to: repRangeOf(st)[1] };
        pushView("cat-bill");
      }
    });
  });

  // 趋势日行的展示态 (分享海报也用它)
  function dayRowsOf(sd) {
    return sd.buckets.filter(b => bucketVal(b, sd.kind) !== 0)
      .sort((a, b) => Math.abs(bucketVal(b, sd.kind)) - Math.abs(bucketVal(a, sd.kind)))
      .map(b => ({ name: b.label, amt: bucketVal(b, sd.kind), key: b.key,
                   tail: sd.kind === "balance" ? `收 ${lgAmt(b.inc)} 支 ${lgAmt(b.exp)}` : `${b.n}笔` }));
  }

  // 分享海报数据 (当前维度整页)
  function reportPoster(hideAmt) {
    const mm = v => hideAmt ? "***" : lgAmt(v);   // 副题/尾注里的金额遮蔽
    const [from, to] = repRangeOf(st);
    const list = repScopeList(st, bkFilterLoad());
    const secs = [];
    for (const sec of RP_SECS[st.dim]) {
      if (st.dim === "trend") {
        const bm = bucketFill(repBuckets(from, to), list);
        const drows = dayRowsOf({ buckets: bm, kind: sec.k }).slice(0, 6);
        const s = { title: sec.t, chart: { type: st.chart[sec.k], buckets: bm, kind: sec.k },
                    rows: hideAmt     // 结余日行尾注带收/支金额, 遮掉
                      ? drows.map(r => ({ ...r, tail: r.tail.includes("收") ? "收 *** 支 ***" : r.tail }))
                      : drows };
        if (sec.k === "balance")
          s.sub = `总结余 ${mm(bm.reduce((x, b) => x + bucketVal(b, "balance"), 0))}`;
        else
          s.sub = `共${bm.reduce((x, b) => x + b.n, 0)}笔 · ${mm(bm.reduce((x, b) => x + bucketVal(b, sec.k), 0))}`;
        secs.push(s);
      } else if (sec.k === "flow") {
        const inc = repDimRows(list, st.dim, "income"), exp = repDimRows(list, st.dim, "expense");
        secs.push({ title: sec.t, sub: `收入 ${mm(inc.reduce((s, r) => s + r.amt, 0))} · 支出 ${mm(exp.reduce((s, r) => s + r.amt, 0))}`,
                    chart: null, rows: [...inc.slice(0, 3).map(r => ({ name: "收·" + r.name, amt: r.amt })),
                                       ...exp.slice(0, 3).map(r => ({ name: "支·" + r.name, amt: r.amt }))] });
      } else {
        const rows = repDimRows(list, st.dim, sec.k);
        if (!rows.length) continue;
        const total = rows.reduce((s, r) => s + r.amt, 0);
        secs.push({ title: sec.t, sub: `${mm(total)} · ${rows.reduce((s, r) => s + r.n, 0)}笔`,
                    chart: { type: "pie", rows, kind: sec.k }, rows: rows.slice(0, 6) });
      }
    }
    if (!secs.length) return null;
    return { title: repSegText(st), date: todayStr().replaceAll("-", "/"),
             mark: repHasFilter(bkFilterLoad()) ? "已筛选" : "", hideAmt, sections: secs };
  }

  refresh(false);
  RP_LIVE.push({ pane, refresh: () => refresh(true) });
}

// ---------- 活层登记: 记一笔/删/同步 (bk-render) 后开着的报表族层跟着新 ----------

document.addEventListener("bk-render", () => {
  for (let i = RP_LIVE.length - 1; i >= 0; i--) {
    const it = RP_LIVE[i];
    if (!it.pane.isConnected) { RP_LIVE.splice(i, 1); continue; }
    it.refresh();
  }
});

// 类别/标签口径匹配 (类别趋势页/类别账单页同一副): cat = 大类罩小类;
// tag = 标签名 (无标签伪组随标签维度只排真标签退役)
function ctMatch(e, cat, tag) {
  if (cat != null) return e.category === cat || (e.category || "").startsWith(cat + "/");
  return (e.tags || []).includes(tag);
}
function ctKindMatch(e, kind) {
  return kind === "balance" ? true : e.kind === kind;
}
function ctName(cat, tag) {
  return cat != null ? cat : tag;
}
function kindLabel(kind) {
  return kind === "income" ? "收入" : kind === "balance" ? "结余" : "支出";
}

// 平铺账目行 (类别账单页/当日账单页): 挖财账单页行 — 全日期时间进第二行
// batch=true → 行不带 .entry (bindEntryList 的滑删/点改不绑批量行), 也免滑删钮
function flatRowHtml(e, withDate, batch) {
  const small = e.category ? e.category.split("/").pop() : "未分类";
  const bits = [];
  if (e.note) bits.push(esc(e.note));
  for (const t of e.tags || []) bits.push("#" + esc(t));
  const l2 = (withDate ? `${e.date.replaceAll("-", "/")} ${e.time || ""} ` : `${e.time || ""} `) + esc(creatorName(e));
  return `<div class="${batch ? "db-row" : "entry"}" data-id="${esc(e.id)}">` +
    (batch ? "" : '<button type="button" class="sw-del">删除</button>') +
    '<div class="sw-body">' +
    `<div class="cat-dot">${catIcon(e.category, e.kind)}</div>` +
    '<div class="mid">' +
    `<div class="l1">${esc(small)}${bits.length ? ` <span class="sub">${bits.join(" ")}</span>` : ""}</div>` +
    `<div class="l2">${l2}</div></div>` +
    `<div class="amt${e.kind === "income" ? " in" : ""}">${e.kind === "income" ? "+" : "-"}${Number(e.amount).toFixed(2)}</div>` +
    "</div></div>";
}

// 层自带底栏 (类别账单/当日账单: [回收站|趋势|记一笔] / [回收站|记一笔])
function ownBarHtml(buttons) {
  return buttons.map(([act, label, svg]) =>
    `<button type="button" data-act="${act}">${svg}<span>${label}</span></button>`).join("");
}
const RP_ICON_TRASH = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 6.5h15M9.5 6.5V4.8c0-.7.6-1.3 1.3-1.3h2.4c.7 0 1.3.6 1.3 1.3v1.7M6.5 6.5l1 13c.1.9.8 1.5 1.7 1.5h5.6c.9 0 1.6-.6 1.7-1.5l1-13"/><path d="M10 10.5v6.5M14 10.5v6.5"/></g></svg>';

// ---------- 类别趋势页 (排行行 → 趋势统计): 月步进 + 品名胶囊 = 类别选择器 ----------
// 胶囊选完页面原地换装 (不重进); 三方块 [图表切换|明细|分享] + 图 + 日排行。

let RP_CT_LIVE = null;       // 开着的类别趋势页 (胶囊选完原地换装要攥着它)

function renderCatTrendView(target) {
  const pane = target.parentElement;
  const q = s => target.querySelector(s);
  const ct = window.CT || { cat: null, tag: null, kind: "expense", dim: "top", scope: {} };
  let mon = ct.mon || curMonth();
  let chart = loadLS("bk-cattrend-v2", { chart: "bar" }).chart || "bar";   // 柱状默认 (同报表趋势, 键随报表升 v2)
  let secOpen = false;

  target.innerHTML =
    '<div class="rp-head ct-head">' +
      '<div class="month-nav rp-step ct-step">' +
        `<button type="button" class="rp-prev" aria-label="上月">${RP_CHEV_L}</button>` +
        '<span class="m-title"></span>' +
        `<button type="button" class="rp-next" aria-label="下月">${RP_CHEV_R}</button></div>` +
      '<div class="ct-row"><button type="button" class="rp-pill"></button>' +
        '<div class="rp-sq">' +
          `<button type="button" data-act="chart" aria-label="图表切换">${RP_ICON_LINE}</button>` +
          `<button type="button" data-act="detail" aria-label="明细">${RP_ICON_LIST}</button>` +
          `<button type="button" data-act="share" aria-label="分享">${RP_ICON_SHARE}</button>` +
        '</div></div>' +
    '</div>' +
    '<div class="rp-body"></div>';

  function ctList() {         // 当月 + 类别/标签口径 + 高级筛选
    const f = bkFilterLoad();
    const [a, b] = monthBounds(pdate(mon + "-01"));
    const out = [];
    for (const e of entries)
      if (!e.deleted && e.date >= a && e.date <= b && ctMatch(e, ct.cat, ct.tag) &&
          ctKindMatch(e, ct.kind) && repFilterMatch(e, f))
        out.push(e);
    return out;
  }

  function refresh(keepScroll) {
    const y = keepScroll ? target.scrollTop : 0;
    q(".ct-step .m-title").textContent = mon.replaceAll("-", "/");
    q(".rp-next").disabled = mon >= curMonth();
    q(".rp-pill").textContent = `${ctName(ct.cat, ct.tag)}${kindLabel(ct.kind)}趋势`;
    q('[data-act="chart"]').innerHTML = chart === "line" ? RP_ICON_BAR : RP_ICON_LINE;
    const list = ctList();
    const [a, b] = monthBounds(pdate(mon + "-01"));
    const bm = bucketFill(repBuckets(a, b), list);
    const total = ct.kind === "income" ? bm.reduce((s, x) => s + x.inc, 0)
      : ct.kind === "expense" ? bm.reduce((s, x) => s + x.exp, 0)
      : bm.reduce((s, x) => s + x.inc - x.exp, 0);
    const rows = bm.filter(x => bucketVal(x, ct.kind) !== 0)
      .sort((x, y2) => Math.abs(bucketVal(y2, ct.kind)) - Math.abs(bucketVal(x, ct.kind)))
      .map(x => ({ name: x.label, amt: bucketVal(x, ct.kind), key: x.key,
                   tail: ct.kind === "balance" ? `收 ${lgAmt(x.inc)} 支 ${lgAmt(x.exp)}` : `${x.n}笔` }));
    q(".rp-body").innerHTML =
      `<div class="rp-sec">` +
      `<div class="rp-sh"><div class="rp-t"><b>${ctName(ct.cat, ct.tag)}${kindLabel(ct.kind)}趋势</b>` +
      `<span class="rp-sub">${mon.replaceAll("-", "/")}，${ct.kind === "balance"
        ? "总结余" + (total < 0 ? "-" : "") + lgAmt(Math.abs(total))
        : "共" + list.length + "笔 · 总" + kindLabel(ct.kind) + lgAmt(total)}</span></div></div>` +
      `<div class="rp-chart">${trendSvg(bm, ct.kind, chart)}<div class="rp-tip" hidden></div></div>` +
      '<div class="rp-ranks">' + ranksHtml(rows, secOpen) + "</div></div>";
    bindScrub(q(".rp-chart"), bm, ct.kind);
    target.scrollTop = y;
    window.CT = { ...ct, mon };   // 类别账单页的「趋势」钮要带着口径回来
  }

  q(".ct-step").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b) return;
    const next = monthAdd(mon, b.classList.contains("rp-prev") ? -1 : 1);
    if (next > curMonth()) return;
    mon = next; refresh(true);
  });
  q(".rp-pill").addEventListener("click", () => {   // 品名胶囊 = 选择器, 选后原地换装
    window.RP_PICK = { single: true, kind: ct.cat != null ? "cats" : "tags",
                       title: ct.cat != null ? "选择类别" : "选择标签",
                       set: v => {          // 选完: 大类/小类回全路径, 标签回名
                         const k = [...v][0];
                         if (ct.cat != null) RP_CT_LIVE && RP_CT_LIVE.setTarget(k, null);
                         else RP_CT_LIVE && RP_CT_LIVE.setTarget(null, k);
                       } };
    pushView("pick");
  });
  q(".ct-row .rp-sq").addEventListener("click", e => {
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    if (b.dataset.act === "chart") {
      chart = chart === "line" ? "bar" : "line";
      saveLS("bk-cattrend-v2", { chart }); refresh(true);
    } else if (b.dataset.act === "detail") {
      window.CB = { cat: ct.cat, tag: ct.tag, kind: ct.kind,
                    from: monthBounds(pdate(mon + "-01"))[0], to: monthBounds(pdate(mon + "-01"))[1] };
      pushView("cat-bill");
    } else {
      openShareSheet(pane, hide => {
        const mm = v => hide ? "***" : lgAmt(v);
        const list = ctList();
        const [a, b2] = monthBounds(pdate(mon + "-01"));
        const bm = bucketFill(repBuckets(a, b2), list);
        return { title: `${ctName(ct.cat, ct.tag)}${kindLabel(ct.kind)}趋势 · ${mon.replaceAll("-", "/")}`,
                 date: todayStr().replaceAll("-", "/"), mark: "", hideAmt: hide,
                 sections: [{ title: ctName(ct.cat, ct.tag) + kindLabel(ct.kind) + "趋势",
                              sub: `共${list.length}笔 · ${mm(bm.reduce((s, x) => s + bucketVal(x, ct.kind), 0))}`,
                              chart: { type: chart, buckets: bm, kind: ct.kind }, rows: [] }] };
      });
    }
  });
  target.addEventListener("click", e => {   // 日行 → 当日账单页; 展开/收起
    const xp = e.target.closest("button.rp-xp");
    if (xp) { secOpen = !secOpen; refresh(true); return; }
    const row = e.target.closest("button.rp-rank");
    if (row && row.dataset.rk) { window.DB = { date: row.dataset.rk }; pushView("day-bill"); }
  });

  refresh(false);
  const live = { pane,
    refresh: () => refresh(true),
    setTarget: (cat, tag) => { ct.cat = cat; ct.tag = tag; refresh(false); } };
  RP_CT_LIVE = live;           // 胶囊的选页要拿它换装 (收层前一直有效)
  RP_LIVE.push(live);
}

// ---------- 类别账单页 (排行行 → 账单明细): 标题=类别 + 平铺账目行 ----------
// 底栏 [回收站|趋势|记一笔] — 趋势钮跳类别趋势页, 两页互链 (挖财同款)。

function renderCatBillView(target) {
  const pane = target.parentElement;
  const q = s => target.querySelector(s);
  const cb = window.CB || { cat: null, tag: null, kind: "expense", from: "", to: "" };

  target.innerHTML =
    '<div class="rp-head cb-head">' +
      `<div class="cb-title">${esc(ctName(cb.cat, cb.tag))}${kindLabel(cb.kind)}</div>` +
      `<div class="cb-sub"></div>` +
    '</div>' +
    '<div class="cb-list"></div>' +
    '<div class="cb-empty" hidden>这段时间还没有账目</div>';

  const listEl = q(".cb-list");
  bindEntryList(listEl);

  function refresh() {
    const f = bkFilterLoad();
    const out = [];
    for (const e of entries)
      if (!e.deleted && (!cb.from || (e.date >= cb.from && e.date <= cb.to)) &&
          ctMatch(e, cb.cat, cb.tag) && ctKindMatch(e, cb.kind) && repFilterMatch(e, f))
        out.push(e);
    out.sort((a, b) => (b.date + (b.time || "")).localeCompare(a.date + (a.time || "")));
    listEl.innerHTML = out.map(e => flatRowHtml(e, true)).join("");
    q(".cb-empty").hidden = out.length > 0;
    q(".cb-sub").textContent =
      `${cb.from.replaceAll("-", "/")}~${cb.to.replaceAll("-", "/")} · ${out.length}笔 · ` +
      `${kindLabel(cb.kind)}${lgAmt(Math.abs(out.reduce(
        (s, e) => s + (e.kind === "income" ? e.amount : -e.amount), 0)))}`;
  }

  const bar = document.createElement("div");
  bar.className = "lg-bar";
  bar.innerHTML = ownBarHtml([
    ["trash", "回收站", RP_ICON_TRASH],
    ["trend", "趋势", RP_ICON_CHART],
    ["add", "记一笔", '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"><circle cx="12" cy="12" r="8.6"/><path d="M12 8.2v7.6M8.2 12h7.6"/></g></svg>']]);
  pane.appendChild(bar);
  bar.addEventListener("click", e => {
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    if (b.dataset.act === "trash") pushView("recycle");
    else if (b.dataset.act === "trend") {
      window.CT = { cat: cb.cat, tag: cb.tag, kind: cb.kind,
                    mon: (cb.from || curMonth() + "-01").slice(0, 7) };
      pushView("cat-trend");
    } else openSheet(null);
  });

  refresh();
  RP_LIVE.push({ pane, refresh });
}

// ---------- 当日账单页 (趋势日行点按): 标题=日期 + 批量管理 ----------

function renderDayBillView(target) {
  const pane = target.parentElement;
  const q = s => target.querySelector(s);
  const db = window.DB || { date: todayStr() };
  let batch = false, picked = new Set();

  target.innerHTML =
    '<div class="rp-head db-head">' +
      `<div class="db-title"></div>` +
      '<div class="db-tools"><button type="button" class="db-batch">批量管理</button></div>' +
    '</div>' +
    '<div class="cb-list"></div>' +
    '<div class="cb-empty" hidden>这一天还没有账目</div>';

  const listEl = q(".cb-list");
  bindEntryList(listEl);

  function dayList() {
    return entries.filter(e => !e.deleted && e.date === db.date)
      .sort((a, b) => (b.time || "").localeCompare(a.time || ""));
  }
  function refresh() {
    const d = pdate(db.date);
    q(".db-title").innerHTML =
      `${db.date.replaceAll("-", "/")} 周${WEEK[d.getDay()]}<i>${dayList().length}笔</i>`;
    if (batch) {
      q(".db-tools").innerHTML =
        `<button type="button" class="db-all">全选</button><span>批量管理</span>` +
        '<button type="button" class="db-done">完成</button>';
      listEl.innerHTML = dayList().map(e => flatRowHtml(e, false, true)
        .replace('<div class="sw-body">',
          `<button type="button" class="db-chk${picked.has(e.id) ? " on" : ""}" aria-label="选择">${picked.has(e.id) ? RP_CHK : RP_CHK_OFF}</button><div class="sw-body db-body">`)).join("");
      updateBar();
    } else {
      q(".db-tools").innerHTML = '<button type="button" class="db-batch">批量管理</button>';
      listEl.innerHTML = dayList().map(e => flatRowHtml(e, false)).join("");
      updateBar();
    }
    q(".cb-empty").hidden = dayList().length > 0;
  }

  // 底栏: 常态 [回收站|记一笔] / 批量态 [删除(N)]
  const bar = document.createElement("div");
  bar.className = "lg-bar";
  pane.appendChild(bar);
  function updateBar() {
    bar.innerHTML = batch
      ? `<button type="button" class="db-del" ${picked.size ? "" : "disabled"}>删除(${picked.size})</button>`
      : ownBarHtml([["trash", "回收站", RP_ICON_TRASH],
                    ["add", "记一笔", '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"><circle cx="12" cy="12" r="8.6"/><path d="M12 8.2v7.6M8.2 12h7.6"/></g></svg>']]);
  }

  target.addEventListener("click", e => {
    if (batch) {
      const chk = e.target.closest("button.db-chk");
      if (chk) {
        const id = chk.closest(".db-row").dataset.id;
        picked.has(id) ? picked.delete(id) : picked.add(id);
        refresh();
        return;
      }
      if (e.target.closest("button.db-all")) {
        const all = dayList().map(x => x.id);
        (picked.size === all.length) ? picked.clear() : all.forEach(id => picked.add(id));
        refresh();
        return;
      }
      if (e.target.closest("button.db-done")) { batch = false; picked.clear(); refresh(); return; }
      return;                     // 批量态里点行身不进编辑
    }
    if (e.target.closest("button.db-batch")) { batch = true; picked.clear(); refresh(); return; }
  });
  bar.addEventListener("click", async e => {
    if (batch) {
      if (!e.target.closest("button.db-del") || !picked.size) return;
      const n = picked.size;
      const okDel = await confirmSheet(pane, `删除这 ${n} 笔账目？`);
      if (!okDel) return;
      for (const id of picked) {
        const it = entries.find(x => x.id === id);
        if (it) { it.deleted = true; it.updatedAt = new Date().toISOString(); dirty.add(id); }
      }
      persist();
      batch = false; picked.clear();
      render(); scheduleSync();
      refresh();
      return;
    }
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    if (b.dataset.act === "trash") pushView("recycle");
    else openSheet(null);
  });

  refresh();
  RP_LIVE.push({ pane, refresh });
}

// 简易确认面板 (批量删除/回收站恢复 — okLabel 换确认钮文案, 两道闸的家规)
function confirmSheet(pane, msg, okLabel = "删除") {
  return new Promise(res => {
    const sheet = document.createElement("div");
    sheet.className = "bk-sheet rp-act-sheet";
    sheet.innerHTML = sheetHtml(
      `<div class="rp-act-t">${esc(msg)}</div>` +
      `<button type="button" class="rp-act rp-act-del">${esc(okLabel)}</button>` +
      '<button type="button" class="rp-act rp-act-x">取消</button>', "");
    pane.appendChild(sheet);
    const close = ok => sheetClose(sheet, () => { sheet.remove(); res(ok); });
    sheet.addEventListener("click", ev => {
      const b = ev.target.closest("button.rp-act");
      if (b) { close(b.classList.contains("rp-act-del")); return; }
      if (ev.target.closest(".bs-mask, .bs-x")) close(false);
    });
    sheetOpen(sheet);
  });
}

// ---------- 逐月流向页 (流向段「逐月流向」钮): 月步进 + 品名胶囊 + 双流向箱 ----------

function renderFlowMonthView(target) {
  const pane = target.parentElement;
  const q = s => target.querySelector(s);
  const fm = window.FM || { dim: "top" };
  let dim = fm.dim === "sub" ? "sub" : "top";
  let mon = curMonth();

  target.innerHTML =
    '<div class="rp-head fm-head">' +
      '<div class="month-nav rp-step fm-step">' +
        `<button type="button" class="rp-prev" aria-label="上月">${RP_CHEV_L}</button>` +
        '<span class="m-title"></span>' +
        `<button type="button" class="rp-next" aria-label="下月">${RP_CHEV_R}</button></div>` +
      '<div class="ct-row"><button type="button" class="rp-pill"></button>' +
        '<div class="rp-sq">' +
          `<button type="button" data-act="detail" aria-label="明细">${RP_ICON_LIST}</button>` +
          `<button type="button" data-act="share" aria-label="分享">${RP_ICON_SHARE}</button>` +
        '</div></div>' +
    '</div>' +
    '<div class="rp-body"></div>';

  function monthList() {
    const [a, b] = monthBounds(pdate(mon + "-01"));
    const f = bkFilterLoad();
    return entries.filter(e => !e.deleted && e.date >= a && e.date <= b && repFilterMatch(e, f));
  }
  function refresh(keepScroll) {
    const y = keepScroll ? target.scrollTop : 0;
    q(".fm-step .m-title").textContent = mon.replaceAll("-", "/");
    q(".rp-next").disabled = mon >= curMonth();
    q(".rp-pill").textContent = `${dim === "top" ? "大类" : "小类"}流向`;
    const list = monthList();
    const inc = repDimRows(list, dim, "income"), exp = repDimRows(list, dim, "expense");
    const ti = inc.reduce((s, r) => s + r.amt, 0), te = exp.reduce((s, r) => s + r.amt, 0);
    q(".rp-body").innerHTML =
      `<div class="rp-sec">` +
      `<div class="rp-sh"><div class="rp-t"><b>${dim === "top" ? "大类" : "小类"}流向</b>` +
      `<span class="rp-sub">${mon.replaceAll("-", "/")}<br>收入 ${lgAmt(ti)}<br>支出 ${lgAmt(te)}</span></div></div>` +
      `<div class="rp-flows">${flowBoxSvg(inc, ti, "in", "收入")}${flowBoxSvg(exp, te, "out", "支出")}</div></div>`;
    target.scrollTop = y;
  }
  q(".fm-step").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b) return;
    const next = monthAdd(mon, b.classList.contains("rp-prev") ? -1 : 1);
    if (next > curMonth()) return;
    mon = next; refresh(true);
  });
  q(".rp-pill").addEventListener("click", e => {   // 胶囊 = 大类/小类切换
    openGranMenu(pane, e.currentTarget, g => {
      dim = g === "sub" ? "sub" : "top"; refresh(true);
    }, [["top", "大类"], ["sub", "小类"]], "维度");
  });
  q(".ct-row .rp-sq").addEventListener("click", e => {
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    if (b.dataset.act === "detail") {   // 携月口径跳明细层
      const shift = (new Date().getFullYear() * 12 + new Date().getMonth()) -
                    (Number(mon.slice(0, 4)) * 12 + Number(mon.slice(5, 7)) - 1);
      window.LG_HANDOFF = { mode: "month", shift: Math.max(0, shift) };
      pushView("ledger");
    } else {
      openShareSheet(pane, hide => {
        const mm = v => hide ? "***" : lgAmt(v);
        const list = monthList();
        const inc = repDimRows(list, dim, "income"), exp = repDimRows(list, dim, "expense");
        return { title: `${dim === "top" ? "大类" : "小类"}流向 · ${mon.replaceAll("-", "/")}`,
                 date: todayStr().replaceAll("-", "/"), mark: "", hideAmt: hide,
                 sections: [{ title: "收入", sub: mm(inc.reduce((s, r) => s + r.amt, 0)), chart: null,
                              rows: inc.slice(0, 6).map(r => ({ name: r.name, amt: r.amt })) },
                            { title: "支出", sub: mm(exp.reduce((s, r) => s + r.amt, 0)), chart: null,
                              rows: exp.slice(0, 6).map(r => ({ name: r.name, amt: r.amt })) }] };
      });
    }
  });
  refresh(false);
  RP_LIVE.push({ pane, refresh: () => refresh(true) });
}

// ---------- 选择类别/标签页 (高级筛施行 + 类别趋势胶囊): 复选行 + 全选/重置 ----------
// single = 胶囊那路: 点行即选即回 (页面原地换装); multi = 筛选那路: 草稿
// 攒着, 确定 才回 (RP_PICK.set 交回调用方)。

function renderPickView(target) {
  const mp = window.RP_PICK || { single: true, kind: "cats", title: "选择类别" };
  let sel = new Set(mp.get ? mp.get() : []);
  const groups = mp.kind === "cats" ? rpCatGroups() : null;
  const tags = mp.kind === "tags" ? rpAllTags() : null;

  const row = (key, label, indent) =>
    `<button type="button" class="pk-row${indent ? " pk-sub" : ""}" data-k="${esc(key)}">` +
    `<span class="pk-chk${sel.has(key) ? " on" : ""}">${sel.has(key) ? RP_CHK : RP_CHK_OFF}</span>` +
    `<span class="pk-nm">${esc(label)}</span></button>`;

  function bodyHtml() {
    if (mp.kind === "cats") {
      let html = "";
      for (const kind of ["expense", "income"]) {
        const gs = groups.filter(g => g.kind === kind);
        if (!gs.length) continue;
        html += `<div class="pk-h">${kind === "expense" ? "支出" : "收入"}</div>`;
        for (const g of gs) {
          html += row(g.name, g.name, false);
          for (const s of g.subs) html += row(`${g.name}/${s}`, s, true);
        }
      }
      return html;
    }
    return tags.map(t => row(t, t, false)).join("") ||
      '<div class="pk-empty">账本里还没有用过标签</div>';
  }

  target.innerHTML =
    `<div class="pane-title">${esc(mp.title || (mp.kind === "cats" ? "选择类别" : "选择标签"))}</div>` +
    `<div class="pk-list">${bodyHtml()}</div>` +
    (mp.single ? "" :
      '<div class="pk-foot"><button type="button" class="ghost" data-a="all">全选</button>' +
      '<button type="button" class="ghost" data-a="reset">重置</button>' +
      '<button type="button" class="main" data-a="ok">确定</button></div>');

  const done = () => {          // 本层推完即渲染, 必是栈顶 — 收到它以下
    window.RP_PICK = null;
    closePushStack(pushStack.length - 1);
  };

  target.addEventListener("click", e => {
    const r = e.target.closest("button.pk-row");
    if (r) {
      const k = r.dataset.k;
      if (mp.single) {           // 即选即回 (趋势页胶囊 — set 在开页方手里回填)
        if (mp.set) mp.set(new Set([k]));
        done();
        return;
      }
      sel.has(k) ? sel.delete(k) : sel.add(k);
      r.querySelector(".pk-chk").classList.toggle("on", sel.has(k));
      r.querySelector(".pk-chk").innerHTML = sel.has(k) ? RP_CHK : RP_CHK_OFF;
      return;
    }
    const b = e.target.closest(".pk-foot button");
    if (!b || mp.single) return;
    if (b.dataset.a === "ok") { if (mp.set) mp.set(new Set(sel)); done(); return; }
    if (b.dataset.a === "all") {
      sel = new Set(mp.kind === "cats"
        ? groups.flatMap(g => [g.name, ...g.subs.map(s => `${g.name}/${s}`)])
        : tags);
    } else sel = new Set();
    target.querySelector(".pk-list").innerHTML = bodyHtml();
  });
}

// ---------- 回收站 (类别账单/当日账单底栏): 墓碑列表 + 恢复 ----------

function renderRecycleView(target) {
  const q = s => target.querySelector(s);
  target.innerHTML = '<div class="pane-title">回收站</div><div class="rc-list"></div>' +
    '<div class="cb-empty" hidden>回收站是空的</div>';
  const listEl = q(".rc-list");

  function refresh() {
    const out = entries.filter(e => e.deleted)
      .sort((a, b) => (b.updatedAt || "").localeCompare(a.updatedAt || ""));
    q(".cb-empty").hidden = out.length > 0;
    listEl.innerHTML = out.map(e => {
      const small = e.category ? e.category.split("/").pop() : "未分类";
      return `<div class="rc-row" data-id="${esc(e.id)}">` +
        `<div class="cat-dot">${catIcon(e.category, e.kind)}</div>` +
        `<div class="mid"><div class="l1">${esc(small)}</div>` +
        `<div class="l2">${e.date.replaceAll("-", "/")} ${e.time || ""} 删除</div></div>` +
        `<div class="amt${e.kind === "income" ? " in" : ""}">${e.kind === "income" ? "+" : "-"}${Number(e.amount).toFixed(2)}</div>` +
        '<button type="button" class="rc-undo">恢复</button></div>';
    }).join("");
  }
  listEl.addEventListener("click", async e => {
    const b = e.target.closest("button.rc-undo");
    if (!b) return;
    const rowEl = b.closest(".rc-row");
    const it = entries.find(x => x.id === rowEl.dataset.id);
    if (!it) return;
    const ok = await confirmSheet(target.parentElement,
      `恢复「${it.category ? it.category.split("/").pop() : "未分类"} ${(it.kind === "income" ? "+" : "-") + Number(it.amount).toFixed(2)}」？`, "恢复");
    if (!ok) return;
    it.deleted = false;
    it.updatedAt = new Date().toISOString();
    dirty.add(it.id);
    persist(); render(); scheduleSync();
    refresh();
  });
  refresh();
  RP_LIVE.push({ pane: target.parentElement, refresh });
}
