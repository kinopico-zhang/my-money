"""报表下钻族九轮增钉 (2026-10-22): 当日账单页吃整月口径 (趋势月桶行点进,
用户报「显示 2026 年的时候, 每个月份点不进去了」) + 选择类别页默认折叠/大类
全家跟亮 (用户令「选择类别, 默认要折叠. 并且选择大类后, 所有子类要跟着一起
被选中」)。stats.js 的视图主钉在 test_bookkeeping_stats_view.py — 此文件是
它顶满 200 行帽拆出的新家 (家规拆新文件, 别往顶上摞)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_day_bill_month_mode():
    """当日账单页 (renderDayBillView) 双面: 趋势日行点进 = DB.date 当日口径
    (照旧), 全部档跨月的月桶行点进 = DB.month 整月面 (九轮) — 按月前缀过滤
    整月账目, 标题只挂年/月 (不排周几), 空文案跟着分面。"""
    js = _static("bookkeeping-stats.js")
    assert 'db.month ? e.date.startsWith(db.month) : e.date === db.date' in js
    assert '`${db.month.replaceAll("-", "/")}<i>${dayList().length}笔</i>`' in js \
        and '"这个月还没有账目"' in js and '"这一天还没有账目"' in js


def test_pick_collapse_and_family_lockstep():
    """选择类别页 (renderPickView) 九轮: 类别树默认全折叠 (大类行带 pk-exp
    展开钮, 子类展开才铺); 大类行点亮 = 全家跟亮 — 进页先 famOf 归一掉老的
    大类单钥匙 (repFilterMatch 的前缀匹配只认大类钥匙在不在), 子类动自己
    时大类钥匙随核 (半亮即摘, 不许前缀漏罩)。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    assert 'const open = new Set();      // 展开着的大类 (默认全折叠)' in js \
        and 'const famOf = k =>' in js \
        and 'sel = new Set([...sel].flatMap(famOf));' in js
    assert 'const fam = famOf(k);' in js \
        and 'fam.forEach(x => on ? sel.add(x) : sel.delete(x));' in js
    assert ('g2.subs.every(s => sel.has(`${g2.name}/${s}`))'
            ' ? sel.add(g2.name) : sel.delete(g2.name);') in js
    assert '<button type="button" class="pk-exp' in js and 'button.pk-exp' in js \
        and "RP_CHEV_D" in js
    assert ".push-pane .pk-rowline { display: flex; align-items: center; }" in css \
        and ".push-pane .pk-exp {" in css \
        and ".push-pane .pk-exp.on svg { transform: rotate(180deg); }" in css
