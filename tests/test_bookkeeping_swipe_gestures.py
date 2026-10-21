"""横滑手势测试 (1.15.0 手势军令, 2.0 报表推倒重写后重整): 手势驱动的硬规矩
不变 — 推入层返回 = 指针拖拽跟手 (过 1/4 或甩劲才收), 断触根治三件套 (pan-x
放行/单向滚动器掐横向橡皮筋/触摸看门认领右向) 全数在岗; 1.15.0 的两处自研
跟手件随版面退役 (防回魂钉): 筛选两页分页器 (flt-pager) → 弹层 + 选择页,
报表日历三网格拖轨 (rc-track) → openRangeCal 单月弹层 ‹ › 翻月, 大月份水印
(rc-month-bg) 一并退役。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_existing_swipes_stay_gesture_driven():
    """大盘巡检: 推入层返回 = 指针拖拽跟手 (锁定锥判过才接管, 过 1/4 或甩劲
    才收, 否则弹回) — 已是手势驱动, 钉住别回退成「先划够数再放动画」的旧做
    法; 账单日历翻月 = ‹ › 钮 + 方向滑入动画 (重放式 class, 拖轨退役)。"""
    push = _static("bookkeeping-push.js")
    css = _static("css/bookkeeping-panes.css")
    assert "setPointerCapture" in push and 'pane.style.transition = "none";' in push \
        and "dx <= width / 4 && !flick" in push
    # 断触根治 (2026-10-17 用户报「右划/边缘返回总被断触取消, my-music 没
    # 有这个问题」) 三块拼图, my-music 同款: ① 层身放行 pan-x — touch-action
    # 只裁原生滚动不派发事件, 之前 pan-y 让整条链 (含 button 的 manipulation)
    # 拒掉横向平移, iOS 认出横移就地 pointercancel, 手势跟到一半被掐死;
    # ② 层内纵向滚动器全配 overflow-x: hidden — 只写 overflow-y 时 x 按
    # auto 算, iOS 给单向滚动器也配横向橡皮筋, 橡皮筋一接管横拖同样掐
    # (层滚动本体/弹框身 bs-body/图标栅格 cm-icons); ③ 判横收 45° 一把尺
    # (10-09 的 63° 边缘锥是误诊 — 锥比浏览器轴向锁宽, 抢到的斜划全被判回
    # 竖滚)。图片禁拖影
    assert "touch-action: pan-x pan-y;" in css \
        and "horizontal = dx > 0 && Math.abs(dx) > Math.abs(dy);" in push \
        and "const edge = startX <= 28;" not in push
    for blk in (".push-pane .pane-scroll {", ".push-pane .bk-sheet .bs-body {",
                ".push-pane .cm-icons {"):
        body = css.split(blk, 1)[1].split("}", 1)[0]
        assert "overflow-x: hidden" in body, f"{blk} 没掐横向橡皮筋"
    assert ".push-pane img { -webkit-user-drag: none; }" in css \
        and "右划别拖出图片幽灵" in css
    # 断触根治第二轮 (10-17 用户复验「还不够丝滑」): 光放行 pan-x 拦不住
    # 浏览器的滚动锁 — 手稍斜, 底下的竖向滚动器中途赢下竞速就 pointercancel,
    # 层跟到一半弹回。触摸看门 (my-music 1.8.18 同款思路, 放宽到全层): 右向
    # 坐实 (过 6px, 抢在浏览器自家 slop 之前) 就 preventDefault 把触摸认领
    # 到底; 左向 (行左滑删除)/竖向 (滚列表)/弹框里 (框有自己的手势) 不掺和
    assert 'pane.addEventListener("touchmove", (event) => {' in push \
        and "{ passive: false });" in push \
        and "if (guardRight) { event.preventDefault(); return; }" in push \
        and "guardRight = dx > 0 && Math.abs(dx) > Math.abs(dy);" in push \
        and "Math.abs(dx) < 6 && Math.abs(dy) < 6" in push \
        and 'event.target.closest("#cat-modal, .bk-sheet, .rp-gmenu")' in push
    # 弹框/粒度菜单上起手不拖层: 2.0 的 rp-gmenu 也入列 (菜单浮层自己收)


def test_retired_gesture_machinery_stays_gone():
    """1.15.0 两处自研跟手件随 2.0 版面退役 (防回魂): 筛选两页 = 底部弹层
    (类别/标签行点进选择页, 无横滑分页 — openFilterSheet); 报表日历 = 单月
    弹层 openRangeCal (‹ › 翻月重铺, 无三网格拖轨/无跟手橡皮筋/无大月份水
    印); 自研 scroll-snap/拖轨/换月钟机器全部退役 — 手势驱动只剩推入层返回
    与行左滑删除两处 (都有专门测试)。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    # 筛选分页器 (flt-*) 退役
    for gone in ("flt-pager", "flt-page", "fltStride", "scroll-snap"):
        assert gone not in js, f"旧筛选分页器 {gone} 回魂了"
    for gone in (".flt-pager", ".flt-page", "scroll-snap"):
        assert gone not in css, f"旧筛选分页版面 {gone} 回魂了"
    # 报表日历拖轨 (rc-*) 退役: 三网格轨道/影子月/水印全拆
    for gone in ("rc-track", "rc-pm", "rc-nm", "rc-ghost", "rc-clip",
                 "rc-month-bg", "calJump", "calSettle", "calSwallow", "calBusy",
                 "gridOf"):
        assert gone not in js, f"旧日历拖轨机器 {gone} 回魂了"
    for gone in (".rc-track", ".rc-ghost", ".rc-clip", ".rc-month-bg", ".rc-d"):
        assert gone not in css, f"旧日历拖轨版面 {gone} 回魂了"
    # 2.0 报表日历的替代件在岗 (钉在 gran_menu 的 openRangeCal): 单月网格 +
    # ‹ › 翻月, 无拖轨; 翻月滑入动画只在账单日历 (bc-grid, 钉在 ledger)
    assert "function openRangeCal(pane, opts, onPick)" in js \
        and "cal-in-l" not in js
