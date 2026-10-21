// bookkeeping-ledger — 明细推入层 + 账单日历 (2.0 挖财批次 3 → 批次 4b 全量)。
// 明细层 = 挖财明细页全量形态 (批次 4b 补齐):
//   顶条 = chips [全部|年|月|更多] + 选择器行 + 右缘高级筛选 — 与报表页同一副
//   机器 (stats.js 的共用件: 全部 = 起止双日期钮, 更多 = 季/周/日粒度菜单,
//   ‹ › 步进只往过去; 报表「明细」方块经 LG_HANDOFF 携口径进来)。
//   统计区恒三块 (结余/支出(N)/收入(M) — 笔数各数各的不合笔, 挖财实测) +
//   迷你趋势图 (= 支出折线, 右上 44px 钮收起/展开) + 「账单明细」节标 +
//   右侧 3 图标: 分组统计方式 (平铺/逐月/逐日/大类/小类/标签, 默认逐日) /
//   批量管理 (页头变 [全选|批量管理|完成] + 行首复选框 + 底栏删除(N)) /
//   组内排序 (金额↓ ↔ 时间↓)。分组形态: 组头 (名|净额|收 x 支 y) + 组内
//   条目 (行自带全日期时间), 类别/标签组按 |净额| 降序, 月组按时间; 逐日 =
//   跨月垫月汇总卡 + 日组头 (收 x 支 y 恒两值零也报); 筛选 (类别/标签/
//   来源) 与报表共用一副 (bk-filter-v1), 统计块/迷你图/列表全跟口径走。
//   行机器 = entry-sheet 的 bindEntryList (左滑删除/点行改账); 批量行不带
//   .entry (滑删/点改不绑, 只有复选框)。懒加载窗口单向: 从最新组起头只往
//   下展开 (LG_CHUNK 一批, 哨兵 root 钉层内滚动本体)。
//   层自带底栏 [日历|记一笔] (push.js 的 own-bar 让主栏让位); 从明细进的
//   账单日历 data-from=ledger 不吃主栏的垫底。
// 账单日历 (bill-cal): 月头 ‹ › 翻月 (挖财首页月头点开的就是它) + 大日历
// (点日 = 记一笔预填该日) + 底部 总结余/日均结余 (本月按已过天数摊)。
// 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局。
"use strict";
/* global esc, WEEK, pad, todayStr, curMonth,
          loadLS, saveLS, feedGroups, feedMonths, pushView, openSheet,
          bindEntryList, entries, dirty, persist, render, scheduleSync,
          bkFilterLoad, repScopeList, repRangeOf, repBuckets, bucketFill, trendSvg,
          flatRowHtml, confirmSheet, RP_CHK, RP_CHK_OFF, RP_ICON_FLT,
          RP_ICON_BATCH, bindRepChips, repChipsSync, bindRepSel, repSelSync,
          repFltBadge, openActSheet, openFilterSheet */
/* exported renderLedgerView, renderBillCalView */

const LG_CHUNK = 12;          // 一次往下展开的组数/行批 (懒加载步长)

// 分组统计方式 (挖财底部面板, 默认逐日; 逐年/成员/账户/商家砍 — 无此维度)
const LG_GRP = [["flat", "平铺展示"], ["month", "逐月分组"], ["day", "逐日分组"],
                ["top", "大类分组"], ["sub", "小类分组"], ["tag", "标签分组"]];

// ‹ › 画成 SVG 线段箭头: 字形的 ‹ 在自己的字形框里光学偏心, 跟旁边的文字
// 对不齐; 线段箭头几何居中, 中线真正对上 (原主页日历头同一副考量)
const LG_CHEV_L = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
  '<path d="M15 5.5L9 12L15 18.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
  'stroke-linecap="round" stroke-linejoin="round"/></svg>';
const LG_CHEV_R = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
  '<path d="M9 5.5L15 12L9 18.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
  'stroke-linecap="round" stroke-linejoin="round"/></svg>';
const LG_CHEV_UP = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
  '<path d="M5.5 15L12 8.5L18.5 15" fill="none" stroke="currentColor" stroke-width="2.2" ' +
  'stroke-linecap="round" stroke-linejoin="round"/></svg>';
const LG_CHEV_DOWN = '<svg viewBox="0 0 24 24" aria-hidden="true">' +
  '<path d="M5.5 9L12 15.5L18.5 9" fill="none" stroke="currentColor" stroke-width="2.2" ' +
  'stroke-linecap="round" stroke-linejoin="round"/></svg>';
// 节标右侧 3 图标: 分组统计方式 (成组行) / 组内排序两态 (时间↓ ↔ 金额↓)
const LG_ICON_GRP = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" ' +
  'stroke="currentColor" stroke-width="2" stroke-linecap="round">' +
  '<path d="M4.5 6.5h2.5M4.5 11h2.5M4.5 15.5h2.5M4.5 20h2.5"/>' +
  '<path d="M11 6.5h8.5M11 11h8.5M11 15.5h8.5M11 20h8.5"/></g></svg>';
const LG_ICON_SORT_TIME = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" ' +
  'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
  '<circle cx="9.5" cy="9.5" r="5.8"/><path d="M9.5 6.6v2.9l2 1.5"/>' +
  '<path d="M17.5 8.5V19M17.5 19l-2.8-2.8M17.5 19l2.8-2.8"/></g></svg>';
const LG_ICON_SORT_AMT = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" ' +
  'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
  '<path d="M4.5 5.5l3.3 4.2 3.3-4.2"/><path d="M5.5 10.6h4.6M5.5 13.2h4.6M7.8 9.7v9"/>' +
  '<path d="M16.5 8v11M16.5 19l-2.8-2.8M16.5 19l2.8-2.8"/></g></svg>';

function monthAdd(mon, delta) {   // 月头步进: mon 往前/往后 delta 个月
  const [y, m] = mon.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
}

function lgAmt(n) {               // 明细/日历金额口径 (挖财账单明细): 不带 ¥,
                                  // 尾数给足两位; 上百万缩 x.xx万 — 实测挖财的
                                  // 分界 (结余 -462855.46 全显 / 支出 184.16万)
  if (Math.abs(n) >= 1e6) return `${(n / 10000).toFixed(2).replace(/\.?0+$/, "")}万`;
  return n.toFixed(2);
}

let liveLedger = null;         // 开着的明细层 (bk-render 跟着重铺; 层拆了置空)
let liveBillCal = null;        // 开着的账单日历层 (同上 — 栈里最多各一)

document.addEventListener("bk-render", () => {   // render() 每趟发: 记一笔/删/
  for (const live of [liveLedger, liveBillCal]) {  // 同步落账后开着的层跟着新
    if (!live) continue;
    if (!live.pane.isConnected) { live.cleanup(); continue; }   // 层拆了 (关层动画放完)
    live.refresh();
  }
});

// ---------- 明细层 (批次 4b: 挖财明细页全量) ----------
function renderLedgerView(target) {   // target = .pane-scroll (层里的滚动本体)
  const pane = target.parentElement;
  const q = s => target.querySelector(s);
  const saved = loadLS("bk-ledger-v2", null) || {};
  const st = { mode: "all", gran: "day", shift: 0, from: "", to: "",
               grp: "day", sort: "time", mini: true, ...saved };
  if (!["all", "year", "month", "gran"].includes(st.mode)) st.mode = "all";
  if (!["quarter", "week", "day"].includes(st.gran)) st.gran = "day";
  if (!LG_GRP.some(g => g[0] === st.grp)) st.grp = "day";
  if (st.sort !== "amount") st.sort = "time";
  st.shift = Math.max(0, Number(st.shift) || 0);
  const save = () => saveLS("bk-ledger-v2", st);
  if (window.LG_HANDOFF) {          // 报表「明细」方块携口径进来 (顶掉当前口径)
    Object.assign(st, window.LG_HANDOFF);
    window.LG_HANDOFF = null;
    save();
  }
  let list = [];         // 口径+筛选下的账目 (新→旧; refresh 重算)
  let units = [];        // 渲染单元序列 (分组方式决定; 懒加载按单元画)
  let drawn = 0;         // 已画的单元数 (单向窗口: 从最新的组往下画)
  let batch = false, picked = new Set();

  target.innerHTML =
    '<div class="lg-head">' +
      '<div class="rp-bar"><div class="lg-chips" role="group" aria-label="统计口径">' +
        '<button type="button" data-mode="all">全部</button>' +
        '<button type="button" data-mode="year">年</button>' +
        '<button type="button" data-mode="month">月</button>' +
        '<button type="button" data-mode="gran">更多</button>' +
      '</div></div>' +
      '<div class="rp-sel"><div class="rp-sel-in"></div>' +
        '<button type="button" class="rp-flt" aria-label="高级筛选">' + RP_ICON_FLT +
        '<i class="rp-flt-n" hidden></i></button></div>' +
    '</div>' +
    '<div class="lg-stats"></div>' +
    '<div class="lg-mini"></div>' +
    '<div class="lg-sec"></div>' +
    '<div class="lg-list"></div>' +
    '<div class="lg-more"></div>' +
    '<div class="lg-empty" hidden>还没有账目</div>' +
    '<div class="lg-end" hidden></div>';
  const listEl = q(".lg-list");
  bindEntryList(listEl);   // 行机器 (左滑删除/点行改账) — 只绑 .entry 行,
                           // 批量行是 .db-row 不沾

  // 层自带底栏 [日历|记一笔] (几何贴 #tab-bar: --tab-h 高); 批量态换 [删除(N)]
  const bar = document.createElement("div");
  bar.className = "lg-bar";
  pane.appendChild(bar);
  function updateBar() {
    bar.innerHTML = batch
      ? `<button type="button" class="db-del" ${picked.size ? "" : "disabled"}>删除(${picked.size})</button>`
      : '<button type="button" data-act="cal">' +
        '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" ' +
        'stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="5.5" ' +
        'width="16" height="14.5" rx="2.5"/><path d="M8 3.5v3.5M16 3.5v3.5M4 10.5h16"/>' +
        '<path d="M8.5 14.5h2M13.5 14.5h2M8.5 17.5h2"/></g></svg><span>日历</span></button>' +
        '<button type="button" data-act="add">' +
        '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" ' +
        'stroke-width="2.1" stroke-linecap="round"><circle cx="12" cy="12" r="8.6"/>' +
        '<path d="M12 8.2v7.6M8.2 12h7.6"/></g></svg><span>记一笔</span></button>';
  }
  bar.addEventListener("click", async e => {
    if (batch) {                       // 批量删除 (复选框选中的整批入回收站)
      if (!e.target.closest("button.db-del") || !picked.size) return;
      const okDel = await confirmSheet(pane, `删除这 ${picked.size} 笔账目？`);
      if (!okDel) return;
      for (const id of picked) {
        const it = entries.find(x => x.id === id);
        if (it) { it.deleted = true; it.updatedAt = new Date().toISOString(); dirty.add(id); }
      }
      persist();
      batch = false; picked.clear();
      render(); scheduleSync();        // render 发 bk-render → 本层跟着重铺
      return;
    }
    const btn = e.target.closest("button[data-act]");
    if (!btn) return;
    if (btn.dataset.act === "cal") {   // 从明细进账单日历: 不吃主栏的垫底
      const bcPane = pushView("bill-cal");
      if (bcPane) bcPane.dataset.from = "ledger";
    } else {
      openSheet(null);
    }
  });

  // ---- 迷你趋势图 = 支出折线 (挖财实测形态: 离群大额压扁的支出线), 可收起 ----
  function miniHtml() {
    const [from, to] = repRangeOf(st);
    const bm = bucketFill(repBuckets(from, to), list);
    return `<button type="button" class="lg-mini-tg" aria-label="${st.mini ? "收起" : "展开"}趋势图">` +
      (st.mini ? LG_CHEV_UP : LG_CHEV_DOWN) + `</button>` +
      (st.mini ? '<div class="lg-mini-ch">' +
        trendSvg(bm, "expense", "line", { h: 112, pt: 14 }) + '</div>' : "");
  }

  // ---- 节标: 常态 = 「账单明细」+ 3 图标; 批量态 = [全选|批量管理|完成] ----
  function secHtml() {
    if (batch)
      return '<button type="button" class="db-all">全选</button>' +
        '<span class="lg-sec-bt">批量管理</span>' +
        '<button type="button" class="db-done">完成</button>';
    return '<b>账单明细</b><div class="lg-icons">' +
      '<button type="button" data-ic="grp" aria-label="分组统计方式">' + LG_ICON_GRP + '</button>' +
      '<button type="button" data-ic="batch" aria-label="批量管理">' + RP_ICON_BATCH + '</button>' +
      `<button type="button" data-ic="sort" aria-label="组内排序">${st.sort === "amount" ? LG_ICON_SORT_AMT : LG_ICON_SORT_TIME}</button>` +
      '</div>';
  }

  // ---- 分组机器: 口径+筛选的账目 → 渲染单元序列 ----
  function gheadHtml(name, inc, exp) {   // 组头: 名 | 净额 | 收支拆分
    const net = inc - exp;
    return `<div class="lg-ghead"><b>${esc(name)}</b>` +
      `<span class="tot${net < 0 ? " e" : " i"}">${net < 0 ? "-" : ""}${lgAmt(Math.abs(net))}</span>` +
      `<span class="sub">收 ${lgAmt(inc)} 支 ${lgAmt(exp)}</span></div>`;
  }
  function monCardHtml(mon, t) {         // 月汇总卡 (逐日组的跨月处)
    const bal = t.inc - t.exp;
    return `<div class="lg-mon"><b>${+mon.slice(5, 7)}月</b><span class="yr">${+mon.slice(0, 4)}</span>` +
      `<span class="sums"><span class="i">收 ${lgAmt(t.inc)}</span>` +
      `<span class="${bal < 0 ? "e" : "i"}">${bal < 0 ? "-" : ""}${lgAmt(Math.abs(bal))}</span>` +
      `<span class="e">支 ${lgAmt(t.exp)}</span></span></div>`;
  }
  function rowSet(items, withDate) {     // 行批: 常态 = .entry (滑删/点改);
    return items.map(e => batch          // 批量 = .db-row + 行首复选框 (不绑手势)
      ? flatRowHtml(e, withDate, true).replace('<div class="sw-body">',
          `<button type="button" class="db-chk${picked.has(e.id) ? " on" : ""}" aria-label="选择">` +
          `${picked.has(e.id) ? RP_CHK : RP_CHK_OFF}</button><div class="sw-body db-body">`)
      : flatRowHtml(e, withDate)).join("");
  }
  function unitHtml(u) {
    if (u.d === "html") return u.s;
    if (u.d === "grp")
      return `<div class="lg-grp">${u.head}${rowSet(u.items, true)}</div>`;
    if (u.d === "rows") return rowSet(u.items, true);   // 平铺行批 (无组头)
    const [y, m, dd] = u.date.split("-");   // 日组: 头收·支恒两值都报 (零也报)
    const wd = WEEK[new Date(+y, +m - 1, +dd).getDay()];
    const dayIn = u.items.filter(e => e.kind === "income").reduce((s, e) => s + e.amount, 0);
    const dayOut = u.items.filter(e => e.kind !== "income").reduce((s, e) => s + e.amount, 0);
    return `<div class="day-group" data-date="${u.date}">` +
      `<div class="day-head"><span>${+m}/${+dd} 周${wd}</span>` +
      `<span>收${lgAmt(dayIn)} 支${lgAmt(dayOut)}</span></div>` +
      `<div class="entries">${rowSet(u.items, false)}</div></div>`;
  }
  function buildUnits() {
    const out = [];
    const sortItems = items => st.sort === "amount"    // 组内排序: 金额↓ ↔ 时间↓
      ? [...items].sort((a, b) => Math.abs(b.amount) - Math.abs(a.amount))
      : items;                                          // 时间档 = list 本身新→旧
    if (st.grp === "flat") {              // 平铺: 无组头, 行流 (LG_CHUNK 行一单元)
      const items = sortItems(list);
      for (let i = 0; i < items.length; i += LG_CHUNK)
        out.push({ d: "rows", items: items.slice(i, i + LG_CHUNK) });
      return out;
    }
    if (st.grp === "day") {               // 逐日: 跨月垫月卡 + 日组 (月档整层一
      const byDay = new Map();            // 个月, 不垫)
      for (const e of list) {
        if (!byDay.has(e.date)) byDay.set(e.date, []);
        byDay.get(e.date).push(e);
      }
      let prevMon = "";
      const monTot = new Map();           // 月卡值跟筛选走 (从当前 list 现算)
      for (const e of list) {
        const mon = e.date.slice(0, 7);
        const t = monTot.get(mon) || { inc: 0, exp: 0 };
        if (e.kind === "income") t.inc += e.amount; else t.exp += e.amount;
        monTot.set(mon, t);
      }
      for (const [date, items] of byDay) {
        const mon = date.slice(0, 7);
        if (st.mode !== "month" && mon !== prevMon) {
          prevMon = mon;
          out.push({ d: "html", s: monCardHtml(mon, monTot.get(mon)) });
        }
        out.push({ d: "day", date, items: sortItems(items) });
      }
      return out;
    }
    // 逐月/大类/小类/标签: 组头 + 组内条目 (行自带全日期时间); 类别/标签组按
    // |净额| 降序 (挖财「组按总额降序」), 月组按时间新→旧; 多标签笔在各标签
    // 各记一次, 无标签入「无标签」组
    const byKey = new Map();
    const add = (key, e) => {
      let g = byKey.get(key);
      if (!g) { g = { key, items: [], inc: 0, exp: 0 }; byKey.set(key, g); }
      g.items.push(e);
      if (e.kind === "income") g.inc += e.amount; else g.exp += e.amount;
    };
    for (const e of list) {
      if (st.grp === "month") add(e.date.slice(0, 7), e);
      else if (st.grp === "top") add(String(e.category || "其他").split("/")[0], e);
      else if (st.grp === "sub") add(String(e.category || "其他"), e);
      else if (e.tags && e.tags.length) for (const t of e.tags) add(t, e);
      else add("无标签", e);
    }
    let groups = [...byKey.values()];
    if (st.grp === "month") groups.sort((a, b) => b.key.localeCompare(a.key));
    else groups.sort((a, b) => Math.abs(b.inc - b.exp) - Math.abs(a.inc - a.exp));
    for (const g of groups) {
      const name = st.grp === "month" ? `${g.key.slice(0, 4)}年${+g.key.slice(5, 7)}月` : g.key;
      out.push({ d: "grp", head: gheadHtml(name, g.inc, g.exp), items: sortItems(g.items) });
    }
    return out;
  }

  function drawMore() {         // 往下再展开一段 (哨兵进视野/首屏没填满都会走到这)
    if (drawn >= units.length) return;
    const html = [];
    const end = Math.min(drawn + LG_CHUNK, units.length);
    for (let i = drawn; i < end; i++) html.push(unitHtml(units[i]));
    drawn = end;
    listEl.insertAdjacentHTML("beforeend", html.join(""));
    const more = drawn < units.length;
    q(".lg-more").hidden = !more;
    q(".lg-end").hidden = more || !list.length;
    if (!more && list.length) {         // 到底了: 报个最早的月份
      const first = list[list.length - 1].date;
      q(".lg-end").textContent =
        `到底了 · 最早记到 ${+first.slice(0, 4)}年${+first.slice(5, 7)}月`;
    } else if (q(".lg-more").getBoundingClientRect().top <
               target.getBoundingClientRect().bottom + 120) {
      drawMore();               // 一屏没填满: 接着喂 (观察器只认"进入视口"的边沿)
    }
  }

  function refresh(keepScroll) {          // 重铺 (铺层/切口径/翻档/数据变了都走这)
    const y = keepScroll ? target.scrollTop : 0;
    list = repScopeList(st, bkFilterLoad());
    repChipsSync(q(".lg-chips"), st);
    repSelSync(q(".rp-sel-in"), st);
    repFltBadge(q(".rp-flt"));
    // 三统计块 (恒三块各档同构): 结余 = 收-支; 笔数带在标签里各数各的
    let exp = 0, inc = 0, nExp = 0, nInc = 0;
    for (const e of list) {
      if (e.kind === "income") { inc += e.amount; nInc++; }
      else { exp += e.amount; nExp++; }
    }
    const bal = inc - exp;
    q(".lg-stats").innerHTML =
      `<div class="lg-st"><i>结余</i>` +
      `<b class="${bal < 0 ? "e" : "i"}">${bal < 0 ? "-" : ""}${lgAmt(Math.abs(bal))}</b></div>` +
      `<div class="lg-st"><i>支出(${nExp})</i><b class="e">${lgAmt(exp)}</b></div>` +
      `<div class="lg-st"><i>收入(${nInc})</i><b class="i">${lgAmt(inc)}</b></div>`;
    q(".lg-mini").innerHTML = miniHtml();
    q(".lg-sec").innerHTML = secHtml();
    q(".lg-sec").classList.toggle("batch", batch);
    units = buildUnits();
    drawn = 0;
    listEl.innerHTML = "";
    listEl.classList.toggle("flat-list", st.grp === "flat");
    q(".lg-empty").hidden = list.length > 0;
    updateBar();
    drawMore();
    target.scrollTop = y;
  }

  // ---- 头部事件: chips/选择器/筛选 = 报表同一副共用件 ----
  bindRepChips(pane, q(".lg-chips"), st, () => { save(); refresh(false); });
  bindRepSel(pane, q(".rp-sel"), st, () => { save(); refresh(false); });
  q(".rp-flt").addEventListener("click", () =>
    openFilterSheet(pane, { cats: true, tags: true }, () => refresh(true)));

  // 迷你图收起/展开 (只重铺图, 列表不动)
  q(".lg-mini").addEventListener("click", e => {
    if (!e.target.closest("button.lg-mini-tg")) return;
    st.mini = !st.mini;
    save();
    q(".lg-mini").innerHTML = miniHtml();
  });

  // 节标区: 3 图标 (分组面板/进批量/排序切换) 或批量态的 全选/完成
  q(".lg-sec").addEventListener("click", e => {
    if (batch) {
      if (e.target.closest("button.db-all")) {   // 全选 = 翻已画出的行 (见即所选)
        const rows = [...listEl.querySelectorAll(".db-row")];
        const allOn = rows.length > 0 &&
          rows.every(r => picked.has(r.dataset.id));
        rows.forEach(r => allOn ? picked.delete(r.dataset.id) : picked.add(r.dataset.id));
        syncChks(); updateBar();
        return;
      }
      if (e.target.closest("button.db-done")) { batch = false; picked.clear(); refresh(true); return; }
      return;
    }
    const ic = e.target.closest("button[data-ic]");
    if (!ic) return;
    if (ic.dataset.ic === "grp") {
      openActSheet(pane, "分组统计方式", LG_GRP,
        g => { if (g) { st.grp = g; save(); refresh(false); } });
    } else if (ic.dataset.ic === "batch") {
      batch = true; picked.clear(); refresh(true);
    } else {                       // 排序: 金额↓ ↔ 时间↓ 即切即重排
      st.sort = st.sort === "time" ? "amount" : "time";
      save(); refresh(true);
    }
  });
  function syncChks() {            // 批量复选框就地翻 (不整层重铺)
    listEl.querySelectorAll(".db-row").forEach(r => {
      const on = picked.has(r.dataset.id);
      const chk = r.querySelector(".db-chk");
      chk.classList.toggle("on", on);
      chk.innerHTML = on ? RP_CHK : RP_CHK_OFF;
    });
  }
  listEl.addEventListener("click", e => {
    if (!batch) return;            // 批量态: 只认复选框 (行身点按不进编辑)
    const chk = e.target.closest("button.db-chk");
    if (!chk) return;
    const id = chk.closest(".db-row").dataset.id;
    picked.has(id) ? picked.delete(id) : picked.add(id);
    syncChks(); updateBar();
  });

  // 懒加载哨兵: root 钉在层的滚动本体上 (观察的是层内滚位, 不是页面)
  new IntersectionObserver(es => {
    if (es[0].isIntersecting) drawMore();
  }, { root: target, rootMargin: "900px" }).observe(q(".lg-more"));

  refresh();
  liveLedger = {                // render() 发 bk-render 时跟着重铺 (滚位保住)
    pane,
    refresh: () => {
      const y = target.scrollTop;
      refresh();
      target.scrollTop = y;
    },
    cleanup: () => { liveLedger = null; }
  };
}

// ---------- 账单日历层 ----------
function renderBillCalView(target) {
  let mon = curMonth();         // 看着的月 (开页回本月, ‹ › 翻; 不存本地)

  target.innerHTML =
    '<div class="month-nav bc-head">' +
      `<button type="button" class="bc-prev" aria-label="上月">${LG_CHEV_L}</button>` +
      '<span class="m-title bc-title"></span>' +
      `<button type="button" class="bc-next" aria-label="下月">${LG_CHEV_R}</button>` +
    '</div>' +
    `<div class="bc-week">${WEEK.map(w => `<span>${w}</span>`).join("")}</div>` +
    '<div class="bc-grid"></div>' +
    '<div class="bc-foot"></div>';
  const grid = target.querySelector(".bc-grid");

  function gridHtml() {         // 大日历 (挖财 67×77 格): 日期 + 支/收两行,
                                // 点日 = 记一笔预填该日; 尾部补下月灰字补足 42 格
                                // (恒高 — 翻月时格子数不变层不跳)
    const [y, m] = mon.split("-").map(Number);
    const first = new Date(y, m - 1, 1).getDay();
    const days = new Date(y, m, 0).getDate();
    const per = new Map();
    for (const [date, items] of feedGroups) {
      if (!date.startsWith(mon)) continue;
      let exp = 0, inc = 0;
      for (const e of items) {
        if (e.kind === "income") inc += e.amount; else exp += e.amount;
      }
      per.set(date, { exp, inc });
    }
    const today = todayStr();
    let html = "";
    for (let i = 0; i < first; i++) html += '<div class="bc-day blank"></div>';
    for (let d = 1; d <= days; d++) {
      const date = `${mon}-${pad(d)}`;
      const s = per.get(date);
      // 三个槽位常驻 (没数也占行 — 主页日历同款, 整列对得齐); 金额给足位数
      // (挖财大格装得下, 不学主页格子的千/万缩写)
      html += `<button type="button" class="bc-day${date === today ? " today" : ""}" data-date="${date}">` +
        `<span class="d">${d}</span>` +
        `<span class="e">${s && s.exp > 0 ? s.exp.toFixed(2) : ""}</span>` +
        `<span class="i">${s && s.inc > 0 ? "+" + s.inc.toFixed(2) : ""}</span></button>`;
    }
    for (let d = 1; d <= 42 - first - days; d++)
      html += `<div class="bc-day after"><span class="d">${d}</span></div>`;
    return html;
  }

  function refresh(dir) {       // dir = 翻月方向 (网格顺着滑入, 主页日历同款
                                // 方向约定), 0 = 初铺/数据刷新不演
    const [y, m] = mon.split("-").map(Number);
    target.querySelector(".bc-title").textContent = `${y}年${m}月`;
    grid.innerHTML = gridHtml();
    const t = feedMonths.get(mon) || { expense: 0, income: 0 };
    const bal = t.income - t.expense;
    // 日均结余: 本月按已过天数摊, 往月按整月摊 (没过完的月整摊会把均值压虚低)
    const elapsed = mon === curMonth() ? new Date().getDate() : new Date(y, m, 0).getDate();
    const avg = bal / elapsed;
    const cls = v => (v < 0 ? "e" : "i");
    target.querySelector(".bc-foot").innerHTML =
      `<div><i>总结余</i><b class="${cls(bal)}">${bal < 0 ? "-" : ""}${lgAmt(Math.abs(bal))}</b></div>` +
      `<div><i>日均结余</i><b class="${cls(avg)}">${avg < 0 ? "-" : ""}${lgAmt(Math.abs(avg))}</b></div>`;
    if (dir) {
      grid.classList.remove("cal-l", "cal-r");
      void grid.offsetWidth;    // 重放式 class + reflow (连点几下每趟都演)
      grid.classList.add(dir > 0 ? "cal-r" : "cal-l");
    }
  }

  grid.addEventListener("click", e => {
    const btn = e.target.closest("button[data-date]");
    if (btn) openSheet(null, btn.dataset.date);   // 点日 = 记一笔预填该日 (与主页同一入口)
  });
  target.querySelector(".bc-head").addEventListener("click", e => {
    const nav = e.target.closest("button");
    if (!nav) return;
    const delta = nav.classList.contains("bc-prev") ? -1 : 1;
    mon = monthAdd(mon, delta);
    refresh(delta);
  });

  refresh(0);
  liveBillCal = {               // 数据变了 (记一笔/删/同步) 网格和结余跟着新
    pane: target.parentElement,
    refresh: () => refresh(0),
    cleanup: () => { liveBillCal = null; }
  };
}
