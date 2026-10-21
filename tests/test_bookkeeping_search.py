"""搜索页 + 行点按直开编辑 + 计划 tab 根层 (2.0 首页矫正批, 二轮取证
2026-10-21; 账户页同日随账户槽删除退役; 账单详情中间层同批退役 — 用户令
「明细点击就直接进入编辑界面」, 详情层的编辑/复制/删除并进编辑层)。
搜索 = 首页顶栏放大镜的推入层: 字段选择器 (八项砍到五 — 账户/成员/商家
无维度) + 日期范围 + 搜索历史 (点结果行才记) + 三统计块 + 结果列 (行点按
直开编辑); 计划 = 应付计划四窗卡 (周期账规则 next_date 落窗, 只看下一笔
不补发生)。"""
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
    # 历史: 点结果行才记 (bindEntryList 先把行直开编辑, 同一容器上另一只耳朵)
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


def test_row_click_direct_edit():
    """点行直开编辑 (2.0, 用户令「明细点击就直接进入编辑界面」): 账单详情
    中间层退役 — 行机器 bindEntryList (主页流水/明细/类别账单/当日账单/搜索
    同一副) 点行就是 openSheet(entry) 预填改账, 不再推层; 原详情页的
    编辑/复制/删除并进编辑层: 层头加复制钮 (这笔全字段预填当新账记, 不带
    id — 复制态删除/复制钮都藏), 删除钮照旧二次确认; 编辑层紧凑化同批
    (用户令「排布紧凑, 不要上下滚动的元素」+「下拉手势给到关闭」)。"""
    sheet = _static("bookkeeping-entry-sheet.js")
    search = _static("bookkeeping-search.js")
    push = _static("bookkeeping-push.js")
    css = _static("css/bookkeeping-panes.css")
    sheet_css = _static("css/bookkeeping-entry-sheet.css")
    html = _static("bookkeeping.html")
    # 点行 = 直开编辑 (改账预填), 详情层退役不留尾巴
    assert "if (entry) openSheet(entry);   // 点行 = 直开编辑" in sheet
    assert 'pushView("bill-detail")' not in sheet and "window.BD" not in sheet
    assert "renderBillDetailView" not in search and "window.BD" not in search \
        and "liveDetail" not in search
    assert "bill-detail" not in push and "CTX_VIEWS" not in push \
        and "renderBillDetailView" not in push
    assert "bd-head" not in css and "bd-bar" not in css
    # 复制搬进层头: 改账才亮 (跟删除钮同一副 editingId 开关), 存的旧账
    # 现拉 (层里改了一半不带走), 不带 id 就地翻成新记
    assert 'id="sheet-copy"' in html and 'aria-label="复制"' in html
    assert '$("#sheet-copy").addEventListener("click", () => {' in sheet \
        and "openSheet({ ...cur, id: null });" in sheet
    assert '$("#sheet-del").hidden = !editingId;' in sheet \
        and '$("#sheet-copy").hidden = !editingId;' in sheet
    # 删除照旧两道闸 (dc-ok 确认); 空栈收层保险仍在 (push 侧)
    assert "keep = Math.max(keep, 0);" in push
    # 紧凑版整层不滚: flex 竖排 + 类别格是唯一的泄压阀 (自己滚), 下拽关层
    # 手势全程有效 — solid() 看格子 scrollTop (层本体从不滚)
    assert "display: flex; flex-direction: column;" in sheet_css \
        and "flex: 1; min-height: 0; align-content: start;" in sheet_css \
        and "overflow-y: auto; overscroll-behavior-y: contain;" in sheet_css
    assert "const solid = () => {" in sheet and "tiles.scrollTop < 1;" in sheet
    assert "position: sticky" not in _static("css/bookkeeping-amount-pad.css")
    # 备注从独占一行收成胶囊挤进字段行 (.note-line 退役)
    assert "note-line" not in html and ".note-line" not in sheet_css \
        and 'class="field note" id="note-btn"' in html \
        and ".field.note { flex: 1 1 auto; }" in sheet_css
    # 版本钉: 整批升号
    assert 'bookkeeping-entry-sheet.js?v=35' in html \
        and 'bookkeeping-search.js?v=2' in html \
        and 'bookkeeping-push.js?v=19' in html \
        and 'bookkeeping-ledger.js?v=6' in html \
        and 'bookkeeping-boot.js?v=13' in html


def test_plan_view():
    """计划 tab 根层: 应付计划四窗卡 今天/近7天/近30天/今年 (周期账规则
    next_date 落窗的支出合计, 过期归今天, 只看下一笔不补发生) + 待付清单
    (全部规则按下一笔排, 周期账管理层同款行) + 右上 + 与管理周期账入口;
    规则走服务端 (renderCycView 同款骨架/401 跳登录/重试)。账户页
    (净资产总览) 2026-10-21 随账户槽删除退役 — ac-* 全拆, 文件更名
    bookkeeping-plan.js 只剩计划。"""
    js = _static("bookkeeping-plan.js")
    css = _static("css/bookkeeping-panes.css")
    # 账户页拆净: 旧文件名/净资产口径/ac-* 样式都不许回魂
    assert "renderAccountsView" not in js and "liveAccounts" not in js \
        and "ac-hero" not in js \
        and ".ac-hero" not in css and ".ac-note" not in css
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


def test_push_wiring_search_plan():
    """push.js 接线: 计划是自己的 tab 根层 (无右划无 Esc, 即切); 搜索归
    首页 tab 的层级层 (账单详情中间层 2.0 退役 — 行点按直开编辑层不推层,
    语境层 CTX_VIEWS 随之拆净); 自带底栏的层挂 own-bar 让主栏让位。"""
    push = _static("bookkeeping-push.js")
    # TAB_OF: 四槽根 + 首页族的层级层 (accounts/bill-detail 已删, 别回魂)
    assert 'mine: "mine", plan: "plan",' in push \
        and 'accounts: "accounts"' not in push
    assert 'ledger: "home", "bill-cal": "home",' in push \
        and 'search: "home" };' in push
    # own-bar: 搜索入列
    assert 'const OWN_BAR = { ledger: 1, "cat-bill": 1, "day-bill": 1, pick: 1,' in push \
        and 'search: 1 };' in push
    # renderView 分发 (plan 在列, accounts/bill-detail 分支退役)
    assert 'view === "plan") renderPlanView(target);' in push \
        and 'view === "accounts")' not in push
    assert 'view === "search") renderSearchView(target);' in push \
        and "renderBillDetailView" not in push
    # 装载序: search/plan 在 ledger 之后 push 之前 (渲染函数先定义后消费)
    html = _static("bookkeeping.html")
    assert html.index("bookkeeping-ledger.js") < html.index("bookkeeping-search.js") \
        < html.index("bookkeeping-plan.js") < html.index("bookkeeping-push.js")
    assert 'bookkeeping-search.js?v=2' in html and 'bookkeeping-plan.js?v=1' in html \
        and "bookkeeping-accounts.js" not in html
    # 顶栏搜索入口 (boot.js — 跨模块顶层接线住装车序最后一位) + 底栏四槽
    # tab 挂点 (html 侧钉在 home_shell)
    boot = _static("bookkeeping-boot.js")
    assert '$("#ht-search").addEventListener("click", () => pushView("search"));' in boot
