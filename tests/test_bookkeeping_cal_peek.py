"""折叠日历条 + 就地展开层 (跟手批后追批 2026-10-22, 用户令「日历被顶出时缩成
固定顶栏, 点击展开成完整日历, 再拖下面的 items 又收起, 动画丝滑」+ 就地展开批
「点条就地展开, 不要滚动到最上面, 不要动下面的 items」): 日历卡滚出视口时,
所选月+收支缩成钉在顶栏下的摘要条 — 显隐纯几何 (日历底沿露在顶栏下的余量过
阈值就钉住, 阈值带滞回), 滑进滑出都从顶栏背后走 (z 59 < 60); 动效只动
transform (合成器路 — 条高恒定, 收起也走滑出动画不是瞬隐)。点条 = 展开层
#cal-dock 就地盖下来 (不滚顶, 流里的卡与 items 一个像素不动); 展开层上的
日历与流内卡同一副生成器 (renderCalendar 一趟铺两张脸)。收层遮罩 #cal-tap
垫在层下 (z 58) 接层外点按。内容与统计三块同一份口径 (feedMonths/lgAmt)。
拆自 test_bookkeeping_home_shell (模块行数超 pylint 上限)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name):
    return (_BASE / name).read_text(encoding="utf-8")


def test_home_cal_peek():
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    render = _static("bookkeeping-render.js")
    # 骨架: 顶栏下的一枚大按钮 (月头 + 收支摘要)
    assert '<button type="button" class="cal-peek" id="cal-peek" aria-label="展开日历">' in html \
        and '<span class="cp-mon" id="cp-mon"></span>' in html \
        and '<span class="cp-nums" id="cp-nums"></span>' in html
    # 内容: 所选月 + 上箭头 + 支红收绿 (与统计三块同一份口径)
    nums = '`支 <b class="e">${lgAmt(st.expense)}</b> 收 <b class="i">${lgAmt(st.income)}</b>`'
    assert "function renderCalPeek() {" in render \
        and "feedMonths.get(homeMonth()) || { expense: 0, income: 0 }" in render \
        and 'class="cp-caret"' in render and "M5.5 15L12 9L18.5 15" in render \
        and nums in render
    # 钉线跟顶栏真底沿 (栏高随字体/安全区变, CSS 的 top-clear+46 只是兜底),
    # 真变了才写平时零布局写 — 写进 --dock-line 令牌, 条与展开层共用这条线
    assert 'document.documentElement.style.setProperty("--dock-line", dock + "px");' in render \
        and "if (dock !== dockLine) {" in render
    assert ":root { --dock-line: calc(var(--top-clear) + 46px); }" in css
    # 显隐几何: 余量过阈值钉住, 阈值带滞回 (钉住侧 = 条高+6, 松开侧 = 6 —
    # 带内双稳微滚不抖; 松开侧收紧 = 余量将尽才钉, 露的那截正好被条盖住);
    # rAF 合帧
    dock_on = ("const on = card.getBoundingClientRect().bottom - dock <= "
               "(docked ? peek.offsetHeight + 6 : 6);")
    assert dock_on in render \
        and "requestAnimationFrame(update);" in render \
        and 'addEventListener("scroll", wake, { passive: true });' in render \
        and 'addEventListener("resize", wake);' in render
    # 状态没变不碰 class (transition 不重触发)
    assert "if (on !== docked) {" in render \
        and 'peek.classList.toggle("on", on);' in render
    # 点条 = 就地展开 (不滚顶); 展开层外点遮罩收层
    assert 'peek.addEventListener("click", openCal);' in render \
        and '$("#cal-tap").addEventListener("click", closeCal);' in render
    # 条身: 钉在钉线 (与展开层同一条), z 59 藏顶栏 (60) 背后, 只动 transform
    # (条高恒 44 不参与动效 — 收起也是滑出动画, 不是瞬隐)
    peek = css.split(".cal-peek {")[1].split("}")[0]
    top_pin = "position: fixed; top: var(--dock-line);"
    assert top_pin in peek and "z-index: 59;" in peek \
        and "max-width: 560px; margin: 0 auto;" in peek \
        and "height: 44px;" in peek
    assert ".cal-peek.on { transform: translateY(0); }" in css
    assert "transform: translateY(-103%);" in css   # 收起: 滑进顶栏背后
    assert "transition: transform .32s cubic-bezier(.32,.72,.35,1);" in css
    assert "--peek-h" not in css and "peek-on" not in css   # 高度令牌随恒高退役
    # 收支摘要配色: 支红收绿, tabular 数字
    for pin in (".cal-peek .cp-nums b.e { color: var(--red); }",
                ".cal-peek .cp-nums b.i { color: var(--green); }",
                "font-size: 12px; color: var(--ink-2); font-variant-numeric: tabular-nums;"):
        assert pin in css


def test_home_cal_dock_overlay():
    """就地展开层 (用户令「点收窄的日历要就地展开, 不要动下面的 items」):
    #cal-dock = 钉在钉线下方的覆盖层, transform 从顶栏背后滑下来 — 流里的
    卡与 items 一个像素不动 (纯覆盖, 不占流)。层上的日历与流内卡同一副
    生成器 (renderCalendar 一趟铺两张脸, 内容零分叉)。开合 = html.cal-open
    一个类 (层滑入 + 遮罩显形), 收起态层 pointer-events: none 不挡路。"""
    html = _static("bookkeeping.html")
    css = _static("css/bookkeeping-page.css")
    render = _static("bookkeeping-render.js")
    # 层骨架: 与流内卡同构 (cal-title 按钮 + cal-view 裁剪窗 + 网格), 独立 id
    dock_title = ('<button type="button" class="cal-title" id="dock-title" '
                  'aria-label="打开账单日历"></button>')
    assert '<div id="cal-dock">' in html and dock_title in html \
        and '<div class="cal-grid" id="dock-grid"></div>' in html
    assert '<div id="cal-tap" aria-hidden="true"></div>' in html
    # 两张脸同一副生成器: renderCalendar 一趟铺 #cal-title/#cal-grid +
    # #dock-title/#dock-grid (title/grid 各算一次, 内容零分叉)
    assert 'const title = calTitleHtml();' in render \
        and "const grid = calGridHtml(homeMonth());" in render \
        and '$("#dock-title").innerHTML = title;' in render \
        and '$("#dock-grid").innerHTML = grid;' in render
    # 展开层月头不带小箭头 (2026-10-22 用户令「日历展开后的月份右边展开箭头
    # 去掉」): 同一副生成器只分脸 — 纯 CSS 收, 不 fork 生成器; 流内卡保留
    assert "#dock-title .cal-caret { display: none; }" in _static("css/bookkeeping-page.css") \
        and 'class="cal-caret"' in render
    # 开合: 一个类管两件 (层滑入 + 遮罩显形)
    assert "let calOpen = false;" in render \
        and 'document.documentElement.classList.add("cal-open");' in render \
        and 'document.documentElement.classList.remove("cal-open");' in render \
        and "function openCal() {" in render and "function closeCal() {" in render
    dock = css.split("#cal-dock {")[1].split("}")[0]
    assert "position: fixed; top: var(--dock-line); left: 0; right: 0; z-index: 59;" in dock \
        and "max-width: 560px; margin: 0 auto; padding: 0 16px;" in dock \
        and "pointer-events: none;" in dock
    assert "html.cal-open #cal-dock { transform: translateY(0); pointer-events: auto; }" in css
    assert "#cal-dock .cal-card {" in css and "box-shadow: 0 10px 28px rgba(0,0,0,.14);" in css
    assert "#cal-tap {" in css and "position: fixed; inset: 0; z-index: 58; display: none;" in css \
        and "html.cal-open #cal-tap { display: block; }" in css
    # 层上的日历卡 = bindCalCard 第二份 (用完即收: 点日/点月头带收起)
    assert 'bindCalCard($("#cal-dock .cal-card"), true);' in render
    assert "if (dock) closeCal();" in render
