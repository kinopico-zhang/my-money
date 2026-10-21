// bookkeeping-accounts — 账户页 + 计划页 (2.0 首页矫正批 2026-10-21, 底栏
// 五槽回编的两枚 tab 根层)。账户 = 资产总览: 净资产大字 (全部账 收-支) +
// 累计收支一行 + 现金一行 (挖财的账户页要账户体系 — 转账/多账户, 我们没有
// 这个维度, 先给总览并把话说清)。计划 = 挖财「计划」tab 的应付计划: 四窗卡
// 今天/近7天/近30天/今年 (周期账规则的 next_date 落在窗内的支出合计 — 只看
// 下一笔, 不往前补发生) + 待付清单 (全部规则按下一笔排, 周期账管理层同款行)
// + 右上 + (记一笔里点「周期」立一条) 与「管理周期账」入口 (增删在周期账
// 清单层)。
// 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局。
"use strict";
/* global esc, pad, entries, todayStr, openSheet, pushView, lgAmt,
          cycleText, LG_CHEV_R */
/* exported renderAccountsView, renderPlanView */

// 开着的账户页跟着账本走 (bk-render 族): 数字现算现新, 层关了自摘
let liveAccounts = null;
document.addEventListener("bk-render", () => {
  if (!liveAccounts) return;
  if (!liveAccounts.pane.isConnected) { liveAccounts.cleanup(); return; }
  liveAccounts.refresh();
});

// ---------- 账户 (tab 根层): 净资产总览 ----------
function renderAccountsView(target) {
  function paint() {
    let inc = 0, exp = 0;         // 全部账 (回收站外) 收支合计
    for (const e of entries) {
      if (e.deleted) continue;
      if (e.kind === "income") inc += e.amount; else exp += e.amount;
    }
    const net = inc - exp;
    target.innerHTML =
      '<div class="ac-hero"><i>净资产</i>' +
      `<b class="${net < 0 ? "e" : ""}">${net < 0 ? "-" : ""}${lgAmt(Math.abs(net))}</b>` +
      `<span>累计收入 ${lgAmt(inc)} · 累计支出 ${lgAmt(exp)}</span></div>` +
      '<div class="card">' +
        '<div class="row"><span class="lbl">现金</span>' +
        `<span class="val">${net < 0 ? "-" : ""}${lgAmt(Math.abs(net))}</span></div>` +
      '</div>' +
      '<div class="ac-note">还没有账户体系 — 记的账都算现金</div>';
  }
  paint();
  liveAccounts = {
    pane: target.parentElement,
    refresh: paint,
    cleanup: () => { liveAccounts = null; }
  };
}

// ---------- 计划 (tab 根层): 应付计划四窗 + 待付清单 ----------
const PL_WINDOWS = [["today", "今天"], ["week", "近7天"],
                    ["month", "近30天"], ["year", "今年"]];
const PL_ICON_ADD = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" ' +
  'stroke="currentColor" stroke-width="2.2" stroke-linecap="round">' +
  '<path d="M12 5v14M5 12h14"/></g></svg>';

function plAddDays(iso, n) {      // 日期算术 (近7/30天窗右沿)
  const [y, m, d] = iso.split("-").map(Number);
  const t = new Date(y, m - 1, d + n);
  return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`;
}

async function renderPlanView(target) {
  let rules = null;               // null = 还没拉到; [] = 拉到了但没规则

  function inWin(next, win) {     // 下一笔落在窗口里吗 (过期 = 今天该付, 归今天)
    if (!next) return false;
    const today = todayStr();
    if (next < today) return win === "today";
    if (win === "today") return next === today;
    if (win === "week") return next <= plAddDays(today, 6);
    if (win === "month") return next <= plAddDays(today, 29);
    return next.slice(0, 4) === today.slice(0, 4);   // 今年: 年内还没付的
  }

  function paint() {
    const cards = PL_WINDOWS.map(([win, name]) => {
      const sum = rules.filter(r => r.kind !== "income" && inWin(r.next_date, win))
        .reduce((s, r) => s + Number(r.amount), 0);
      return `<div class="pl-card"><i>${name}</i><b>${sum.toFixed(2)}</b></div>`;
    }).join("");
    const rows = [...rules].filter(r => r.next_date)
      .sort((a, b) => a.next_date.localeCompare(b.next_date))
      .map(r => `
        <div class="cy-rules-row">
          <div class="cy-main">
            <span class="cy-name">${esc(r.category ? r.category.split("/").pop() : "未分类")}</span>
            <span class="cy-amt">${r.kind === "income" ? "+" : "-"}${Number(r.amount).toFixed(2)}</span>
          </div>
          <div class="cy-sub-line">${cycleText(r.cycle, r.post_day, r.post_month)}${
            r.post_time ? " " + r.post_time : ""} · 下一笔 ${r.next_date.replaceAll("-", "/")}</div>
        </div>`).join("");
    target.innerHTML =
      '<div class="pl-head"><b>应付计划</b>' +
        `<button type="button" class="pl-add" aria-label="添加计划">${PL_ICON_ADD}</button></div>` +
      `<div class="pl-cards">${cards}</div>` +
      '<div class="card">' + (rows ||
        '<div class="empty">还没有周期账 — 右上 + 去记一笔, 点「周期」立一条</div>') + '</div>' +
      '<button type="button" class="row pl-manage"><span class="lbl">管理周期账</span>' +
      `<span class="chev">${LG_CHEV_R}</span></button>`;
  }

  async function load() {         // 周期账规则走服务端 (renderCycView 同款骨架/重试)
    target.innerHTML = '<div class="pl-head"><b>应付计划</b></div>' +
      '<div class="state"><div class="spin"></div>正在读取周期账…</div>';
    try {
      const r = await fetch("/bookkeeping/api/recurring", { cache: "no-store" });
      if (r.status === 401) { location.replace("/bookkeeping/login"); return; }
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      rules = await r.json();
    } catch (_e) {
      if (!target.isConnected) return;
      target.innerHTML = '<div class="pl-head"><b>应付计划</b></div>' +
        '<div class="state"><div>加载失败, 检查网络后重试</div>' +
        '<button type="button" class="retry-btn">重试</button></div>';
      target.querySelector(".retry-btn").addEventListener("click", load);
      return;
    }
    if (target.isConnected) paint();
  }

  // 右上 + = 开记一笔 (周期在弹层里点「周期」立); 管理周期账 = 周期账清单层
  target.addEventListener("click", e => {
    if (e.target.closest("button.pl-add")) { openSheet(null); return; }
    if (e.target.closest("button.pl-manage")) pushView("cyc");
  });

  await load();
}
