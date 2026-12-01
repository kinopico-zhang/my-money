// bookkeeping-search — 搜索页 (2.0 首页矫正批, 二轮取证 2026-10-21;
// 1.16.0 起改远端口径: 每次搜打 /api/search 查库 —— 本地副本在多设备/多
// 页面并发同步时会滞后甚至丢行, 「记了账搜不到」就是这么来的, 搜真账。
// 断网/接口失败回落本地副本过滤 (离线优先保留)。其余照旧:)搜索 =
// 首页顶栏放大镜推进来的层: 字段选择器 (全部匹配/类别/标签/备注/金额 — 挖财
// 八项里账户/成员/商家我们无此维度, 砍) + 输入框 (取消 = 有字清字, 没字收层)
// + 日期范围片 (起止各选一回日历) + 搜索历史 (localStorage, 点结果行才记 —
// 挖财口径) + 三统计块 + 「账单明细」结果列 (行 = flatRowHtml 带日期版, 点行
// 直开编辑); 自带底栏 [回收站|日历|记一笔] (own-bar 让主栏让位)。
// (账单详情中间层 2.0 退役: 流水/搜索行点按直开记一笔编辑 — bindEntryList
// 统一改道, 原详情页的编辑/复制/删除全数并进编辑层, 见 bookkeeping-entry-sheet。)
// 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局。
"use strict";
/* global esc, entries, pushView, closePushStack, pushStack, openSheet,
          loadLS, saveLS, lgAmt, flatRowHtml, bindEntryList, ownBarHtml,
          openActSheet, openRangeCal, repDefRange,
          RP_ICON_TRASH, LG_CHEV_DOWN */
/* exported renderSearchView */

// 匹配字段 (挖财菜单八项砍到五: 账户/成员/商家无维度)
const SE_FIELDS = [["all", "全部匹配"], ["cat", "类别"], ["tag", "标签"],
                   ["note", "备注"], ["amt", "金额"]];
const SE_HIST_KEY = "bk-search-hist";   // [{q, f}] 最新在前, 至多 8 条
const SE_ICON_CAL = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" ' +
  'stroke="currentColor" stroke-width="2.1" stroke-linecap="round" ' +
  'stroke-linejoin="round"><rect x="4" y="5.5" width="16" height="14.5" rx="2.5"/>' +
  '<path d="M8 3.5v3.5M16 3.5v3.5M4 10.5h16"/><path d="M8.5 14.5h2M13.5 14.5h2M8.5 17.5h2"/></g></svg>';
const SE_ICON_ADD = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" ' +
  'stroke="currentColor" stroke-width="2.1" stroke-linecap="round">' +
  '<circle cx="12" cy="12" r="8.6"/><path d="M12 8.2v7.6M8.2 12h7.6"/></g></svg>';

// 开着的层跟着数据走 (bk-render 族): 账变了搜索结果重铺, 层关了自摘
let liveSearch = null;
document.addEventListener("bk-render", () => {
  if (!liveSearch) return;
  if (!liveSearch.pane.isConnected) { liveSearch.cleanup(); return; }
  liveSearch.refresh();
});

// ---------- 搜索页 ----------
function seFieldLabel(f) {
  return (SE_FIELDS.find(x => x[0] === f) || SE_FIELDS[0])[1];
}

function seRemember(q, f) {       // 历史记法: 点结果行才算一次搜索 (最新在前, 去重, 至多 8)
  const h = loadLS(SE_HIST_KEY, []).filter(it => !(it.q === q && it.f === f));
  h.unshift({ q, f });
  saveLS(SE_HIST_KEY, h.slice(0, 8));
}

function seMatch(e, needle, f) {  // 匹配口径: 大小写不敏感 (挖财实测 pro 匹配备注 3 条)
  const has = s => !!s && s.toLowerCase().includes(needle);
  if (f === "cat") return has(e.category);
  if (f === "tag") return (e.tags || []).some(has);
  if (f === "note") return has(e.note);
  if (f === "amt") return has(String(Number(e.amount).toFixed(2)) + "|" + e.amount);
  return has(e.note) || has(e.category) ||
    (e.tags || []).some(has) ||
    has(String(Number(e.amount).toFixed(2)) + "|" + e.amount);
}

function renderSearchView(target) {
  const pane = target.parentElement;
  const q = s => target.querySelector(s);
  const [defFrom, defTo] = repDefRange();
  const st = { q: "", f: "all", from: defFrom, to: defTo };
  let seTimer = null;          // 远端查询防抖句柄

  target.innerHTML =
    '<div class="se-head">' +
      '<div class="se-row">' +
        '<button type="button" class="se-field"></button>' +
        '<input class="se-input" type="search" enterkeyhint="search" ' +
        'placeholder="搜索账单" autocomplete="off">' +
        '<button type="button" class="se-cancel">取消</button>' +
      '</div>' +
      '<button type="button" class="se-dates"></button>' +
    '</div>' +
    '<div class="se-body"></div>';

  function paintHead() {
    q(".se-field").innerHTML = esc(seFieldLabel(st.f)) + LG_CHEV_DOWN;
    q(".se-dates").textContent =
      `${st.from.replaceAll("-", "/")} ~ ${st.to.replaceAll("-", "/")}`;
  }

  function paintBody() {
    const body = q(".se-body");
    const word = st.q.trim();
    if (!word) {                  // 空查询: 搜索历史 (挖财「空查询+回车=全带备注账单」的怪癖不抄)
      const h = loadLS(SE_HIST_KEY, []);
      body.innerHTML =
        '<div class="se-hist"><div class="se-hist-h"><span>搜索历史</span>' +
        (h.length ? '<button type="button" class="se-hist-x">清空</button>' : "") +
        '</div>' + (h.length
          ? h.map(it => `<button type="button" class="se-hist-row" data-q="${esc(it.q)}" ` +
            `data-f="${esc(it.f)}">${esc(it.q)}<i>${esc(seFieldLabel(it.f))}</i></button>`).join("")
          : '<div class="se-hist-empty">搜过的词会留在这里</div>') + '</div>';
      return;
    }
    // 远端口径: 防抖 300ms (连键/输入法组字只在歇手后打一次服务器)
    clearTimeout(seTimer);
    seTimer = setTimeout(seQuery, 300);
  }

  async function seQuery() {    // 打服务器搜库 (见文件头注释)
    const word = st.q.trim();
    const url = `/bookkeeping/api/search?q=${encodeURIComponent(word)}` +
      `&field=${st.f}&from=${st.from}&to=${st.to}`;
    try {
      const r = await fetch(url);
      if (r.status === 401) { location.replace("/login"); return; }
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const data = await r.json();
      seRender(data.entries.map(seToLocal), word);
    } catch (_e) {             // 断网/失败: 回落本地副本 (离线照用)
      seRender(localFilter(word), word);
    }
  }

  function seToLocal(e) {       // EntryOut (snake_case) → 本地形状 (camelCase)
    return { id: e.id, date: e.date, time: e.time || "", amount: e.amount,
             kind: e.kind, category: e.category, tags: e.tags || [], note: e.note,
             deleted: e.deleted, updatedAt: e.updated_at,
             createdByName: e.created_by_name, updatedByName: e.updated_by_name };
  }

  function localFilter(word) {  // 离线回落: 旧版同口径筛本地副本
    const needle = word.toLowerCase();
    return entries.filter(e => !e.deleted && e.date >= st.from && e.date <= st.to &&
      seMatch(e, needle, st.f));
  }

  function seRender(list, word) {
    if (st.q.trim() !== word) return;   // 字还在输入: 这轮结果作废
    const body = q(".se-body");
    let inc = 0, exp = 0, nInc = 0, nExp = 0;
    for (const e of list) {
      if (e.kind === "income") { inc += e.amount; nInc++; }
      else { exp += e.amount; nExp++; }
    }
    const bal = inc - exp;
    body.innerHTML =
      '<div class="lg-stats">' +
        `<div class="lg-st"><i>结余</i><b class="${bal < 0 ? "e" : "i"}">${bal < 0 ? "-" : ""}${lgAmt(Math.abs(bal))}</b></div>` +
        `<div class="lg-st"><i>支出(${nExp})</i><b class="e">${lgAmt(exp)}</b></div>` +
        `<div class="lg-st"><i>收入(${nInc})</i><b class="i">${lgAmt(inc)}</b></div>` +
      '</div>' +
      '<div class="lg-sec"><b>账单明细</b></div>' +
      (list.length
        ? '<div class="cb-list">' + list.map(e => flatRowHtml(e, true)).join("") + "</div>"
        : '<div class="empty">没有匹配的账单</div>');
  }


  paintHead();
  paintBody();

  // 字段选择器 (选择匹配项): openActSheet 的动作面板机器直接复用
  q(".se-field").addEventListener("click", () =>
    openActSheet(pane, "选择匹配项", SE_FIELDS, k => {
      if (k) { st.f = k; paintHead(); paintBody(); }
    }));

  // 日期范围: 起止各选一回 (openRangeCal 是单日历; 手滑倒序自动换正)
  q(".se-dates").addEventListener("click", () =>
    openRangeCal(pane, { title: "开始日期", init: st.from }, d => {
      st.from = d;
      if (st.to < d) st.to = d;
      paintHead(); paintBody();
      openRangeCal(pane, { title: "结束日期", init: st.to }, d2 => {
        st.to = d2 < st.from ? st.from : d2;
        paintHead(); paintBody();
      });
    }));

  const input = q(".se-input");
  input.addEventListener("input", () => { st.q = input.value; paintBody(); });
  q(".se-cancel").addEventListener("click", () => {   // 有字清字, 没字收层
    if (input.value) { input.value = ""; st.q = ""; paintBody(); }
    else closePushStack(pushStack.length - 1);
  });

  // 正文: 历史钮 (清空/回填再搜) + 结果行点按 (bindEntryList 已把行直开
  // 编辑, 这边只补历史记账 — 两个监听都泡在同一容器上, 各干各的)
  bindEntryList(q(".se-body"));
  q(".se-body").addEventListener("click", e => {
    if (e.target.closest("button.se-hist-x")) { saveLS(SE_HIST_KEY, []); paintBody(); return; }
    const hr = e.target.closest("button.se-hist-row");
    if (hr) {                    // 点历史词 = 连字段一起回填再搜
      st.q = hr.dataset.q; st.f = hr.dataset.f;
      input.value = st.q;
      paintHead(); paintBody();
      return;
    }
    if (e.target.closest(".entry") && st.q.trim()) seRemember(st.q.trim(), st.f);
  });

  // 自带底栏 [回收站|日历|记一笔] (挖财搜索页同款)
  const bar = document.createElement("div");
  bar.className = "lg-bar";
  bar.innerHTML = ownBarHtml([["trash", "回收站", RP_ICON_TRASH],
                              ["cal", "日历", SE_ICON_CAL],
                              ["add", "记一笔", SE_ICON_ADD]]);
  bar.addEventListener("click", e => {
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    if (b.dataset.act === "trash") pushView("recycle");
    else if (b.dataset.act === "cal") {
      const bc = pushView("bill-cal");
      if (bc) bc.dataset.from = "search";   // 主栏正让位 (own-bar), 别垫它的底
    } else openSheet(null);
  });
  pane.appendChild(bar);

  liveSearch = {
    pane,
    refresh: paintBody,          // 数据变了: 结果/统计跟着新 (历史不动)
    cleanup: () => { liveSearch = null; }
  };
}
