"""账单日历层 (bill-cal, bookkeeping-ledger.js 后半): 首页月头点开的独立日历
页。拆自 test_bookkeeping_ledger.py (200 行帽 — 家规拆新文件)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_bill_calendar_view():
    """账单日历 (bill-cal, 首页月头点开的独立日历页): ‹ › 翻月 (开页回本月,
    不存本地 — 主页日历恒当前月, 翻月归这页), 大日历 42 格恒高 (头补空白/
    尾补下月灰字 — 翻月时格子数不变层不跳), 金额给足位数不缩写 (挖财大格
    装得下, 主页格子的千/万缩写不进来); 点日 = 记一笔预填该日; 底部总结余/
    日均结余 (本月按已过天数摊, 往月按整月摊); 翻月网格顺着方向滑入。"""
    js = _static("bookkeeping-ledger.js")
    assert "function renderBillCalView(target)" in js
    assert "let mon = curMonth();" in js
    assert "const delta = nav.classList.contains(\"bc-prev\") ? -1 : 1;" in js
    assert "mon = monthAdd(mon, delta);" in js and "refresh(delta);" in js
    assert '`${y}年${m}月`' in js                     # 月头标题
    # 42 格恒高: 头部空白 + 尾部下月灰字
    assert '<div class="bc-day blank"></div>' in js
    assert "for (let d = 1; d <= 42 - first - days; d++)" in js
    assert '<div class="bc-day after"><span class="d">${d}</span></div>' in js
    # 今日胶囊 + 金额: 支出裸数字 / 收入带 +, 全位数 (toFixed(2))
    assert "const today = todayStr();" in js
    assert '${date === today ? " today" : ""}' in js
    assert "${s && s.exp > 0 ? s.exp.toFixed(2) : \"\"}" in js
    assert '"+" + s.inc.toFixed(2)' in js
    assert "calAmt" not in js                         # 千/万缩写是主页小格的规矩
    # 点日 = 记一笔预填该日 (与主页日历同一入口)
    assert "openSheet(null, btn.dataset.date);" in js
    # 底部: 总结余 / 日均结余 (本月按已过天数摊 — 没过完整摊会压虚低)
    assert "<i>总结余</i>" in js and "<i>日均结余</i>" in js
    assert "const elapsed = mon === curMonth() ? new Date().getDate()" in js
    assert "const avg = bal / elapsed;" in js
    # 翻月动画: 重放式 class + reflow (连点几下每趟都演), 复用报表日历的 keyframes
    assert 'grid.classList.remove("cal-l", "cal-r");' in js
    assert "void grid.offsetWidth;" in js
    assert 'grid.classList.add(dir > 0 ? "cal-r" : "cal-l");' in js
    assert "liveBillCal = {" in js and "refresh: () => refresh(0)," in js
    css = _static("css/bookkeeping-panes.css")
    grid = css.split(".push-pane .bc-grid {")[1].split("}")[0]
    assert "grid-template-columns: repeat(7, 1fr);" in grid and "gap: 2px;" in grid
    assert ".push-pane .bc-day.today .d {" in css     # 今天 = 橘胶囊压白字
    assert ".push-pane .bc-grid.cal-l { animation: cal-in-l .26s ease; }" in css
