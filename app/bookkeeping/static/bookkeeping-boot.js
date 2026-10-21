// bookkeeping-boot — My Money 开局: 进页渲染/拉类别树/首同步。
// 拆自 bookkeeping.js (结构化重构, 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局)。
// 退出登录随主页菜单撤了 (住在更新日志页) —— 这里不许再接不存在的元素:
// 接 null 直接 TypeError, 连后面的 render/首同步全被带崩 (重开应用首页就空了)。
"use strict";
/* global $, render, loadCategories, syncNow, catTree, setCatColors,
          bindEntryList, hfDrawMore, updateMonbar, pushView */

/* ---------- 主页流水 + 钉顶顶栏接线 (装在最后: bindEntryList 住
   entry-sheet / pushView 住 push, 都比 render 晚几辆 — 跨模块的顶层
   调用只能放这) ---------- */
// 行机器 (左滑删除/点行进账单详情) 绑在列表容器上; 哨兵钉视口 (主页的
// 滚动本体是窗口, root 不给 = 视口)
bindEntryList($("#hf-list"));
new IntersectionObserver(es => {
  if (es[0].isIntersecting) hfDrawMore();
}, { rootMargin: "900px" }).observe($("#hf-more"));
// 钉顶顶栏 (二轮取证): resting 透明浮在封面蓝上 (白字), 页面一滚翻不透明
// 浅底冷凝 — 蓝封面随页滚走不钉住, 钉住的只是顶栏。挖财实测量级 ≈85px,
// 我们的封面行距按比例折算, 封面文字块刚要溜进栏底就翻 (阈值取小些更跟手)
const homeTop = $("#home-top");
addEventListener("scroll", () => {
  homeTop.classList.toggle("scrolled", scrollY > 24);
  updateMonbar();      // 月统计钉条 (render.js): 跨月换月/亮收随滚动走
}, { passive: true });
// 钉条贴顶栏底沿: 顶栏高吃安全区/顶带, CSS 拿不到 — 布局后量一次写进,
// 视口翻转 (安全区变) 跟着重量
const placeMonbar = () => {
  $("#hf-monbar").style.top = homeTop.getBoundingClientRect().bottom + "px";
};
placeMonbar();
addEventListener("resize", placeMonbar);
$("#ht-search").addEventListener("click", () => pushView("search"));

/* ---------- 启动 ---------- */
setCatColors(catTree);          // 缓存树里的自选图标色先灌上 (刷新前也带色)
render();
loadCategories();
syncNow();         // 首同步静默 (1.11.1: 亮条只归下拉 — 进页不再闪条)

// 全应用禁双指缩放 (跟 My Music / My Tesla 一致): body 的 touch-action: pan-y
// 挡得住安卓/桌面, iOS Safari 的捏合缩放不吃 touch-action —— 非标准手势事件
// 掐掉才是 iOS 上的真解
document.addEventListener("gesturestart", (event) => event.preventDefault());

// 1.7.4 的子页预热 (拉独立子页的 HTML/CSS/JS 进 HTTP 缓存) 随 1.8.0 退役:
// 设置/统计/类别管理/更新日志不再是独立网页, 住进推入层 — 层的骨架与脚本
// 本来就随主页一起装好了, 点开即画, 无物可预热。
