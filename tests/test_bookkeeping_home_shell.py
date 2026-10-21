"""2.0 挖财复刻批次 1 (底座换血) + 首页矫正批 (2026-10-21 二轮取证) 的钉子:
首页蓝渐变封面 (填 iOS 27 顶带) + 钉顶顶栏 (账本名+搜索, 滚动冷凝) + 快捷行
+ 日历卡 + 账单流水 (日历下内嵌铺到底) + 月统计钉条 (三轮取证: 深滚时钉在
冷凝顶栏下, 跨月换月) + 底栏四槽中央 morph 的橘 ⊕ (账户槽 2026-10-21 删)。
封面数字/预算条由 renderCover 现算 (feedMonths 当月口径), 预算读 localStorage
bk-budget-v1 (设置输入批次 4 落); 快捷行明细/日历/周期账全走推入层 (明细 =
账目瀑布流层, 日历 = 账单日历层 — 挖财首页不翻月, 月头点开的就是它)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name):
    return (_BASE / name).read_text(encoding="utf-8")


def test_home_cover_skeleton():
    """封面骨架 (挖财首页同款): 本月支出大数字 + 收入/结余行 + 月预算条
    (设了才亮, 超支翻红); 铺到 y=0 填系统磨砂带 — 顶衬钉在 --top-clear 下,
    蓝渐变在黑带下成「深蓝状态栏」观感 (ios27-pwa-top-blur 对策)。顶衬另
    加 68px 给钉顶顶栏让位 (resting 态白字浮在封面蓝上)。"""
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    assert '<section class="cover" id="cover">' in html
    for pid in ("cov-expense", "cov-income", "cov-balance", "cov-budget",
                "cb-fill", "cb-used", "cb-total"):
        assert f'id="{pid}"' in html, f"封面缺 {pid}"
    assert 'class="quick-row" id="quick-row"' in html
    for q in ("ledger", "calendar", "cyc"):
        assert f'data-q="{q}"' in html, f"快捷行缺 {q} 格"
    cover = css.split(".cover {")[1].split("}")[0]
    assert "margin: 0 -16px;" in cover   # 负边距破 main 侧衬, 渐变全出血
    assert "linear-gradient(180deg, var(--cover-1), var(--cover-2));" in cover
    assert "padding: calc(var(--top-clear) + 68px) 16px 34px;" in cover
    main = css.split("main {")[1].split("}")[0]
    assert "padding: 0 16px" in main    # main 不再垫顶: 顶衬归封面 (带由蓝底填)
    # 预算条: 白 26% 底槽 + 白芯, 超支翻红警示 (挖财封面同款语义)
    assert "background: rgba(255,255,255,.26);" in css \
        and ".cov-budget.over .cb-track i { background: var(--red); }" in css
    # 快捷行三格骑在封面下沿 (负 margin 压上), 白卡软影是封面蓝投下来的
    assert "margin: -22px 0 12px;" in css.split(".quick-row {")[1].split("}")[0]
    assert "box-shadow: 0 4px 14px rgba(105,140,200,.18);" in css


def test_home_top_bar_and_feed_skeleton():
    """首页矫正批 (二轮取证 2026-10-21): 钉顶顶栏 = 账本名 + 搜索放大镜 —
    resting 透明浮在封面蓝 (白字), 滚动后 (.scrolled) 翻不透明浅底冷凝 +
    发丝线 (挖财实锤: 蓝封面随页滚走, 钉住的只是顶栏); 账单流水 = 日历卡下
    内嵌 feed (日组头+账目行, 全出血无月卡 — 那套在明细层); 月统计钉条 =
    深滚时钉在顶栏下 (挖财 sticky 月头: 日历顶刚过钉线就亮, 跨月边界换月);
    底栏四槽 [计划|⊕/首页|报表|我的] (账户/计划批次 1 曾砍回编, 账户槽
    2026-10-21 应用户令再删 — 无账户维度)。"""
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    # 顶栏骨架 + 冷凝态
    assert '<header class="home-top" id="home-top">' in html \
        and '<span class="ht-title">我的账本</span>' in html \
        and 'class="ht-search" id="ht-search"' in html
    top = css.split(".home-top {")[1].split("}")[0]
    assert "position: fixed; top: 0;" in top and "z-index: 60;" in top \
        and "max-width: 560px; margin: 0 auto;" in top and "color: #fff;" in top
    scrolled = css.split(".home-top.scrolled {")[1].split("}")[0]
    assert "background: rgba(237,242,249,.96);" in scrolled \
        and "color: var(--ink-1);" in scrolled
    # 顶栏行为: 滚动听翻 .scrolled (阈值 24px), 搜索 = 推入搜索层 (接线住
    # boot — 装车序最后一位, 跨模块顶层调用放这)
    boot = _static("bookkeeping-boot.js")
    assert 'homeTop.classList.toggle("scrolled", scrollY > 24);' in boot
    assert '$("#ht-search").addEventListener("click", () => pushView("search"));' in boot
    # 账单流水骨架: hf-list/hf-more/hf-end/hf-empty 四件 + 全出血
    assert '<div class="home-feed" id="home-feed">' in html \
        and '<div class="hf-list" id="hf-list"></div>' in html \
        and '<div class="hf-more" id="hf-more"></div>' in html \
        and '<div class="hf-empty" id="hf-empty" hidden>还没有账目</div>' in html
    feed = css.split(".home-feed {")[1].split("}")[0]
    assert "margin: 0 -16px;" in feed      # 全出血 (负边距破 main 侧衬)
    assert ".home-feed .entries { border-radius: 0; }" in css   # 满屏宽不收圆角
    assert ".home-feed .day-head { padding: 0 16px 6px; }" in css  # 组头找齐版心
    # 月统计钉条 (三轮取证 2026-10-21): 挖财 sticky 月头 — 深滚时钉在冷凝
    # 顶栏下 (收/支/结余), 日历顶刚过钉线就亮, 跨月边界换月; 默认整条哑掉
    assert '<div class="hf-monbar" id="hf-monbar">' in html
    assert 'class="hm-row"' in html and 'class="hm-stats"' in html
    monbar = css.split(".hf-monbar {")[1].split("}")[0]
    assert "position: fixed; left: 0; right: 0; z-index: 59;" in monbar \
        and "max-width: 560px; margin: 0 auto;" in monbar \
        and "opacity: 0; transform: translateY(-8px); pointer-events: none;" in monbar
    assert ".hf-monbar.show { opacity: 1; transform: none; }" in css
    assert ".hf-monmark { height: 0; }" in css   # 月界标记零高不占版面
    # 钉条机器住 render (数字/换月/推挤), 滚动听住 boot (装车序末位 —
    # updateMonbar 是跨模块接线, 顶层调用只许放那, 探针 2026-10-21 抓的规矩)
    render = _static("bookkeeping-render.js")
    assert "function updateMonbar() {" in render \
        and "renderSyncStrip();\n  updateMonbar();" in render
    assert 'html += `<div class="hf-monmark" data-mon="${mon}"></div>`;' in render
    assert "feedMonths.get(mon) || { expense: 0, income: 0 }" in render
    # 换月推挤方向跟滚动走 (往深滚 = 新月从下顶上来, 回滚从上落回)
    assert 'translateY(${older ? "100%" : "-100%"})' in render
    assert "updateMonbar();      // 月统计钉条 (render.js)" in boot
    assert "$(\"#hf-monbar\").style.top = homeTop.getBoundingClientRect().bottom" in boot
    # 底栏四槽: 计划/报表/我的 + 中央 ⊕/首页 morph (账户槽删)
    for tab in ("plan", "stats", "mine"):
        assert f'data-tab="{tab}"' in html, f"底栏缺 {tab} 槽"
    assert 'data-tab="accounts"' not in html \
        and "renderAccountsView" not in _static("bookkeeping-push.js")   # 账户槽退役别回魂
    assert 'class="tb-add" id="tab-add"' in html \
        and 'class="tb-home" data-tab="home"' in html
    assert "四槽等宽: 计划 | 中央 | 报表 | 我的" in css


def test_home_feed_windowing_and_day_group():
    """流水懒加载 (与明细层同思路但单向): HF_CHUNK 一批, 哨兵钉视口 (主页的
    滚动本体是窗口本身); 数据签名不变不重建 (滚位天然保住), 变了重建后先喂
    到原深度再还滚位; dayGroupHtml 是日组的单源模板 (明细层逐日档同一副,
    行渲染函数可注入); 行机器 = bindEntryList (左滑删/点行进账单详情)。"""
    render = _static("bookkeeping-render.js")
    assert "const HF_CHUNK = 10;" in render
    assert "function dayGroupHtml(date, items, rowHtml) {" in render \
        and "function renderHomeFeed() {" in render and "renderHomeFeed();" in render
    # 签名闸 + 滚位还原
    assert "if (feedSig === hfBuilt) return;" in render
    assert "const y = window.scrollY;" in render \
        and "window.scrollTo(0, y);" in render
    # 递归喂满整条预拉带 (探针 2026-10-21 抓的哑火死角: 哨兵落在带内
    # 120~900px — 观察器只认进带边沿不重报, 递归门得跟 rootMargin 同一条带)
    assert "window.innerHeight + 900)" in render
    assert "document.documentElement.scrollHeight < y + window.innerHeight" in render
    # 哨兵 (root 不给 = 视口) + 到底报最早月份在 render; 行机器绑 #hf-list
    # 与哨兵observe在 boot (bindEntryList 住 entry-sheet, 比 render 晚三辆 —
    # 顶层调它就是 ReferenceError, 探针 2026-10-21 抓的)
    assert "到底了 · 最早记到" in render
    boot = _static("bookkeeping-boot.js")
    assert 'new IntersectionObserver(es => {' in boot \
        and '{ rootMargin: "900px" }).observe($("#hf-more"));' in boot
    assert 'bindEntryList($("#hf-list"));' in boot
    assert "bindEntryList(" not in render


def test_render_cover_and_quick_row_wiring():
    """封面数字现算 (renderCover, render 每趟带着画): feedMonths 当月口径,
    结余 = 收-支 (负数带负号); 预算条读 bk-budget-v1, 超支挂 .over + 槽宽
    封顶 100%; 快捷行三格全走推入层 (batch 3: ledger/bill-cal/cyc —
    scrollIntoView 过渡期锚点跳退役, 直落不演 smooth 的老规矩跟着不需要)。"""
    render = _static("bookkeeping-render.js")
    assert "function renderCover()" in render and "renderCover();" in render
    assert "feedMonths.get(curMonth())" in render
    assert 'localStorage.getItem("bk-budget-v1"' in render
    assert 'box.classList.toggle("over", st.expense > budget);' in render
    assert 'Math.min(st.expense / budget, 1) * 100 + "%";' in render  # 槽宽封顶
    assert 'pushView(cell.dataset.q === "ledger" ? "ledger"' in render
    assert ': cell.dataset.q === "calendar" ? "bill-cal" : "cyc");' in render
    assert "scrollIntoView" not in render   # 页内锚点跳退役 (全走推入层)
    # ⊕ 接线在 entry-sheet (原 #fab 的活): 中央钮开记一笔
    sheet = _static("bookkeeping-entry-sheet.js")
    assert '$("#tab-add")' in sheet and "openSheet(null)" in sheet
    assert '$("#fab")' not in sheet   # fab 退役, 老挂点不回潮
