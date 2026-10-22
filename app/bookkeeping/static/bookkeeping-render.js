// bookkeeping-render — My Money 主页 (2.0 导航重排批 2026-10-21: 首页即明细;
// 跟手批 2026-10-22 收口 + 折叠日历条两追批)。版面 = 钉顶顶栏 (账本名+搜索,
// 常驻白底) → 日历卡 (月选择器: 整卡左右滑跟手切月 — 手滑多少页面挪多少,
// 想要大日历走月头进账单日历推入层) → 当月统计三块 (结余/支出(N)/收入(M),
// 跟着顶栏月走) → 账单流水。账单流水是连续的 (用户令「10月继续往下翻就应该是
// 9月的明细, 顶栏也要跟着变」): 月界不打断从最新月铺到老, 按月渐进 (生产库
// 七千多笔全量直铺太重), 顶栏月跟随滚动 — 钉住态下视口里露头的第一组定月,
// 滚回顶冻结。滚出视口时日历缩成钉在顶栏下的折叠日历条 = 所选月+收支; 点条
// 就地展开完整日历 (流里的卡与 items 都不动, 纯覆盖; 用户令「不要滚动到最
// 上面, 不要动下面的 items」), 再拖 items 又收起。蓝封面/快捷行/月统计钉条
// 全数退役 (导航重排批用户令)。
// 点日 = 下面列表跳到那天 (用户令「点击日历就下面列表要跟着跳转」; 记一笔
// 预填该日的入口收到账单日历推入层)。
// 数据半边: feedGroups/feedMonths/feedByMon (buildFeed 顺着组一遍算月度小计
// 与月桶) 供日历/统计块/账单日历/流水渐进共用; dayGroupHtml 是日组的单源模板
// (明细层逐日档同一副)。render() 每趟发 "bk-render", 开着的推入层跟着重铺
// (层里自保滚位)。拆自 bookkeeping.js (结构化脚本按 bookkeeping.html 里的
// 顺序加载, 跨模块引用走全局)。
"use strict";
/* global $, WEEK, entries, pad, todayStr, curMonth, visibleEntries,
          pushView, renderSyncStrip, lgAmt, flatRowHtml, monthAdd */
/* exported render, feedGroups, feedMonths, dayGroupHtml */

// ---------- 账目数据 (日历/统计块/明细下钻层共用) ----------
let feedGroups = [];            // 全部日组 [date, entries][] (日期新→老, buildFeed 排好)
let feedMonths = new Map();     // "2026-07" → {expense, income} (统计块/账单日历/明细层)
let feedByMon = new Map();      // "2026-07" → [组...] (连续流水按月分桶, 新→老)
let feedMons = [];              // 有数据的月清单 (新→老) — 渐进铺的档位刻度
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
  feedMonths = new Map();      // 月度小计 + 月桶: 顺着组一遍算出来
  feedByMon = new Map();
  for (const [date, items] of feedGroups) {
    const mon = date.slice(0, 7);
    const t = feedMonths.get(mon) || { expense: 0, income: 0 };
    let bucket = feedByMon.get(mon);
    if (!bucket) feedByMon.set(mon, bucket = []);
    bucket.push([date, items]);
    for (const e of items) {
      if (e.kind === "income") t.income += e.amount;
      else t.expense += e.amount;
    }
    feedMonths.set(mon, t);
  }
  feedMons = [...feedMonths.keys()];
}

// ---------- 选月 (2.0 导航重排批): 日历就是首页的月选择器 ----------
let homeMon = "";                    // 选中的月 ("2026-10"); 空 = 当前月

function homeMonth() { return homeMon || curMonth(); }

// 跟手批: 切月只剩滑动一条路 (‹ › 钮退役) — 落月重铺脸三件 (日历/折叠条/
// 统计)。账单流水与月无关 (连续的, 顶栏月跟滚动走), 落月只把列表跳到那个月
// (跳的活住 bindCalCard 落月处); 未来不放的闸在立轨道那 (monthAdd 出来过
// 当前月就不立轨道走橡皮筋)
function applyHomeMon(mon) {
  homeMon = mon;
  renderCalendar();
  renderCalPeek();
  renderHomeStats();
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

// ---------- 账单流水: 连续的 (用户令「10月继续往下翻就应该是9月的明细, 顶栏
// 也要跟着变」) — 月界不打断, 从最新月一路铺到老。按月渐进 (生产库七千多笔,
// 全量直铺太重): 近底再铺一个月, 只追加不回收 (与报表下钻的明细层同哲学);
// 月的显示跟随滚动住底下滚动监听 (钉住态露头第一组定月), 列表自身永远只是
// 数据的直译。dayGroupHtml 是日组的单源模板 (明细下钻层逐日档同一副, 行渲染
// 函数可选注入 — 批管理模式行不同) ----------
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

let feedDepth = 0;              // 已铺月桶数 (新→老数); 0 = 还没铺

function monGroupsHtml(mon) {   // 一个个月桶的组 (渐进铺的单位)
  return (feedByMon.get(mon) || []).map(g => dayGroupHtml(...g)).join("");
}

function renderHomeList() {     // 全量重铺 (数据变了); 已铺深度保住不缩
  if (feedDepth < 1 && feedMons.length) feedDepth = 1;
  $("#hf-list").innerHTML = feedMons.slice(0, feedDepth).map(monGroupsHtml).join("");
  $("#hf-empty").hidden = !!feedGroups.length;
  deepenFeed();
}

function deepenFeed() {         // 近底加深: 最后一组露在视口底 +900px 内就再铺
  const list = $("#hf-list");   // 一个月 (预拉带 900 与滚动监听同一趟 rAF, 滚到
  for (;;) {                    // 哪铺到哪, 不设哨兵观察器)
    const last = list.lastElementChild;
    if (!last || last.getBoundingClientRect().bottom >= innerHeight + 900) break;
    if (feedDepth >= feedMons.length) break;
    list.insertAdjacentHTML("beforeend", monGroupsHtml(feedMons[feedDepth]));
    feedDepth++;
  }
}

function ensureDepthTo(gi) {    // 跳远处先铺到: 组索引 → 所在月桶 (含) 铺齐
  const mi = feedMons.indexOf(feedGroups[gi][0].slice(0, 7));
  const list = $("#hf-list");
  while (feedDepth <= mi && feedDepth < feedMons.length) {
    list.insertAdjacentHTML("beforeend", monGroupsHtml(feedMons[feedDepth]));
    feedDepth++;
  }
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

function renderCalendar() {     // 流内卡与展开层同一副脸 (展开 = 就地铺同一个
  const title = calTitleHtml(); // 生成器, 内容零分叉)
  const grid = calGridHtml(homeMonth());
  $("#cal-title").innerHTML = title;
  $("#cal-grid").innerHTML = grid;
  $("#dock-title").innerHTML = title;
  $("#dock-grid").innerHTML = grid;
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

// 点日 = 下面列表跳到那天 (跟手批, 用户令「点击日历就下面列表要跟着跳转」):
// 组按日期新→老排, 找第一组不晚于所点的 (那天有账就是它, 没账落最近的更早
// 一组); 点在全部账前面就落最早一组; 没有任何账不跳。切月也走同一判定
// (landedMon: 目标月没账就落最近有账的月 — 空月在连续流水里没有位置, 条/
// 面/列表三处永远同一口径)。跳之前先把月桶铺到 (连续流水按月渐进, 远月
// 可能还没铺); 自家跳转的滚动带 800ms 豁免窗 (jumpGate) — 展开态下只有
// 用户拖 items 才收起, 自家的导航跳转不算 (窗内月跟随也暂停: 落点自己会
// 说话, 别跟过场月份打架)
let jumpGate = 0;

function feedIndexFor(date) {     // 落点组: 第一组不晚于所点的 (那天有账就是它,
  let gi = feedGroups.findIndex(g => g[0] <= date);   // 没账落最近的更早一组);
  return gi < 0 ? feedGroups.length - 1 : gi;         // 点在全部账前面落最早一组
}

function landedMon(m) {           // 目标月落在流里的真身: 那月没账就落最近
  const gi = feedIndexFor(m + "-31");   // 有账的月; 一笔账都没有就还是它
  return gi < 0 ? m : feedGroups[gi][0].slice(0, 7);
}

function jumpHomeDate(date) {
  if (!feedGroups.length) return;
  const gi = feedIndexFor(date);
  ensureDepthTo(gi);
  const el = $("#hf-list").children[gi];
  if (!el) return;
  jumpGate = Date.now() + 800;
  el.scrollIntoView({ behavior: "smooth", block: "start" });
}

// 整卡左右滑跟手切月 (跟手批, 用户令「滑动日历要跟手, 手滑动多少就移动
// 多少」): 横竖先分家 (竖向交还页面滚动), 横向坐实后立双页轨道 — 当前月与
// 目标月并排, 轨道跟着手指走 (1:1), 松手过 1/4 或带甩劲就落月 (轨道滑到
// 头, 脸三件重铺 + 列表跳到那个月 — 连续流水下切月就是导航, 落点 = 最近
// 有账的月, 空月在流里没有位置), 否则弹回原位; 两头到头 (未来之外 /
// 过去没货) 都不放: 当前月那页橡皮筋 (0.3 倍跟手) 表示到头。半路反向: 翻转
// 点两副轨道原点同脸, 拆了重立无缝; 上一场的收尾动画还没演完又起手, 掐掉
// 从当下真值重立 (连划几下的接力)。跟手触摸的 touchmove 全 preventDefault
// (拦浏览器轴锁竞速), 尾随 click 吞掉 (只认松手后半秒内的, 别误触日子也别
// 误吞下一次点按)。流内卡与展开层各绑一份 (bindCalCard) — 展开层那份点日
// /点月头带收起 (用完即收)
function bindCalCard(card, dock) {
  let id = null, x0 = 0, y0 = 0, locked = false;
  let track = null, trackDir = 0, base = 0, viewW = 0;   // 轨道: dir 1 = [当前][下月], -1 = [上月][当前]
  let bounced = false, swallow = false, endT = 0;
  let lastX = 0, lastT = 0;
  const grid = () => card.querySelector(".cal-grid");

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
      // 两头不放: 未来 (curMonth 之外) 与过去没货 (落点还是本月 — 落回自己
      // 说明那头没有可去的月): 当前月那页橡皮筋 (跟手打三折) 表示到头
      if (target > curMonth() || landedMon(target) === homeMonth()) {
        bounced = true;
        const b = Math.sign(dx) * Math.min(Math.abs(dx) * .3, 48);
        grid().style.transition = "none";
        grid().style.transform = `translateX(${b}px)`;
        return;
      }
      if (bounced) { bounced = false; dropTrack(); }   // 从橡皮筋翻进有效方向: 清了立轨道
      buildTrack(dir, landedMon(target));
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
    if (go) {                     // 落月 = 导航: 落点的月才是真月 (空月落最近
      const m = landedMon(monthAdd(homeMonth(), trackDir));   // 有账的月), 状态
      applyHomeMon(m);            // 先落 (活格子已换新月, 还藏着), 列表跳到
      jumpHomeDate(m + "-31");    // 那个月 (月的最后一天)
    }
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

  // 月头点开账单日历推入层 (想要大日历/总结余走它 — 桌面端的切月路);
  // 点日 = 列表跳到那天。展开层上 (dock) 用完即收 — 层是导航的放大镜,
  // 不当常驻页面
  card.querySelector(".cal-title").addEventListener("click", () => {
    if (dock) closeCal();
    pushView("bill-cal");
  });
  card.addEventListener("click", e => {
    const btn = e.target.closest(".cal-day[data-date]");
    if (btn) {
      if (dock) closeCal();
      jumpHomeDate(btn.dataset.date);
    }
  });
}

bindCalCard($("#cal-card"), false);
bindCalCard($("#cal-dock .cal-card"), true);

// 折叠日历条 + 就地展开层 (用户令「日历被顶出时缩成固定顶栏, 点击展开成完整
// 日历, 再拖下面的 items 又收起, 动画丝滑」+「点条就地展开, 不要滚动到最
// 上面, 不要动下面的 items」): 条的显隐纯几何 — 日历底沿还露在顶栏下的余量
// 过了阈值就钉住/松开, 滑进滑出都从顶栏背后走 (z 59 < 60, CSS 管; 收起也走
// transform 滑出动画 — 条高恒定不参与动效)。阈值带滞回 (钉住侧 = 条高+6,
// 松开侧 = 6): 带内双稳, 微滚不抖; 松开侧收紧到 6 = 余量将尽才钉, 露的那截
// 正好被条盖住切换无缝。滚动/resize 走 rAF 合帧, 一帧一次布局读。
// 展开层 #cal-dock = 钉在钉线下方的覆盖层 (transform 从顶栏背后滑下来), 流
// 里的卡与 items 一个像素不动 — 层上的日历与流内卡同一副生成器
// (renderCalendar 一趟铺两张脸)。收起三路: 点遮罩 / 点日子 (带跳转) / 再拖
// items — 自家跳转 (含层上切月的滑动) 带 800ms 豁免窗 (jumpGate), 别把自己
// 的导航当用户拖拽。顶栏月跟随 (用户令「顶栏也要跟着变」): 钉住态下钉线下
// 露头的第一组定月, 滚回顶冻结 (日历在脸上, 跟随会跟自己打架)。
let calOpen = false;

function openCal() {
  calOpen = true;
  document.documentElement.classList.add("cal-open");
}

function closeCal() {
  calOpen = false;
  document.documentElement.classList.remove("cal-open");
}

(() => {
  const peek = $("#cal-peek");
  const card = $("#cal-card");
  let ticking = false, docked = null, dockLine = -1;
  function trackMon() {           // 露头第一组定月: 组新→老排, bottom 单调升 —
    const kids = $("#hf-list").children;   // 二分找第一个 bottom 过钉线的 (上方
    if (!kids.length) return;     // 的全滚过线藏起来了)
    const barB = peek.offsetTop + peek.offsetHeight;   // 布局值, 不吃过渡
    let lo = 0, hi = kids.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (kids[mid].getBoundingClientRect().bottom > barB) hi = mid;
      else lo = mid + 1;
    }
    if (kids[lo].getBoundingClientRect().bottom <= barB) return;
    const mon = kids[lo].dataset.date.slice(0, 7);
    if (mon !== homeMonth()) applyHomeMon(mon);
  }
  function update() {
    ticking = false;
    const dock = Math.round($("#home-top").getBoundingClientRect().bottom);
    if (dock !== dockLine) {      // 钉线跟顶栏真底沿 (栏高随字体/安全区变),
      dockLine = dock;            // 真变了才写 — 平时零布局写; 条与展开层共用
      document.documentElement.style.setProperty("--dock-line", dock + "px");
    }                             // 这条线 (CSS 的 top-clear+46 只是装车前兜底)
    const on = card.getBoundingClientRect().bottom - dock <= (docked ? peek.offsetHeight + 6 : 6);
    if (on !== docked) {          // 状态没变不碰 class (transition 不重触发)
      docked = on;
      peek.classList.toggle("on", on);
    }
    const mine = Date.now() < jumpGate;   // 自家跳转的滚动 (豁免窗内): 月不跟
    if (on && !mine) trackMon();          // (落点自己会说话), 开着的层也不收
    deepenFeed();                         // 近底加深跟着滚动走 (同一趟 rAF)
    if (calOpen && !mine) closeCal();     // 用户拖 items: 收层
  }
  function wake() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(update);
  }
  addEventListener("scroll", wake, { passive: true });
  addEventListener("resize", wake);
  peek.addEventListener("click", openCal);      // 点条 = 就地展开 (不滚顶)
  $("#cal-tap").addEventListener("click", closeCal);
  update();
})();

// 账单行机器的接线不在这 (装车序: bindEntryList 住 entry-sheet, 比
// render 晚三辆 — 这里顶层一调就是 ReferenceError); 搜索入口统一住
// bookkeeping-boot.js (最后一辆, 谁都喊得着)
