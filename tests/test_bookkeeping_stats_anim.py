"""报表切换动效 (2.0 报表十一轮, 2026-10-23 用户令「报表切换页面加一些动效」):
口径/维度/步进/筛选一换 stats 整身重铺, .rp-body 带方向感滑入 — 维度 tab 往
右走从右进/往左走从左进 (RP_TABS 下标差定方向), 其余 (口径 chips/步进/筛选/
数据回写) 统一上浮淡入; 机器同 bill-cal 翻月一副: 类摘净 + reflow + 重挂
重放 (连切几趟每趟都演)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_stats_switch_animation():
    """重铺动效: 三副 keyframes (l/r/u) + .rp-body 挂类; JS 侧摘净类三枚 →
    重铺 → reflow → 挂当趟方向, 用完归位上浮; 维度 tab 点按按 RP_TABS 下标
    差定方向 (往右走 r/往左走 l); 展开折叠只重铺本段排行, 不动 .rp-body
    (不重演)。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    assert 'let bodyAnim = "rp-in-u";' in js
    assert 'body.classList.remove("rp-in-l", "rp-in-r", "rp-in-u");' in js \
        and "void body.offsetWidth;" in js \
        and "body.classList.add(bodyAnim);" in js \
        and 'bodyAnim = "rp-in-u";' in js
    # 维度 tab 方向: RP_TABS 下标差 (趋势→大类 = 往右走, 从右进)
    assert 'bodyAnim = RP_TABS.findIndex(t => t[0] === b.dataset.dim) >' in js \
        and '? "rp-in-r" : "rp-in-l";' in js
    for key in ("rp-in-l", "rp-in-r", "rp-in-u"):
        assert f"@keyframes {key} {{ from {{ transform: translate" in css, f"缺 {key} 关键帧"
        assert f".push-pane .rp-body.{key} {{ animation: {key} .26s ease; }}" in css
    # 非方向档上浮 (14px), 方向档横滑 ±26px — 跟 bill-cal 翻月同一副身法
    assert "@keyframes rp-in-u { from { transform: translateY(14px); opacity: 0; } }" in css
    assert "translateX(-26px)" in css and "translateX(26px)" in css
    # 折叠器只重铺本段排行 (不整身重演) — 展开收起不带动画
    assert "box.innerHTML = ranksHtml(sd.rows, secOpen[sec.dataset.sk]);" in js
