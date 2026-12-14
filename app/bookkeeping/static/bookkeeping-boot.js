// bookkeeping-boot — My Money 开局: 进页渲染/拉类别树/首同步。
// 拆自 bookkeeping.js (结构化重构, 经典脚本按 bookkeeping.html 里的顺序加载, 跨模块引用走全局)。
// 退出登录随主页菜单撤了 (住在更新日志页) —— 这里不许再接不存在的元素:
// 接 null 直接 TypeError, 连后面的 render/首同步全被带崩 (重开应用首页就空了)。
// 2.0 导航重排批: 主页滚动侧的接线全退役 (滚动冷凝 morph/月统计钉条/流水
// 懒加载哨兵都随蓝封面版面一起拆了 — 首页即明细, 只铺当月不设窗口)。
"use strict";
/* global $, render, loadCategories, syncNow, maybeFullResync, catTree,
          setCatColors, bindEntryList, pushView, refreshReceipts,
          logFront, openReceiptFromUrl */

/* ---------- 主页接线 (装在最后: bindEntryList 住 entry-sheet / pushView 住
   push, 都比 render 晚几辆 — 跨模块的顶层调用只能放这) ---------- */
// 行机器 (左滑删除/点行直开编辑) 绑在列表容器上; 只铺当月, 无懒加载哨兵
bindEntryList($("#hf-list"));
$("#ht-search").addEventListener("click", () => pushView("search"));

// 1.18.12 开机打点: 页面加载的 JS 版本全集 —— 设备跑的是哪代代码,
// 服务器一眼可见 (排障不再瞎猜; 用户令「多加前端日志」)
logFront("boot", [...document.querySelectorAll("script[src]")]
  .map(s2 => s2.src.split("/").pop()).join(" ").slice(0, 200));

/* ---------- 启动 ---------- */
setCatColors(catTree);          // 缓存树里的自选图标色先灌上 (刷新前也带色)
render();
loadCategories();
refreshReceipts();   // 截图记账 (1.17.0): 有待记草稿就在首页亮卡
openReceiptFromUrl();   // ?rc= 表单入口 (1.18.3): 快捷指令末步打开的预填表单
maybeFullResync(); // 开机全量对账自愈 (1.16.0, 住在 sync.js — 见那边注释)
syncNow(false, true);   // 首同步 = 整本对账 (1.18.15 服务器为准; 静默)

// 全应用禁双指缩放 (跟 My Music / My Tesla 一致): body 的 touch-action: pan-y
// 挡得住安卓/桌面, iOS Safari 的捏合缩放不吃 touch-action —— 非标准手势事件
// 掐掉才是 iOS 上的真解
document.addEventListener("gesturestart", (event) => event.preventDefault());

// 1.7.4 的子页预热 (拉独立子页的 HTML/CSS/JS 进 HTTP 缓存) 随 1.8.0 退役:
// 设置/统计/类别管理/更新日志不再是独立网页, 住进推入层 — 层的骨架与脚本
// 本来就随主页一起装好了, 点开即画, 无物可预热。
