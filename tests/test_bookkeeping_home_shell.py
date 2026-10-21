"""2.0 导航重排批 (2026-10-21) 的钉子: 首页即明细 — 钉顶顶栏 (账本名+搜索,
常驻白底) + 日历卡 = 月选择器 (‹ › 切月 + 整卡左右滑, 用户令「直接可以左右
切换」) + 当月统计三块 (结余/支出(N)/收入(M)) + 当月账单 (日组头+行, 只铺
所选月); 蓝封面/快捷行/月统计钉条/懒加载哨兵全数退役。底栏三槽
[明细|报表|我的] (计划页退役, 用户令「计划一页不需要」) + 全局悬浮 ⊕ fab
(用户令「+号改成全局悬浮」)。数字由 render.js renderHomeStats/renderHomeList
现算 (feedGroups/feedMonths 口径, 与账单日历/明细下钻层同一份)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name):
    return (_BASE / name).read_text(encoding="utf-8")


def test_home_detail_skeleton():
    """首页骨架 (导航重排批): 日历卡 (月选择器: ‹ › 钮 + 月头按钮 + 网格) →
    统计三块 → 当月账单 (hf-list/hf-empty 两件, 只铺所选月 — 懒加载哨兵
    hf-more/hf-end 退役); 蓝封面/快捷行/月统计钉条全数退役别回魂; main 顶衬
    给钉顶顶栏让位 (封面没了, 顶衬归 main 自己)。"""
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    # 日历卡: ‹ 月头 › 三件套 (‹ › 是新回编的切月路 — 批次 3 曾退役)
    assert '<div class="cal-card" id="cal-card">' in html
    for pid in ("cal-prev", "cal-title", "cal-next", "cal-grid"):
        assert f'id="{pid}"' in html, f"日历卡缺 {pid}"
    # 统计三块 + 当月账单
    assert '<div class="hm-stats" id="hm-stats"></div>' in html
    assert '<div class="home-feed" id="home-feed">' in html \
        and '<div class="hf-list" id="hf-list"></div>' in html \
        and '<div class="hf-empty" id="hf-empty" hidden>这个月还没有账目</div>' in html
    # 退役件防回魂: 封面/快捷行/钉条/懒加载哨兵
    for gone in ('id="cover"', 'id="quick-row"', 'id="hf-monbar"', 'id="hf-more"',
                 'id="hf-end"', "cov-expense", "cb-fill", 'data-q=', "hm-mon"):
        assert gone not in html, f"{gone} 该退役了别回魂"
    assert ".cover {" not in css and ".quick-row {" not in css \
        and ".hf-monbar {" not in css and ".hf-more {" not in css \
        and "--cover-1" not in css and ".tb-add {" not in css
    # main 顶衬给顶栏让位 (顶栏高吃安全区/顶带, 按栏内容折 46)
    main = css.split("main {")[1].split("}")[0]
    assert "padding: calc(var(--top-clear) + 46px) 16px" in main
    # 当月账单全出血 (负边距破 main 侧衬), 满屏宽白条不收圆角
    assert "margin: 0 -16px;" in css.split(".home-feed {")[1].split("}")[0]
    assert ".home-feed .entries { border-radius: 0; }" in css
    assert ".home-feed .day-head { padding: 0 16px 6px; }" in css


def test_home_top_bar_solid_and_tabs():
    """钉顶顶栏: 常驻白底 + 发丝线 (蓝封面退役后不再有透明 resting 态 —
    滚动冷凝 morph .scrolled 一并退役); 搜索 = 推入搜索层 (接线住 boot —
    装车序最后一位, 跨模块顶层调用放这)。底栏三槽 [明细|报表|我的]:
    明细 = 首页 (data-tab="home"), 计划槽退役; tab 字色 jz 口径 (默认 #999
    激活 #333, 橘只归悬浮 ⊕)。"""
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    # 顶栏骨架 + 常驻白底
    assert '<header class="home-top" id="home-top">' in html \
        and '<span class="ht-title">我的账本</span>' in html \
        and 'class="ht-search" id="ht-search"' in html
    top = css.split(".home-top {")[1].split("}")[0]
    assert "position: fixed; top: 0;" in top and "z-index: 60;" in top \
        and "max-width: 560px; margin: 0 auto;" in top \
        and "background: var(--surface);" in top \
        and "border-bottom: 1px solid var(--hairline);" in top
    assert ".home-top.scrolled" not in css   # 冷凝 morph 退役
    boot = _static("bookkeeping-boot.js")
    assert 'homeTop.classList.toggle' not in boot and "updateMonbar" not in boot
    assert '$("#ht-search").addEventListener("click", () => pushView("search"));' in boot
    # 底栏三槽: 明细/报表/我的 (明细 = 首页); 中央 morph 槽退役
    for tab in ("home", "stats", "mine"):
        assert f'data-tab="{tab}"' in html, f"底栏缺 {tab} 槽"
    assert 'data-tab="plan"' not in html and 'data-tab="accounts"' not in html \
        and 'class="tb-mid"' not in html and 'id="tab-add"' not in html
    assert "#tab-bar > button { flex: 1; }    /* 三槽等宽: 明细 | 报表 | 我的 */" in css
    assert ".tb-home" not in css and ".at-home" not in css
    assert "#tab-bar button.on svg { color: var(--ink-1); }" in css


def test_home_month_switching():
    """选月机器 (render.js): 日历就是月选择器 — homeMon 状态 + monthAdd
    (住 ledger.js, 全局) 切月, 未来不放 (› 在当前月藏掉, 记账只往过去补);
    统计三块/账单列表跟着所选月重铺, 数字口径 = feedMonths (与账单日历/
    明细下钻层同一份); 换月滑入动画顺着划的方向 (swap-l/swap-r); 整卡
    左右滑切月 (横竖分家, 横向坐实后 touchmove 全 preventDefault)。"""
    render = _static("bookkeeping-render.js")
    css = _static("css/bookkeeping-page.css")
    assert 'let homeMon = "";' in render \
        and "function homeMonth() { return homeMon || curMonth(); }" in render
    assert "function shiftHomeMon(delta, swap) {" in render \
        and "monthAdd(homeMonth(), delta)" in render
    assert 'if (next > curMonth()) return;' in render   # 未来不放
    assert '$("#cal-next").hidden = homeMonth() >= curMonth();' in render
    assert '$("#cal-prev").addEventListener("click", () => shiftHomeMon(-1, "r"));' in render \
        and '$("#cal-next").addEventListener("click", () => shiftHomeMon(1, "l"));' in render
    # 渲染三件跟着选月走: 日历 (calGridHtml 认 homeMonth) + 统计块 + 列表
    assert "const mon = homeMonth();" in render
    assert "function renderHomeStats() {" in render \
        and "function renderHomeList() {" in render \
        and "renderCalendar();\n  renderHomeStats();\n  renderHomeList();" in render
    assert "feedMonths.get(mon) || { expense: 0, income: 0 }" in render
    # 笔数各数各的 (收一支不合笔, 挖财实测 — 与明细层同一副面孔)
    assert 'for (const e of items) e.kind === "income" ? nIn++ : nOut++;' in render \
        and "<i>支出(${nOut})</i>" in render and "<i>收入(${nIn})</i>" in render
    # 只铺所选月, 无懒加载窗口 (月内组数 ≤31 直铺)
    assert 'feedGroups.filter(g => g[0].startsWith(mon))' in render \
        and "HF_CHUNK" not in render and "hfDrawMore" not in render \
        and "renderHomeFeed" not in render and "hf-monmark" not in render
    # 换月滑入动画: 新月顺着划的方向进来 (与类别格换收支同一套语言)
    assert ".cal-grid.swap-l { animation: cal-swap-l .26s ease; }" in css \
        and ".cal-grid.swap-r { animation: cal-swap-r .26s ease; }" in css \
        and "@keyframes cal-swap-l { from { transform: translateX(46px); opacity: 0; } }" in css
    # 左右滑切月: 卡上起手横竖分家, 横向坐实后 preventDefault 拦轴锁竞速
    assert 'const card = $("#cal-card");' in render \
        and "locked = Math.abs(dx) > Math.abs(dy);" in render \
        and "if (locked) e.preventDefault();" in render
    assert 'if (dx < -36) shiftHomeMon(1, "l");' in render \
        and 'else if (dx > 36) shiftHomeMon(-1, "r");' in render
    # 旧机器名别回魂 (批次 1 的 calMon/shiftCal 是另一套, 已拆)
    assert "calMon" not in render and "shiftCal" not in render


def test_home_fab_and_row_wiring():
    """全局悬浮 ⊕ (fab): 右下橘球, 压在推入层之上 (z 68 > 65) 每页都在,
    让位主栏 (69) 不遮 tab, 记一笔弹层 (70) 起被蒙层压暗; 点 = 开记一笔
    (接线在 entry-sheet — openSheet 住那)。行机器 = bindEntryList 绑
    #hf-list (左滑删/点行直开编辑, 住 boot — 装车序最后一位); 月头点开
    账单日历推入层; 点日 = 记一笔预填该日。"""
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    sheet = _static("bookkeeping-entry-sheet.js")
    render = _static("bookkeeping-render.js")
    boot = _static("bookkeeping-boot.js")
    assert '<button type="button" id="fab" aria-label="记一笔">＋</button>' in html
    fab = css.split("#fab {")[1].split("}")[0]
    assert "position: fixed; z-index: 68;" in fab \
        and "background: var(--accent); color: var(--accent-ink);" in fab \
        and "width: 52px; height: 52px; border-radius: 50%;" in fab
    assert "calc(env(safe-area-inset-bottom) + var(--tab-h) + 20px)" in fab
    assert '$("#fab").addEventListener("click", () => openSheet(null));' in sheet \
        and "$(\"#tab-add\")" not in sheet   # 中央槽挂点退役别回魂
    # 月头/点日/行机器
    assert '$("#cal-title").addEventListener("click", () => pushView("bill-cal"));' in render
    assert 'if (btn) openSheet(null, btn.dataset.date);' in render
    assert 'bindEntryList($("#hf-list"));' in boot \
        and "bindEntryList(" not in render \
        and "IntersectionObserver" not in boot    # 懒加载哨兵退役
    assert "scrollIntoView" not in render   # 页内锚点跳退役 (全走推入层)
