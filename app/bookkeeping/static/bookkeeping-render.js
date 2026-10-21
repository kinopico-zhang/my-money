// bookkeeping-render — My Money 主页 (2.0 导航重排批 2026-10-21: 首页即明细)。
// 版面 = 钉顶顶栏 (账本名+搜索, 常驻白底) → 日历卡 (‹ › 切月 + 整卡左右滑 —
// 日历就是月选择器, 用户令「直接可以左右切换」; 想要大日历走月头进账单日历
// 推入层) → 当月统计三块 (结余/支出(N)/收入(M), 跟着所选月走) → 当月账单
// (日组头 + 账目行, 只铺所选月 — 明细推入层退役, 列表机器并进首页; 月内组数
// ≤31 直铺, 不设懒加载窗口)。蓝封面/快捷行/月统计钉条全数退役 (导航重排批
// 用户令)。点日 = 记一笔预填该日 (快捷记账主入口)。
// 数据半边: feedGroups/feedMonths (buildFeed 顺着组一遍算月度小计) 供日历/
// 统计块/账单日历/明细下钻层共用; dayGroupHtml 是日组的单源模板 (明细层逐日
// 档同一副)。render() 每趟发 "bk-render", 开着的推入层跟着重铺 (层里自保滚位)。
// 拆自 bookkeeping.js (结构化重构, 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局)。
"use strict";
/* global $, WEEK, entries, pad, todayStr, curMonth, visibleEntries,
          pushView, openSheet, renderSyncStrip, lgAmt, flatRowHtml, monthAdd */
/* exported render, feedGroups, feedMonths, dayGroupHtml */

// ---------- 账目数据 (日历/统计块/明细下钻层共用) ----------
let feedGroups = [];            // 全部日组 [date, entries][] (日期新→老, buildFeed 排好)
let feedMonths = new Map();     // "2026-07" → {expense, income} (统计块/账单日历/明细层)
let feedSig = "";               // 数据签名: 不变不重建

function feedSignature() {
  let newest = "";
  for (const e of entries) if (e.updatedAt > newest) newest = e.updatedAt;
  return `${entries.length}|${newest}`;
}

function buildFeed() {
  const list = visibleEntries(entries)
    .sort((a, b) => {          // 日期新→老, 同日内时刻新→老 (旧账无时刻沉底)
      if (a.date !== b.date) return a.date < b.date ? 1 : -1;
      if ((a.time || "") !== (b.time || ""))
        return (a.time || "") < (b.time || "") ? 1 : -1;
      return a.updatedAt < b.updatedAt ? 1 : -1;
    });
  const groups = new Map();
  for (const e of list) {
    if (!groups.has(e.date)) groups.set(e.date, []);
    groups.get(e.date).push(e);
  }
  feedGroups = [...groups.entries()];
  feedMonths = new Map();      // 月度小计: 顺着组一遍算出来
  for (const [date, items] of feedGroups) {
    const mon = date.slice(0, 7);
    const t = feedMonths.get(mon) || { expense: 0, income: 0 };
    for (const e of items) {
      if (e.kind === "income") t.income += e.amount;
      else t.expense += e.amount;
    }
    feedMonths.set(mon, t);
  }
}

// ---------- 选月 (2.0 导航重排批): 日历就是首页的月选择器 ----------
let homeMon = "";                    // 选中的月 ("2026-10"); 空 = 当前月

function homeMonth() { return homeMon || curMonth(); }

function shiftHomeMon(delta, swap) { // 切月: delta ±1; swap = 新月打哪边滑入
  const next = monthAdd(homeMonth(), delta);   // monthAdd 住 ledger.js (全局)
  if (next > curMonth()) return;     // 未来不放: 记账只往过去补 (步进器同规)
  homeMon = next;
  renderCalendar();
  renderHomeStats();
  renderHomeList();
  const grid = $("#cal-grid");       // 换月滑入: 新月顺着划的方向进来 (与记一笔
  grid.classList.remove("swap-l", "swap-r");   // 类别格换收支同一套语言)
  void grid.offsetWidth;             // 重起动画: 先落地摘类再挂 (安静页 rAF 饿死, 不用它)
  grid.classList.add("swap-" + swap);
}

// ---------- 当月统计三块 (结余 / 支出(N) / 收入(N) — 与明细层同一副面孔) ----------
function renderHomeStats() {
  const mon = homeMonth();
  const st = feedMonths.get(mon) || { expense: 0, income: 0 };
  let nOut = 0, nIn = 0;             // 笔数各数各的 (收一支不合笔, 挖财实测)
  for (const [date, items] of feedGroups)
    if (date.startsWith(mon))
      for (const e of items) e.kind === "income" ? nIn++ : nOut++;
  const bal = st.income - st.expense;
  $("#hm-stats").innerHTML =
    `<div class="hm-st"><i>结余</i>` +
    `<b class="${bal < 0 ? "e" : "i"}">${bal < 0 ? "-" : ""}${lgAmt(Math.abs(bal))}</b></div>` +
    `<div class="hm-st"><i>支出(${nOut})</i><b class="e">${lgAmt(st.expense)}</b></div>` +
    `<div class="hm-st"><i>收入(${nIn})</i><b class="i">${lgAmt(st.income)}</b></div>`;
}

// ---------- 当月账单: 日组头 + 账目行 (明细层退役, 机器并进首页) ----------
// dayGroupHtml 是日组的单源模板 (明细下钻层逐日档同一副, 行渲染函数可选
// 注入 — 批管理模式行不同); 只铺所选月, 月内组数 ≤31 直铺不设懒加载窗口
// (瀑布流懒加载机器随明细推入层退役, 大列表的下钻在报表的明细层里)
function dayGroupHtml(date, items, rowHtml) {
  const [y, m, d] = date.split("-");
  const wd = WEEK[new Date(+y, +m - 1, +d).getDay()];
  let dayIn = 0, dayOut = 0;
  for (const e of items) {
    if (e.kind === "income") dayIn += e.amount; else dayOut += e.amount;
  }
  const rows = items.map(rowHtml || (e => flatRowHtml(e))).join("");
  return `<div class="day-group" data-date="${date}">` +
    `<div class="day-head"><span>${+m}/${+d} 周${wd}</span>` +
    `<span>收${lgAmt(dayIn)} 支${lgAmt(dayOut)}</span></div>` +
    `<div class="entries">${rows}</div></div>`;
}

function renderHomeList() {
  const mon = homeMonth();
  const groups = feedGroups.filter(g => g[0].startsWith(mon));
  $("#hf-list").innerHTML = groups.map(g => dayGroupHtml(...g)).join("");
  $("#hf-empty").hidden = !!groups.length;
}

function render() {
  const sig = feedSignature();  // 数据没变: 只刷日历/统计/状态
  if (sig !== feedSig) { feedSig = sig; buildFeed(); }
  renderCalendar();
  renderHomeStats();
  renderHomeList();
  renderSyncStrip();
  // 开着的推入层 (账单日历/明细下钻/搜索) 跟着重铺 — 层里自己保滚动位置;
  // CustomEvent 老环境也认
  document.dispatchEvent(new CustomEvent("bk-render"));
}

// ---------- 日历卡 (月选择器: ‹ › 切月 + 左右滑, 点日 = 记一笔预填该日) ----------
function calAmt(n) {            // 紧凑金额 (格子那块宽度有限, 长数字简写不硬挤):
                                // 上万缩 1.2万, 上千缩 1.2千, 否则至多一位小数
  if (n >= 10000) return `${(n / 10000).toFixed(1).replace(/\.0$/, "")}万`;
  if (n >= 1000) return `${(n / 1000).toFixed(1).replace(/\.0$/, "")}千`;
  return String(Math.round(n * 10) / 10);
}

function calTitleHtml() {       // 月头: y年m月 + 小箭头 — 整行是按钮, 点开账单
                                // 日历推入层 (大日历/总结余在那; 小翻月 ‹ › 在卡上)
  const [y, m] = homeMonth().split("-");
  return `${y}年${+m}月` +
    '<svg class="cal-caret" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path d="M9 5.5L15 12L9 18.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
    'stroke-linecap="round" stroke-linejoin="round"/></svg>';
}

function calGridHtml() {        // 月份格 (42 格恒高 — 月初补空 / 月尾接下月灰字)
  const mon = homeMonth();
  const [y, m] = mon.split("-").map(Number);
  const first = new Date(y, m - 1, 1).getDay();          // 1 号是周几
  const days = new Date(y, m, 0).getDate();
  const per = new Map();                                 // 那个月每天 {exp, inc}
  for (const [date, items] of feedGroups) {
    if (!date.startsWith(mon)) continue;
    let exp = 0, inc = 0;
    for (const e of items) {
      if (e.kind === "income") inc += e.amount; else exp += e.amount;
    }
    per.set(date, { exp, inc });
  }
  const today = todayStr();
  let html = WEEK.map(w => `<div class="cal-wd">${w}</div>`).join("");
  for (let i = 0; i < first; i++) html += `<div class="cal-day blank"></div>`;
  for (let d = 1; d <= days; d++) {
    const date = `${mon}-${pad(d)}`;
    const s = per.get(date);
    const cls = `cal-day${date === today ? " today" : ""}`;
    // 三个槽位常驻 (没数也占行): 日期/支出/收入各自钉在一条水平线上, 整行对得齐
    const inner = `<span class="d">${d}</span>` +
      `<span class="e">${s && s.exp > 0 ? calAmt(s.exp) : ""}</span>` +
      `<span class="i">${s && s.inc > 0 ? "+" + calAmt(s.inc) : ""}</span>`;
    // 日子个个能点 (没账的日子也能记 — 预填该日)
    html += `<button type="button" class="${cls}" data-date="${date}">${inner}</button>`;
  }
  // 尾部补下月的日子 (灰字, 不可点): 补足六行 42 格 —— 格子数恒定, 日历高度
  // 不跟着月初星期/月长短变来变去
  for (let d = 1; d <= 42 - first - days; d++) html += `<div class="cal-day after"><span class="d">${d}</span></div>`;
  return html;
}

function renderCalendar() {
  $("#cal-title").innerHTML = calTitleHtml();
  $("#cal-grid").innerHTML = calGridHtml();
  $("#cal-next").hidden = homeMonth() >= curMonth();   // 当前月不放去未来 (只往过去)
}

$("#cal-title").addEventListener("click", () => pushView("bill-cal"));
$("#cal-prev").addEventListener("click", () => shiftHomeMon(-1, "r"));
$("#cal-next").addEventListener("click", () => shiftHomeMon(1, "l"));
$("#cal-grid").addEventListener("click", e => {
  const btn = e.target.closest("button[data-date]");
  if (btn) openSheet(null, btn.dataset.date);   // 点日 = 记一笔预填该日 (快捷记账主入口)
});

// 整卡左右滑切月 (用户令「可以用左滑右滑切换」): 横竖先分家 (竖向交还页面
// 滚动), 横向坐实后的 touchmove 全 preventDefault (拦浏览器轴锁竞速 — 眼看
// 是横滑, 半路被竖滚接管就 pointercancel); 松手位移过 36px 切月, 不足弹回
// (无跟手动效, 判定即切 — 日历卡不是滚动体, 简单路)。日格点按不受影响:
// 坐实横滑的触摸, 浏览器自己也不当点击派发
(() => {
  let id = null, x0 = 0, y0 = 0, locked = false;
  const card = $("#cal-card");
  card.addEventListener("touchstart", e => {
    if (e.touches.length !== 1) { id = null; return; }
    id = e.touches[0].identifier;
    x0 = e.touches[0].clientX; y0 = e.touches[0].clientY;
    locked = false;
  }, { passive: true });
  card.addEventListener("touchmove", e => {
    if (id === null) return;
    const t = [...e.changedTouches].find(i => i.identifier === id);
    if (!t) return;
    if (locked) { e.preventDefault(); return; }
    const dx = t.clientX - x0, dy = t.clientY - y0;
    if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
    locked = Math.abs(dx) > Math.abs(dy);
    if (locked) e.preventDefault();
  }, { passive: false });
  card.addEventListener("touchend", e => {
    const t = [...e.changedTouches].find(i => i.identifier === id);
    if (!t) return;
    if (locked) {
      const dx = t.clientX - x0;
      if (dx < -36) shiftHomeMon(1, "l");      // 左滑 = 下个月 (新页从右进)
      else if (dx > 36) shiftHomeMon(-1, "r"); // 右滑 = 上个月
    }
    id = null;
  });
})();

// 当月账单行机器的接线不在这 (装车序: bindEntryList 住 entry-sheet, 比
// render 晚三辆 — 这里顶层一调就是 ReferenceError); 搜索入口统一住
// bookkeeping-boot.js (最后一辆, 谁都喊得着)
