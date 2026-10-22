// bookkeeping-render — My Money 主页 (2.0 导航重排批 2026-10-21: 首页即明细;
// 跟手批 2026-10-22 收口 + 折叠日历条追批)。版面 = 钉顶顶栏 (账本名+搜索,
// 常驻白底) → 日历卡 (月选择器: 整卡左右滑跟手切月 — 手滑多少页面挪多少,
// ‹ › 钮随跟手滑动退役, 用户令「月份右侧的按钮删除」+「滑动要跟手」; 想要
// 大日历走月头进账单日历推入层; 滚出视口时缩成钉在顶栏下的折叠日历条 =
// 所选月+收支, 点条滚回顶展开, 再划列表又收起 — 用户令「缩成固定顶栏」)
// → 当月统计三块 (结余/支出(N)/收入(M), 跟着所选月走) → 当月账单 (日组头 +
// 账目行, 只铺所选月; 月内组数 ≤31 直铺, 不设懒加载窗口)。
// 点日 = 下面列表跳到那天 (用户令「点击日历就下面列表要跟着跳转」; 记一笔
// 预填该日的入口收到账单日历推入层)。蓝封面/快捷行/月统计钉条全数退役
// (导航重排批用户令)。
// 数据半边: feedGroups/feedMonths (buildFeed 顺着组一遍算月度小计) 供日历/
// 统计块/账单日历/明细下钻层共用; dayGroupHtml 是日组的单源模板 (明细层逐日
// 档同一副)。render() 每趟发 "bk-render", 开着的推入层跟着重铺 (层里自保滚位)。
// 拆自 bookkeeping.js (结构化重构, 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局)。
"use strict";
/* global $, WEEK, entries, pad, todayStr, curMonth, visibleEntries,
          pushView, renderSyncStrip, lgAmt, flatRowHtml, monthAdd */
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

// 跟手批: 切月只剩滑动一条路 (‹ › 钮退役) — 落月的四件重铺 (日历/折叠条/
// 统计/列表); 未来不放的闸在立轨道那 (monthAdd 出来过当前月就不立轨道走橡皮筋)
function applyHomeMon(mon) {
  homeMon = mon;
  renderCalendar();
  renderCalPeek();
  renderHomeStats();
  renderHomeList();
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
  const sig = feedSignature();  // 数据没变: 只刷日历/折叠条/统计/状态
  if (sig !== feedSig) { feedSig = sig; buildFeed(); }
  renderCalendar();
  renderCalPeek();
  renderHomeStats();
  renderHomeList();
  renderSyncStrip();
  // 开着的推入层 (账单日历/明细下钻/搜索) 跟着重铺 — 层里自己保滚动位置;
  // CustomEvent 老环境也认
  document.dispatchEvent(new CustomEvent("bk-render"));
}

// ---------- 日历卡 (月选择器: 整卡左右滑跟手切月, 点日 = 列表跳到那天) ----------
function calAmt(n) {            // 紧凑金额 (格子那块宽度有限, 长数字简写不硬挤):
                                // 上万缩 1.2万, 上千缩 1.2千, 否则至多一位小数
  if (n >= 10000) return `${(n / 10000).toFixed(1).replace(/\.0$/, "")}万`;
  if (n >= 1000) return `${(n / 1000).toFixed(1).replace(/\.0$/, "")}千`;
  return String(Math.round(n * 10) / 10);
}

function calTitleHtml() {       // 月头: y年m月 + 小箭头 — 整行是按钮 (点开账单
                                // 日历推入层, 大日历/总结余在那; 切月在卡上滑)
  const [y, m] = homeMonth().split("-");
  return `${y}年${+m}月` +
    '<svg class="cal-caret" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path d="M9 5.5L15 12L9 18.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
    'stroke-linecap="round" stroke-linejoin="round"/></svg>';
}

function calGridHtml(mon) {     // 月份格 (42 格恒高 — 月初补空 / 月尾接下月灰字);
                                // 月由调用方给 (跟手轨道要铺目标月的页)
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
    // 日子个个能点 (点日 = 下面列表跳到那天, 没账的日子也能点)
    html += `<button type="button" class="${cls}" data-date="${date}">${inner}</button>`;
  }
  // 尾部补下月的日子 (灰字, 不可点): 补足六行 42 格 —— 格子数恒定, 日历高度
  // 不跟着月初星期/月长短变来变去
  for (let d = 1; d <= 42 - first - days; d++) html += `<div class="cal-day after"><span class="d">${d}</span></div>`;
  return html;
}

function renderCalendar() {
  $("#cal-title").innerHTML = calTitleHtml();
  $("#cal-grid").innerHTML = calGridHtml(homeMonth());
}

// 折叠日历条的内容 (日历被顶出视口时钉在顶栏下的那张脸): 所选月 + 收支 —
// 与统计三块同一份口径 (feedMonths); 条的显隐住底下那个滚动监听 (纯几何)
function renderCalPeek() {
  const [y, m] = homeMonth().split("-");
  const st = feedMonths.get(homeMonth()) || { expense: 0, income: 0 };
  $("#cp-mon").innerHTML = `${y}年${+m}月` +
    '<svg class="cp-caret" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path d="M5.5 15L12 9L18.5 15" fill="none" stroke="currentColor" stroke-width="2.2" ' +
    'stroke-linecap="round" stroke-linejoin="round"/></svg>';
  $("#cp-nums").innerHTML =
    `支 <b class="e">${lgAmt(st.expense)}</b> 收 <b class="i">${lgAmt(st.income)}</b>`;
}

$("#cal-title").addEventListener("click", () => pushView("bill-cal"));

// 点日 = 下面列表跳到那天 (跟手批, 用户令「点击日历就下面列表要跟着跳转」):
// 组按日期新→老排, 找第一组不晚于所点的 (那天有账就是它, 没账落最近的更早
// 一组); 点在整月所有账前面就落最早一组; 全月没账不跳
function jumpHomeDate(date) {
  const groups = [...document.querySelectorAll("#hf-list .day-group")];
  if (!groups.length) return;
  const el = groups.find(g => g.dataset.date <= date) || groups[groups.length - 1];
  el.scrollIntoView({ behavior: "smooth", block: "start" });
}

$("#cal-grid").addEventListener("click", e => {
  const btn = e.target.closest("button[data-date]");
  if (btn) jumpHomeDate(btn.dataset.date);
});

// 整卡左右滑跟手切月 (跟手批, 用户令「滑动日历要跟手, 手滑动多少就移动
// 多少」): 横竖先分家 (竖向交还页面滚动), 横向坐实后立双页轨道 — 当前月与
// 目标月并排, 轨道跟着手指走 (1:1), 松手过 1/4 或带甩劲就落月 (轨道滑到头,
// 三件重铺), 否则弹回原位; 未来那头没有页, 当前月那页橡皮筋 (0.3 倍跟手)
// 表示到头。半路反向: 翻转点两副轨道原点同脸, 拆了重立无缝; 上一场的收尾
// 动画还没演完又起手, 掐掉从当下真值重立 (连划几下的接力)。跟手触摸的
// touchmove 全 preventDefault (拦浏览器轴锁竞速), 尾随 click 吞掉 (只认松手
// 后半秒内的, 别误触日子也别误吞下一次点按)
(() => {
  let id = null, x0 = 0, y0 = 0, locked = false;
  let track = null, trackDir = 0, base = 0, viewW = 0;   // 轨道: dir 1 = [当前][下月], -1 = [上月][当前]
  let bounced = false, swallow = false, endT = 0;
  let lastX = 0, lastT = 0;
  const card = $("#cal-card");
  const grid = () => $("#cal-grid");

  function dropTrack() {        // 拆轨道回真值: 活格子复位 (橡皮筋的 transform 一并清)
    if (track) { track.remove(); track = null; trackDir = 0; }
    const g = grid();
    g.hidden = false;
    g.style.transition = "";
    g.style.transform = "";
  }

  function buildTrack(dir, target) {
    const live = grid();
    viewW = live.clientWidth || 1;
    const cur = live.cloneNode(true);          // 当前月快照 (id 摘掉, 轨道页不当锚)
    cur.removeAttribute("id");
    const other = document.createElement("div");
    other.className = "cal-grid";
    other.innerHTML = calGridHtml(target);     // 目标月的页
    track = document.createElement("div");
    track.className = "cal-track";
    if (dir === 1) track.append(cur, other);   // 左拖 = 下个月从右进
    else track.append(other, cur);             // 右拖 = 上个月从左进
    base = dir === 1 ? 0 : -viewW;
    live.parentElement.append(track);
    live.hidden = true;
    trackDir = dir;
  }

  card.addEventListener("touchstart", e => {
    swallow = false;                            // 上一场吞 click 的旗只活到下一场起手
    if (e.touches.length !== 1) { id = null; return; }
    id = e.touches[0].identifier;
    x0 = lastX = e.touches[0].clientX;
    y0 = e.touches[0].clientY;
    lastT = e.timeStamp;
    locked = false;
    bounced = false;
  }, { passive: true });

  card.addEventListener("touchmove", e => {
    if (id === null) return;
    const t = [...e.changedTouches].find(i => i.identifier === id);
    if (!t) return;
    const dx = t.clientX - x0, dy = t.clientY - y0;
    if (!locked) {
      if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
      if (Math.abs(dy) >= Math.abs(dx)) { id = null; return; }   // 竖向: 交还滚动
      locked = true;
      if (track) dropTrack();      // 上一场收尾动画还在: 掐掉, 从当下真值重立
    }
    e.preventDefault();
    lastX = t.clientX;
    lastT = e.timeStamp;
    const dir = dx < 0 ? 1 : -1;                 // 左拖 = 下个月, 右拖 = 上个月
    if (track && trackDir !== dir) dropTrack();  // 半路反向: 拆了重立 (原点同脸无跳变)
    if (!track) {
      const target = monthAdd(homeMonth(), dir);
      if (target > curMonth()) {                 // 未来不放: 当前月橡皮筋 (跟手打三折)
        bounced = true;
        const b = Math.sign(dx) * Math.min(Math.abs(dx) * .3, 48);
        grid().style.transition = "none";
        grid().style.transform = `translateX(${b}px)`;
        return;
      }
      if (bounced) { bounced = false; dropTrack(); }   // 从橡皮筋翻进有效方向: 清了立轨道
      buildTrack(dir, target);
    }
    const dx2 = trackDir === 1 ? Math.min(0, dx) : Math.max(0, dx);   // 起点这头钉死
    track.style.transition = "none";
    track.style.transform = `translateX(${base + dx2}px)`;            // 1:1 跟手
  }, { passive: false });

  card.addEventListener("touchend", e => {
    const t = [...e.changedTouches].find(i => i.identifier === id);
    if (!t) return;
    id = null;
    if (!locked) return;
    swallow = true;                              // 拖跟手的尾随 click 吞掉
    endT = e.timeStamp;                          // (只认松手后半秒内的 — 再晚的
    if (bounced) {                               //  点按不是尾随, 别误吞)
      const g = grid();
      g.style.transition = "transform .22s cubic-bezier(.32,.72,.35,1)";
      g.style.transform = "";
      return;
    }
    if (!track) return;
    const dx = t.clientX - x0;
    const dx2 = trackDir === 1 ? Math.min(0, dx) : Math.max(0, dx);
    const flick = e.timeStamp - lastT < 130 && Math.abs(lastX - x0) > 30;
    const go = Math.abs(dx2) > viewW / 4 || flick;
    if (go) applyHomeMon(monthAdd(homeMonth(), trackDir));   // 状态先落 (活格子已换新月, 还藏着)
    const end = go ? (trackDir === 1 ? -viewW : 0) : base;
    track.style.transition = "transform .28s cubic-bezier(.32,.72,.35,1)";
    track.style.transform = `translateX(${end}px)`;
    const tr = track;                            // 收尾动画演完拆 (期间新一场可能已换轨)
    setTimeout(() => {
      tr.remove();
      if (track === tr) { track = null; grid().hidden = false; }
    }, 300);
  });

  card.addEventListener("touchcancel", () => {
    id = null;
    if (!locked) return;
    locked = false;
    dropTrack();                                 // 取消不多演, 直接回真值
  });

  card.addEventListener("click", e => {          // 跟手滑动松手后的尾随 click 不当点日
    if (!swallow) return;                        // (真机上点按自带 touchstart 会清旗,
    swallow = false;                             //  这半秒窗兜的是鼠标/合成的晚到 click)
    if (e.timeStamp - endT < 500) { e.stopPropagation(); e.preventDefault(); }
  }, true);
})();

// 折叠日历条 (用户令「日历被顶出时缩成固定顶栏, 点击展开成完整日历, 再拖
// 下面的 items 又收起, 动画丝滑」): 显隐纯几何 — 日历底沿还露在顶栏下的余量
// 过了阈值就钉住/松开, 滑进滑出都从顶栏背后走 (z 59 < 60, CSS 管; 收起也走
// transform 滑出动画 — 条高恒定不参与动效)。阈值带滞回 (钉住侧 = 条高+6,
// 松开侧 = 6): 带内双稳, 微滚不抖; 松开侧收紧到 6 = 余量将尽才钉, 露的那截
// 正好被条盖住切换无缝。滚动/resize 走 rAF 合帧, 一帧一次布局读。点条 =
// 平滑滚回顶 — 完整日历跟着滚回来 (展开), 再划列表日历又被顶出 → 又缩回条:
// 展开与收起是同一套几何, 双向天然一致
(() => {
  const peek = $("#cal-peek");
  const card = $("#cal-card");
  let ticking = false, docked = null, dockLine = -1;
  function update() {
    ticking = false;
    const dock = Math.round($("#home-top").getBoundingClientRect().bottom);
    if (dock !== dockLine) {          // 钉线跟顶栏真底沿 (栏高随字体/安全区变),
      dockLine = dock;                // 真变了才写 — 平时零布局写; CSS 的
      peek.style.top = dock + "px";   // top-clear+46 只是装车前的落位兜底
    }
    const on = card.getBoundingClientRect().bottom - dock <= (docked ? peek.offsetHeight + 6 : 6);
    if (on === docked) return;                   // 状态没变不碰 class (transition 不重触发)
    docked = on;
    peek.classList.toggle("on", on);
  }
  function wake() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(update);
  }
  addEventListener("scroll", wake, { passive: true });
  addEventListener("resize", wake);
  peek.addEventListener("click", () => scrollTo({ top: 0, behavior: "smooth" }));
  update();
})();

// 当月账单行机器的接线不在这 (装车序: bindEntryList 住 entry-sheet, 比
// render 晚三辆 — 这里顶层一调就是 ReferenceError); 搜索入口统一住
// bookkeeping-boot.js (最后一辆, 谁都喊得着)
