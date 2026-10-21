// bookkeeping-render — My Money 主页 (2.0 挖财版式): 蓝封面数字 + 快捷行 +
// 日历卡 (恒当前月 — 挖财首页不翻月, 想看别的月走月头进账单日历推入层) +
// 账单流水 (首页矫正批 2026-10-21 二轮取证回编: 日历下内嵌铺到底, 无月卡
// 无管理钮 — 那套在明细层; 行机器与明细层同一副) + 钉顶顶栏 (resting 透明
// 浮在封面蓝上, 页面一滚翻不透明浅底冷凝 — 蓝封面随页滚走, 钉住的只是顶栏)
// + 月统计钉条 (三轮取证 2026-10-21: 深滚时钉在冷凝顶栏下 — 挖财 sticky
// 月头, 跨月边界换月, updateMonbar; 滚动听在 boot)。
// 点日 = 记一笔预填该日 (快捷记账主入口)。数据半边: feedGroups/feedMonths
// (buildFeed 顺着组一遍算月度小计) 供封面/日历/明细/搜索层共用; dayGroupHtml
// 是日组的单源模板 (明细层逐日档同一副)。render() 每趟发 "bk-render",
// 明细/账单日历层开着跟着重铺 (层里自保滚位)。
// 拆自 bookkeeping.js (结构化重构, 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局)。
"use strict";
/* global $, WEEK, entries, pad, todayStr, curMonth, visibleEntries,
          pushView, openSheet, renderSyncStrip, lgAmt, flatRowHtml */
/* exported render, feedGroups, feedMonths, dayGroupHtml, updateMonbar */

// ---------- 账目数据 (封面/日历/明细层共用) ----------
let feedGroups = [];            // 全部日组 [date, entries][] (日期新→老, buildFeed 排好)
let feedMonths = new Map();     // "2026-07" → {expense, income} (封面/日历月头/明细层月卡)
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

// ---------- 封面: 本月支出大数字 + 收入/结余 + 月预算条 ----------
// 口径与日历月头/明细层同一份 (feedMonths); 月预算存 localStorage
// bk-budget-v1 (输入口批次 4 落我的页), 没设不亮条
function renderCover() {
  const st = feedMonths.get(curMonth()) || { expense: 0, income: 0 };
  const bal = st.income - st.expense;
  $("#cov-expense").textContent = st.expense.toFixed(2);
  $("#cov-income").textContent = st.income.toFixed(2);
  $("#cov-balance").textContent = (bal < 0 ? "-" : "") + Math.abs(bal).toFixed(2);
  const budget = parseFloat(localStorage.getItem("bk-budget-v1") || "") || 0;
  const box = $("#cov-budget");
  if (budget > 0) {
    box.hidden = false;
    box.classList.toggle("over", st.expense > budget);
    $("#cb-fill").style.width = Math.min(st.expense / budget, 1) * 100 + "%";
    $("#cb-used").textContent = "已用 " + Math.round(st.expense / budget * 100) + "%";
    $("#cb-total").textContent = "月预算 " + budget.toFixed(2);
  } else {
    box.hidden = true;
  }
}

// ---------- 账单流水 (日历下内嵌 feed, 首页矫正批 2026-10-21 二轮取证) ----------
// 挖财首页往下滚就是它: 日组头 (10/20 周二|收x 支y) + 账目行, 无月卡无管理
// 钮 — 那套在明细层; 行机器与明细层同一副 (bindEntryList 左滑删/flatRowHtml
// 行样)。dayGroupHtml 是日组的单源模板 (明细层逐日档同一副, 行渲染函数可选
// 注入 — 明细层批管理模式行不同); 懒加载与明细层同思路但单向: 从最新组起头
// 只往下展开 (HF_CHUNK 一批), 主页的滚动本体是窗口本身, 哨兵 root 不给 =
// 钉视口。
const HF_CHUNK = 10;              // 一批画的日组数
let hfDrawn = 0;                  // 已画的日组数
let hfBuilt = "";                 // 已铺进 DOM 的数据签名 (不变不重建, 滚位天然保住)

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

function hfDrawMore() {           // 往下再展开一段 (哨兵进视野/首屏没填满都会走到)
  if (hfDrawn >= feedGroups.length) return;
  const end = Math.min(hfDrawn + HF_CHUNK, feedGroups.length);
  let html = "";
  for (let i = hfDrawn; i < end; i++) {
    // 月界标记: 该组是某月在流水里的第一组 (跨块边界也认 — 跟前一组比)。
    // 零高不占版面, 钉条 updateMonbar 认它换月
    const mon = feedGroups[i][0].slice(0, 7);
    if (i === 0 || feedGroups[i - 1][0].slice(0, 7) !== mon)
      html += `<div class="hf-monmark" data-mon="${mon}"></div>`;
    html += dayGroupHtml(...feedGroups[i]);
  }
  hfDrawn = end;
  $("#hf-list").insertAdjacentHTML("beforeend", html);
  const more = hfDrawn < feedGroups.length;
  $("#hf-more").hidden = !more;
  if (!more) {                    // 到底了: 报个最早的月份 (明细层同款)
    const first = feedGroups[feedGroups.length - 1][0];
    const endEl = $("#hf-end");
    endEl.hidden = false;
    endEl.textContent = `到底了 · 最早记到 ${+first.slice(0, 4)}年${+first.slice(5, 7)}月`;
  } else if ($("#hf-more").getBoundingClientRect().top < window.innerHeight + 900) {
    hfDrawMore();                 // 带内接着喂: 递归喂满整条 900px 预拉带 —
  }                               // 观察器只认进带的边沿, 带内挪动不重报
                                 // (哨兵落在带内 120~900px = 观察器哑火死角)
}

function renderHomeFeed() {       // 数据变了才重建 (签名与 buildFeed 共用那枚)
  if (feedSig === hfBuilt) return;
  hfBuilt = feedSig;
  const y = window.scrollY;       // 主页滚动本体是窗口: 重建后滚位还回原深度
  hfDrawn = 0;
  $("#hf-list").innerHTML = "";
  $("#hf-end").hidden = true;
  const empty = !feedGroups.length;
  $("#hf-empty").hidden = !empty;
  if (empty) { $("#hf-more").hidden = true; return; }
  hfDrawMore();
  // 编辑前滚得深: 先喂到够得着原深度再还滚位 (哨兵递归只保一屏)
  while (hfDrawn < feedGroups.length &&
         document.documentElement.scrollHeight < y + window.innerHeight) hfDrawMore();
  window.scrollTo(0, y);
}

// ---------- 月统计钉条 (三轮取证 2026-10-21) ----------
// 挖财首页深滚实锤 (语义树 + 像素双证): 月头钉在冷凝顶栏下 — 「10月 2026
// 收/支/结余」。钉线 = 顶栏底沿; 当月段的起点是日历卡 (日历顶刚过线条就
// 亮, 日历还看得见), 往前每个月的起点是流水里该月第一组 (.hf-monmark);
// 已过线的最后一段起点是谁, 条上就挂谁 — 跨月边界换月 (新月在下往上顶,
// 回滚从上落回, 方向跟滚动走), 滚回封面区收条。滚动听在 boot (跨模块接线
// 归装车序末位), render() 每趟也带一趟 (数据变了数字跟着换)。
let monbarShown = "";              // 条上正挂着的月 ("2026-10"), 空 = 收着

function updateMonbar() {
  const bar = $("#hf-monbar");
  if (!bar) return;
  const pin = $("#home-top").getBoundingClientRect().bottom;
  let mon = "";
  if ($("#cal-card").getBoundingClientRect().top < pin) mon = curMonth();
  for (const mk of document.querySelectorAll("#hf-list .hf-monmark"))
    if (mk.getBoundingClientRect().top < pin) mon = mk.dataset.mon;
  if (!mon) {                      // 钉线下还是封面/快捷行: 收条
    bar.classList.remove("show");
    monbarShown = "";
    return;
  }
  if (mon === monbarShown) return; // 还是那个月: 不重排 (滚动每拍都来)
  const fresh = !bar.classList.contains("show");
  const older = monbarShown !== "" && mon < monbarShown;   // 换向: 往深滚 = 旧月
  monbarShown = mon;
  const st = feedMonths.get(mon) || { expense: 0, income: 0 };
  const bal = st.income - st.expense;
  const [y, m] = mon.split("-");
  bar.querySelector(".hm-mon").textContent = `${+m}月`;
  bar.querySelector(".hm-year").textContent = y;
  bar.querySelector(".hm-in").textContent = st.income.toFixed(2);
  bar.querySelector(".hm-out").textContent = st.expense.toFixed(2);
  bar.querySelector(".hm-bal").textContent =
    (bal < 0 ? "-" : "") + Math.abs(bal).toFixed(2);
  bar.classList.add("show");
  if (fresh) return;               // 首亮: 整条现身过渡 (CSS 管), 不推挤
  bar.querySelector(".hm-row").animate(   // 换月推挤 (挖财钉层同款方向感)
    [{ transform: `translateY(${older ? "100%" : "-100%"})` }, { transform: "none" }],
    { duration: 220, easing: "cubic-bezier(.32,.72,.35,1)" });
}

function render() {
  const sig = feedSignature();  // 数据没变: 只刷日历/封面/状态
  if (sig !== feedSig) { feedSig = sig; buildFeed(); }
  renderCalendar();
  renderCover();
  renderHomeFeed();
  renderSyncStrip();
  updateMonbar();   // 钉条跟着数据走 (月份小计现算); 滚动途中的换月归 boot 的滚动听
  // 开着的推入层 (明细/账单日历) 跟着重铺 — 层里自己保滚动位置;
  // CustomEvent 老环境也认
  document.dispatchEvent(new CustomEvent("bk-render"));
}

// ---------- 日历卡 (主页: 恒当前月, 每天收支, 点日 = 记一笔预填该日) ----------
function calAmt(n) {            // 紧凑金额 (格子那块宽度有限, 长数字简写不硬挤):
                                // 上万缩 1.2万, 上千缩 1.2千, 否则至多一位小数
  if (n >= 10000) return `${(n / 10000).toFixed(1).replace(/\.0$/, "")}万`;
  if (n >= 1000) return `${(n / 1000).toFixed(1).replace(/\.0$/, "")}千`;
  return String(Math.round(n * 10) / 10);
}

function calTitleHtml() {       // 月头: y年m月 + 整月小计; 整行是按钮 — 挖财
                                // 月头点开账单日历独立页 (‹ › 翻月在那), 小箭头提示可点
  const mon = curMonth();
  const t = feedMonths.get(mon) || { expense: 0, income: 0 };
  const [y, m] = mon.split("-");
  return `${y}年${+m}月` +
    '<svg class="cal-caret" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path d="M9 5.5L15 12L9 18.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
    'stroke-linecap="round" stroke-linejoin="round"/></svg>' +
    `<span class="msum">支 ${t.expense.toFixed(2)} · 收 ${t.income.toFixed(2)}</span>`;
}

function calGridHtml() {        // 月份格 (42 格恒高 — 月初补空 / 月尾接下月灰字)
  const mon = curMonth();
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
}

$("#cal-title").addEventListener("click", () => pushView("bill-cal"));
$("#cal-grid").addEventListener("click", e => {
  const btn = e.target.closest("button[data-date]");
  if (btn) openSheet(null, btn.dataset.date);   // 点日 = 记一笔预填该日 (快捷记账主入口)
});
// 快捷行 (2.0): 明细/日历/周期账全走推入层 (账单日历从首页进, 主 tab 栏留着)
$("#quick-row").addEventListener("click", e => {
  const cell = e.target.closest("[data-q]");
  if (!cell) return;
  pushView(cell.dataset.q === "ledger" ? "ledger"
    : cell.dataset.q === "calendar" ? "bill-cal" : "cyc");
});

// 账单流水 + 钉顶顶栏的接线不在这 (装车序: bindEntryList 住 entry-sheet,
// 比 render 晚三辆 — 这里顶层一调就是 ReferenceError, 后面的接线全被带崩);
// 哨兵/滚动 morph/搜索入口统一住 bookkeeping-boot.js (最后一辆, 谁都喊得着)
