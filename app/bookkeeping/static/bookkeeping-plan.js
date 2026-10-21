// bookkeeping-plan — 计划页 (2.0 首页矫正批 2026-10-21 底栏四槽的一枚 tab
// 根层; 同日账户槽应用户令删, 资产总览页随槽退役, 本文件只剩计划)。计划 =
// 挖财「计划」tab 的应付计划: 四窗卡 今天/近7天/近30天/今年 (周期账规则的
// next_date 落在窗内的支出合计 — 只看下一笔, 不往前补发生) + 待付清单
// (全部规则按下一笔排, 周期账管理层同款行) + 右上 + (记一笔里点「周期」立
// 一条) 与「管理周期账」入口 (增删在周期账清单层)。
// 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局。
"use strict";
/* global esc, pad, todayStr, openSheet, pushView, cycleText,
          LG_CHEV_R */
/* exported renderPlanView */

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
