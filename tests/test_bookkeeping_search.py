"""搜索页 + 账单详情页 + 账户/计划 tab 根层 (2.0 首页矫正批, 二轮取证
2026-10-21)。搜索 = 首页顶栏放大镜的推入层: 字段选择器 (八项砍到五 —
账户/成员/商家无维度) + 日期范围 + 搜索历史 (点结果行才记) + 三统计块 +
结果列; 详情 = 流水/搜索行点按的推入层: 类型-类别/金额大字/字段卡 (来源认
周期 id)/自带底栏 [编辑|复制|删除]; 账户 = 净资产总览 (无账户维度全算现金);
计划 = 应付计划四窗卡 (周期账规则 next_date 落窗, 只看下一笔不补发生)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_search_view_structure():
    """搜索页骨架: 顶部件钉层顶 (sticky, 自带 --content-top — pane-scroll
    上衬归零) = 字段钮+输入框+取消 (16px 起, iOS 聚焦不缩放) + 日期范围片;
    空查询 = 搜索历史 (清空/点词回填再搜), 有词 = 三统计块 + 账单明细结果列
    (复用明细层的 .lg-stats/.lg-sec/.cb-list); 历史记法 = 点结果行才算一次
    (最新在前去重至多 8, localStorage bk-search-hist)。"""
    js = _static("bookkeeping-search.js")
    css = _static("css/bookkeeping-panes.css")
    # 字段八砍五
    assert 'const SE_FIELDS = [["all", "全部匹配"], ["cat", "类别"], ["tag", "标签"],' \
           '\n                   ["note", "备注"], ["amt", "金额"]];' in js
    assert "账户" not in js.split("SE_FIELDS")[1].split(";")[0]
    # 匹配口径: 大小写不敏感; 删掉的账不搜; 日期范围随结果
    assert "word.toLowerCase()" in js \
        and "e.date >= st.from && e.date <= st.to" in js \
        and "!e.deleted" in js
    # 取消 = 有字清字, 没字收层
    assert "if (input.value) { input.value = \"\"; st.q = \"\"; paintBody(); }" in js \
        and "closePushStack(pushStack.length - 1);" in js
    # 日期范围: openRangeCal 单日历起止各选一回, 手滑倒序自动换正
    assert 'openRangeCal(pane, { title: "开始日期", init: st.from }, d => {' in js \
        and 'if (st.to < d) st.to = d;' in js \
        and 'st.to = d2 < st.from ? st.from : d2;' in js
    # 历史: 点结果行才记 (bindEntryList 先把行送详情, 同一容器上另一只耳朵)
    assert 'seRemember(st.q.trim(), st.f)' in js \
        and 'const SE_HIST_KEY = "bk-search-hist";' in js \
        and "h.slice(0, 8)" in js
    assert 'bindEntryList(q(".se-body"));' in js
    # 自带底栏 [回收站|日历|记一笔]: 日历推 bill-cal 挂 data-from (不吃主栏垫底)
    assert 'ownBarHtml([["trash", "回收站", RP_ICON_TRASH],' in js \
        and 'pushView("recycle");' in js \
        and 'bc.dataset.from = "search";' in js \
        and "openSheet(null);" in js
    # 数据变了跟着重铺 (bk-render 族): 层关了自摘
    assert "liveSearch = {" in js and "cleanup: () => { liveSearch = null; }" in js
    # 样式: 顶部件 sticky 贴 0 背景盖满带区; 输入 16px
    assert "position: sticky; top: 0; z-index: 5;" in css \
        and "padding: var(--content-top) 16px 10px;" in css \
        and ".push-pane[data-view=\"search\"] .pane-scroll { padding-top: 0; }" in css
    assert "font-size: 16px; color: var(--ink-1);   /* 16px 起 — iOS 聚焦不缩放 */" in css


def test_bill_detail_view():
    """账单详情页: 进层前调用方把 id 塞 window.BD (bindEntryList 点行尾巴);
    头 = 类型-类别 + 金额大字 (收支色), 字段卡 时间/标签/备注/来源 (id 带
    \":\" 认周期), 脚注 记录人/记录时间; 底栏 [编辑|复制|删除] — 编辑开记一
    笔, 复制预填全字段当新账 (删除钮藏), 删除走确认框 + 墓碑 + 收层。"""
    js = _static("bookkeeping-search.js")
    sheet = _static("bookkeeping-entry-sheet.js")
    css = _static("css/bookkeeping-panes.css")
    # 点行尾巴: 进详情不直开改账 (改账走详情页「编辑」)
    assert "window.BD = { id: entry.id };" in sheet \
        and 'pushView("bill-detail");' in sheet \
        and "if (entry) openSheet(entry);" not in sheet
    assert "const bd = window.BD || {};" in js and "window.BD = null;" in js
    # 头 + 字段: 来源认周期 id, 时间带周几
    assert '${inc ? "收入" : "支出"}-${esc(cat)}' in js \
        and 'e.id.includes(":") ? "周期" : "手动"' in js \
        and ' 周${wd} ${e.time || ""}' in js
    # 底栏三钮
    assert '<button type="button" data-act="edit">编辑</button>' in js \
        and '<button type="button" data-act="copy">复制</button>' in js \
        and '<button type="button" data-act="del" class="del">删除</button>' in js
    # 复制 = 预填当新账 (id 空 + 删除钮藏); 删除 = 确认框 + 墓碑 + 落盘 + 收层
    assert "openSheet({ ...cur, id: null });" in js \
        and '$("#sheet-del").hidden = true;' in js
    assert "await confirmSheet(pane," in js \
        and "cur.deleted = true;" in js and "dirty.add(cur.id);" in js \
        and "persist();\n      render();" in js and "scheduleSync();" in js
    # 删空了 (别处删的): 层跟着收
    assert "closePushStack(pushStack.length - 1);" in js
    # 删账双收保险 (探针 2026-10-21 抓的): render() 发 bk-render, liveDetail
    # .refresh 先替详情层收一趟, 删除处理器自己的 closePushStack(-1) 再收
    # 一趟 — 空栈收层必须无事可做, 别把 undefined 拽出来读 .pane
    assert "keep = Math.max(keep, 0);" in _static("bookkeeping-push.js")
    # 文字底栏样式 (lg-bar 的 bd-bar 变体)
    assert ".push-pane .lg-bar.bd-bar button {" in css \
        and ".push-pane .lg-bar.bd-bar button.del { color: var(--red); font-weight: 600; }" in css


def test_accounts_and_plan_views():
    """账户 tab 根层: 净资产大字 (全部账 收-支, 负红) + 累计收支行 + 现金行
    (无账户体系全算现金, 把话说清); 账变了现算现新 (bk-render 族)。
    计划 tab 根层: 应付计划四窗卡 今天/近7天/近30天/今年 (周期账规则
    next_date 落窗的支出合计, 过期归今天, 只看下一笔不补发生) + 待付清单
    (全部规则按下一笔排, 周期账管理层同款行) + 右上 + 与管理周期账入口;
    规则走服务端 (renderCycView 同款骨架/401 跳登录/重试)。"""
    js = _static("bookkeeping-accounts.js")
    css = _static("css/bookkeeping-panes.css")
    # 账户: 净资产口径 = 全部账 (回收站外) 收-支
    assert "if (e.kind === \"income\") inc += e.amount; else exp += e.amount;" in js \
        and "累计收入 ${lgAmt(inc)} · 累计支出 ${lgAmt(exp)}" in js \
        and "还没有账户体系 — 记的账都算现金" in js
    assert "liveAccounts = {" in js
    # 计划: 四窗 + 窗口径 (过期归今天 / 今年 = 年内没付的)
    assert 'const PL_WINDOWS = [["today", "今天"], ["week", "近7天"],' in js
    assert "if (next < today) return win === \"today\";" in js \
        and "next.slice(0, 4) === today.slice(0, 4)" in js
    assert 'rules.filter(r => r.kind !== "income" && inWin(r.next_date, win))' in js
    # 清单行复用周期账管理层样式; 右上 + 开记一笔; 管理入口推 cyc
    assert "cy-rules-row" in js and "下一笔 ${r.next_date.replaceAll(\"-\", \"/\")}" in js \
        and 'if (e.target.closest("button.pl-add")) { openSheet(null); return; }' in js \
        and 'if (e.target.closest("button.pl-manage")) pushView("cyc");' in js
    # 规则走服务端: 401 跳登录, 失败重试
    assert 'fetch("/bookkeeping/api/recurring", { cache: "no-store" })' in js \
        and 'location.replace("/bookkeeping/login")' in js \
        and 'class="retry-btn">重试</button>' in js
    # 样式: 四窗 2×2 卡 + 计划页头
    assert "grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px;" in css \
        and ".push-pane .pl-head {" in css


def test_push_wiring_search_detail_accounts_plan():
    """push.js 接线: 账户/计划是自己的 tab 根层 (无右划无 Esc, 即切); 搜索/
    账单详情归首页 tab 的层级层; 账单详情是语境层 (CTX_VIEWS) — 栈里底下
    还有层高亮跟来路走 (首页流水/搜索/明细进的高亮首页, 类别账单进的归
    报表), 单开按 TAB_OF 兜底; 自带底栏的层挂 own-bar 让主栏让位。"""
    push = _static("bookkeeping-push.js")
    # TAB_OF: 五槽根 + 首页族的层级层
    assert 'mine: "mine", accounts: "accounts", plan: "plan",' in push \
        and 'ledger: "home", "bill-cal": "home",' in push \
        and 'search: "home", "bill-detail": "home" };' in push
    # 语境层: 高亮跟底下来路走
    assert 'const CTX_VIEWS = { "bill-detail": 1 };' in push \
        and "if (CTX_VIEWS[top.view] && pushStack.length > 1)" in push \
        and "return TAB_OF[pushStack[pushStack.length - 2].view] || \"home\";" in push
    # own-bar: 搜索/账单详情入列
    assert 'const OWN_BAR = { ledger: 1, "cat-bill": 1, "day-bill": 1, pick: 1,' in push \
        and 'search: 1, "bill-detail": 1 };' in push
    # renderView 分发四视图
    assert 'view === "accounts") renderAccountsView(target);' in push \
        and 'view === "plan") renderPlanView(target);' in push \
        and 'view === "search") renderSearchView(target);' in push \
        and 'view === "bill-detail") renderBillDetailView(target);' in push
    # 装载序: search/accounts 在 ledger 之后 push 之前 (渲染函数先定义后消费)
    html = _static("bookkeeping.html")
    assert html.index("bookkeeping-ledger.js") < html.index("bookkeeping-search.js") \
        < html.index("bookkeeping-accounts.js") < html.index("bookkeeping-push.js")
    assert 'bookkeeping-search.js?v=1' in html and 'bookkeeping-accounts.js?v=1' in html
    # 顶栏搜索入口 (boot.js — 跨模块顶层接线住装车序最后一位) + 底栏五槽
    # tab 挂点 (html 侧钉在 home_shell)
    boot = _static("bookkeeping-boot.js")
    assert '$("#ht-search").addEventListener("click", () => pushView("search"));' in boot
