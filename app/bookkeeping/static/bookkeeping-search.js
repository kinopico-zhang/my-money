// bookkeeping-search — 搜索页 + 账单详情页 (2.0 首页矫正批, 二轮取证
// 2026-10-21)。搜索 = 首页顶栏放大镜推进来的层: 字段选择器 (全部匹配/类别/
// 标签/备注/金额 — 挖财八项里账户/成员/商家我们无此维度, 砍) + 输入框 (取消 =
// 有字清字, 没字收层) + 日期范围片 (起止各选一回日历) + 搜索历史 (localStorage,
// 点结果行才记 — 挖财口径) + 三统计块 + 「账单明细」结果列 (行 = flatRowHtml
// 带日期版, 点行进账单详情); 自带底栏 [回收站|日历|记一笔] (own-bar 让主栏让位)。
// 账单详情 = 流水/搜索行点按的推入层: 类型-类别 + 金额大字 + 字段卡 (时间/标签/
// 备注/来源 — 来源看 id 带不带":" 认周期) + 记录人/记录时间脚注 + 自带底栏
// [编辑|复制|删除] (挖财还有「更多」, 砍; 复制 = 记一笔预填该笔全字段当新账记)。
// 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局。
"use strict";
/* global $, esc, entries, dirty, persist, render, scheduleSync,
          pushView, closePushStack, pushStack, openSheet, loadLS, saveLS,
          creatorName, lgAmt, flatRowHtml, bindEntryList, ownBarHtml,
          confirmSheet, openActSheet, openRangeCal, repDefRange,
          RP_ICON_TRASH, LG_CHEV_DOWN */
/* exported renderSearchView, renderBillDetailView */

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

// 开着的层跟着数据走 (bk-render 族): 账变了搜索结果/详情字段重铺, 层关了自摘
let liveSearch = null;
let liveDetail = null;
document.addEventListener("bk-render", () => {
  for (const live of [liveSearch, liveDetail]) {
    if (!live) continue;
    if (!live.pane.isConnected) { live.cleanup(); continue; }
    live.refresh();
  }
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
    const list = entries.filter(e => !e.deleted && e.date >= st.from && e.date <= st.to &&
      seMatch(e, word.toLowerCase(), st.f));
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

  // 正文: 历史钮 (清空/回填再搜) + 结果行点按 (bindEntryList 已把行送进账单
  // 详情, 这边只补历史记账 — 两个监听都泡在同一容器上, 各干各的)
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

// ---------- 账单详情页 (流水/搜索行点按; 进层前调用方把 id 塞 window.BD) ----------
function renderBillDetailView(target) {
  const pane = target.parentElement;
  const bd = window.BD || {};
  window.BD = null;

  function fill(e) {
    const cat = e.category ? e.category.split("/").pop() : "未分类";
    const inc = e.kind === "income";
    const src = e.id.includes(":") ? "周期" : "手动";   // 周期账落的账 id = "{规则}:{日子}"
    const tags = (e.tags || []).map(t => "#" + t).join(" ");
    const [y, m, d] = e.date.split("-");
    const wd = ["日", "一", "二", "三", "四", "五", "六"][new Date(+y, +m - 1, +d).getDay()];
    target.innerHTML =
      `<div class="bd-head"><div class="bd-kind">${inc ? "收入" : "支出"}-${esc(cat)}</div>` +
      `<div class="bd-amt${inc ? " i" : " e"}">${inc ? "+" : "-"}${Number(e.amount).toFixed(2)}</div></div>` +
      '<div class="card">' +
        `<div class="row"><span class="lbl">时间</span><span class="val">${e.date.replaceAll("-", "/")} 周${wd} ${e.time || ""}</span></div>` +
        `<div class="row"><span class="lbl">标签</span><span class="val">${esc(tags || "—")}</span></div>` +
        `<div class="row"><span class="lbl">备注</span><span class="val">${e.note ? esc(e.note) : "—"}</span></div>` +
        `<div class="row"><span class="lbl">来源</span><span class="val">${src}</span></div>` +
      '</div>' +
      `<div class="bd-foot">记录人 ${esc(creatorName(e))} · 记录时间 ` +
      `${(e.updatedAt || "").slice(0, 10).replaceAll("-", "/")}</div>`;
  }

  const entry = entries.find(x => x.id === bd.id && !x.deleted);
  if (!entry) { closePushStack(pushStack.length - 1); return; }   // 点按到删账的间隙: 层直接收走
  fill(entry);

  // 自带底栏 [编辑|复制|删除] (文字钮一排; 挖财还有「更多」, 砍)
  const bar = document.createElement("div");
  bar.className = "lg-bar bd-bar";
  bar.innerHTML = '<button type="button" data-act="edit">编辑</button>' +
    '<button type="button" data-act="copy">复制</button>' +
    '<button type="button" data-act="del" class="del">删除</button>';
  bar.addEventListener("click", async e => {
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    const cur = entries.find(x => x.id === bd.id && !x.deleted);
    if (!cur) return;
    if (b.dataset.act === "edit") {
      openSheet(cur);
    } else if (b.dataset.act === "copy") {
      openSheet({ ...cur, id: null });         // 预填该笔全字段当新账记 (不带 id)
      $("#sheet-del").hidden = true;           // 复制出来的是新账, 不给删除钮
    } else {
      const cat = cur.category ? cur.category.split("/").pop() : "未分类";
      const ok = await confirmSheet(pane,
        `删除「${cat} ${cur.kind === "income" ? "+" : "-"}${Number(cur.amount).toFixed(2)}」？`);
      if (!ok) return;
      cur.deleted = true;
      cur.updatedAt = new Date().toISOString();
      dirty.add(cur.id);
      persist();
      render();                                // 发 bk-render → 底下的层自己重铺
      scheduleSync();
      closePushStack(pushStack.length - 1);    // 详情层收走
    }
  });
  pane.appendChild(bar);

  liveDetail = {
    pane,
    refresh: () => {
      const cur = entries.find(x => x.id === bd.id && !x.deleted);
      if (!cur) { closePushStack(pushStack.length - 1); return; }   // 别处删了: 层跟着收
      fill(cur);
    },
    cleanup: () => { liveDetail = null; }
  };
}
