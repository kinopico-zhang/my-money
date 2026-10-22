"""2.0 导航重排批 (2026-10-21) 的钉子 + 跟手批 (2026-10-22) 收口 + 连续流水批:
首页即明细 — 钉顶顶栏 (账本名+搜索, 常驻白底) + 日历卡 = 月选择器 (整卡左右
滑跟手切月, 手滑多少页面挪多少, ‹ › 钮退役 — 用户令「月份右侧的按钮删除」
+「滑动要跟手」) + 当月统计三块 (结余/支出(N)/收入(M)) + 账单流水 (日组头+
行, 连续的 — 月界不打断按月渐进, 渐进机器的钉住 test_bookkeeping_home_feed;
点日 = 列表跳到那天, 用户令「点击日历就下面列表要跟着跳转」)。
蓝封面/快捷行/月统计钉条/懒加载哨兵全数退役。底栏三槽 [明细|报表|我的]
(计划页退役) + 全局悬浮 ⊕ fab。数字由 render.js renderHomeStats/renderHomeList
现算 (feedGroups/feedMonths 口径, 与账单日历/明细下钻层同一份)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name):
    return (_BASE / name).read_text(encoding="utf-8")


def test_home_detail_skeleton():
    """首页骨架 (导航重排批 + 跟手批): 日历卡 (月头按钮 + 跟手窗 cal-view +
    网格 — ‹ › 钮随跟手滑动退役) → 统计三块 → 当月账单 (hf-list/hf-empty
    两件, 只铺所选月); 蓝封面/快捷行/月统计钉条全数退役别回魂; main 顶衬
    给钉顶顶栏让位 (封面没了, 顶衬归 main 自己)。"""
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    # 日历卡: 月头按钮 + 跟手窗 + 网格 (‹ › 切月钮随跟手滑动退役 — 跟手批)
    assert '<div class="cal-card" id="cal-card">' in html
    for pid in ("cal-title", "cal-grid"):
        assert f'id="{pid}"' in html, f"日历卡缺 {pid}"
    assert 'class="cal-view"' in html   # 跟手轨道的裁剪窗 (双页轨道在里面横移)
    assert 'id="cal-prev"' not in html and 'id="cal-next"' not in html
    assert ".cal-nav" not in css and ".cal-head {" not in css
    # 统计三块 + 当月账单
    assert '<div class="hm-stats" id="hm-stats"></div>' in html
    assert '<div class="home-feed" id="home-feed">' in html \
        and '<div class="hf-list" id="hf-list"></div>' in html \
        and '<div class="hf-empty" id="hf-empty" hidden>还没有账目</div>' in html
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
    # 点日跳组的落点让开钉顶顶栏 (栏底沿 = top-clear+46 再垫 8 透气);
    # 折叠条的高恒算进去 — 跳组的目的地日历必已滚出 (条必钉住), 现读态
    # 会拿点击瞬间算矮落点, 滚到半路条钉住组就落进条后面
    assert (".home-feed .day-group { scroll-margin-top: "
            "calc(var(--top-clear) + 46px + 44px + 8px); }") in css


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


def test_home_month_switching_drag():
    """选月机器 (render.js, 跟手批): 日历就是月选择器 — homeMon 状态 +
    applyHomeMon 落月四件重铺 (日历/折叠条/统计/列表); 切月只剩整卡滑动一条路
    (‹ › 钮退役) — 双页轨道 (.cal-track) 1:1 跟手 (手滑多少页面挪多少),
    松手过 1/4 页宽或带甩劲 (flick) 落月, 否则弹回; 未来不放 (不立轨道,
    当前月那页橡皮筋打三折跟手); 半路反向拆轨重立; 落月状态先落 (活格子
    换新月还藏在轨道后, 收尾动画演完复位)。换月动画 swap-l/swap-r (判定即
    播进场) 随跟手机器退役。"""
    render = _static("bookkeeping-render.js")
    css = _static("css/bookkeeping-page.css")
    assert 'let homeMon = "";' in render \
        and "function homeMonth() { return homeMon || curMonth(); }" in render
    # 落月三件重铺 (applyHomeMon — 账单流水与月无关, 连续的; 落月只把列表
    # 跳到那个月), 月由调用方给 (跟手轨道要铺目标月的页); render() 才是四件
    three = "renderCalendar();\n  renderCalPeek();\n  renderHomeStats();"
    assert "function applyHomeMon(mon) {" in render \
        and "monthAdd(homeMonth(), trackDir)" in render
    assert "function calGridHtml(mon) {" in render \
        and "calGridHtml(homeMonth())" in render
    assert "function renderHomeStats() {" in render \
        and "function renderHomeList() {" in render and three in render
    assert "feedMonths.get(mon) || { expense: 0, income: 0 }" in render
    # 笔数各数各的 (收一支不合笔, 挖财实测 — 与明细层同一副面孔)
    assert 'for (const e of items) e.kind === "income" ? nIn++ : nOut++;' in render \
        and "<i>支出(${nOut})</i>" in render and "<i>收入(${nIn})</i>" in render
    # 流水是连续的 (月界不打断按月渐进, 渐进机器的钉住 test_bookkeeping_home_feed);
    # 这里只钉旧机器别回魂
    assert "HF_CHUNK" not in render and "hfDrawMore" not in render \
        and "renderHomeFeed" not in render and "hf-monmark" not in render
    # 跟手轨道: buildTrack 双页并排 (克隆当前月摘 id) + dropTrack 拆轨回真值
    assert "function buildTrack(dir, target) {" in render \
        and "function dropTrack() {" in render
    assert 'cur.removeAttribute("id");' in render \
        and 'other.className = "cal-grid";' in render \
        and 'track.className = "cal-track";' in render
    assert "base = dir === 1 ? 0 : -viewW;" in render
    # 1:1 跟手: 轨道位移 = 基点 + 钳过的 dx (起点这头钉死)
    assert "const dx2 = trackDir === 1 ? Math.min(0, dx) : Math.max(0, dx);" in render
    assert "translateX(${base + dx2}px)" in render
    # 横竖分家 (竖向交还滚动), 横向坐实后 preventDefault 拦轴锁竞速; 流内卡
    # 与展开层各绑一份 (展开层那份点日/点月头带收起)
    assert "function bindCalCard(card, dock) {" in render \
        and 'const grid = () => card.querySelector(".cal-grid");' in render \
        and 'bindCalCard($("#cal-card"), false);' in render \
        and 'bindCalCard($("#cal-dock .cal-card"), true);' in render \
        and "if (Math.abs(dy) >= Math.abs(dx)) { id = null; return; }" in render \
        and "e.preventDefault();" in render
    # 两头不放 (跟手批): 未来之外与过去没货 (落点还是本月 = 那头没有可去的
    # 月) 都走当前月那页橡皮筋 (0.3 倍跟手, 封顶 48) — 空月落最近有账的月
    assert "if (target > curMonth() || landedMon(target) === homeMonth()) {" in render \
        and "Math.min(Math.abs(dx) * .3, 48)" in render \
        and "function landedMon(m) {" in render \
        and "buildTrack(dir, landedMon(target));" in render
    # 半路反向: 拆了重立 (原点同脸无跳变)
    assert "if (track && trackDir !== dir) dropTrack();" in render
    # 松手判定: 过 1/4 页宽或带甩劲 (130ms 内 >30px) 落月, 否则弹回
    assert "e.timeStamp - lastT < 130 && Math.abs(lastX - x0) > 30" in render \
        and "Math.abs(dx2) > viewW / 4 || flick" in render
    # 落月 = 导航: 落点的月才是真月 (空月落最近有账的月), 状态先落 (活格子
    # 已换新月还藏着), 列表跳到那个月; 收尾动画 300ms 后拆 (track===tr 护栏)
    assert "const m = landedMon(monthAdd(homeMonth(), trackDir));" in render \
        and "applyHomeMon(m);" in render and 'jumpHomeDate(m + "-31");' in render \
        and "if (track === tr) { track = null; grid().hidden = false; }" in render
    # 尾随 click 吞掉 (跟手滑动不当点日), capture 相位拦 — 只认松手后半秒内
    # 的 click, 再晚的点按不是尾随别误吞 (真机点按自带 touchstart 会清旗,
    # 这窗兜的是鼠标/合成的晚到 click)
    assert "if (e.timeStamp - endT < 500) { e.stopPropagation(); e.preventDefault(); }" in render \
        and "}, true);" in render
    # 跟手轨道的裁剪窗 + 双页各占一半 (page.css)
    assert ".cal-view { overflow: hidden; margin-top: 6px; }" in css
    assert ".cal-track { display: flex; width: 200%; }" in css \
        and ".cal-track .cal-grid { width: 50%; flex: none; }" in css
    # 换月滑入动画 swap 类/关键帧随跟手轨道退役, ‹ › 钮全拆
    assert "swap-l" not in css and "swap-r" not in css and "cal-swap" not in css
    assert "shiftHomeMon" not in render and '$("#cal-next").hidden' not in render
    # 旧机器名别回魂 (批次 1 的 calMon/shiftCal 是另一套, 已拆)
    assert "calMon" not in render and "shiftCal" not in render


def test_home_fab_and_row_wiring():
    """全局悬浮 ⊕ (fab): 右下橘球, 压在推入层之上 (z 68 > 65) 每页都在,
    让位主栏 (69) 不遮 tab, 记一笔弹层 (70) 起被蒙层压暗; 点 = 开记一笔
    (接线在 entry-sheet — openSheet 住那)。行机器 = bindEntryList 绑
    #hf-list (左滑删/点行直开编辑, 住 boot — 装车序最后一位)。月头/点日
    接线钉住 test_bookkeeping_home_feed (跟流水跳组机器一伙)。"""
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
    # 行机器住 boot (装车序最后一位); 月头/点日的接线钉在 home_feed
    assert 'bindEntryList($("#hf-list"));' in boot \
        and "bindEntryList(" not in render \
        and "IntersectionObserver" not in boot    # 懒加载哨兵退役
