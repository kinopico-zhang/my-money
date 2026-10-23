"""回收站 (stats.js renderRecycleView) + 确认面板: 墓碑列表按删除时间新→旧,
行 = 图标/类别末段/日期时间/金额/恢复钮; 恢复走确认面板 (okLabel 换文案 —
恢复确认顶「删除」钮是 4d 探针期抓出的 bug, 确认后 undeleted + 落盘同步。
列表实时重铺 (bk-render 族)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_recycle_view_and_confirm_sheet():
    js = _static("bookkeeping-stats.js")
    assert "function renderRecycleView(target)" in js
    # 墓碑列表: 只看 deleted, 按 updatedAt 新→旧; 空态文案
    assert "entries.filter(e => e.deleted)" in js \
        and '(b.updatedAt || "").localeCompare(a.updatedAt || "")' in js \
        and '<div class="cb-empty" hidden>回收站是空的</div>' in js
    # 行: 类别末段 + 月/日时间 (十五轮去年份) + 删除标 + 金额 + 恢复钮
    rec_date_pin = ('class="l2">${+e.date.slice(5, 7)}/${+e.date.slice(8, 10)}'
                    ' ${e.time || ""} 删除</div>')
    assert 'class="rc-row" data-id="${esc(e.id)}"' in js \
        and rec_date_pin in js \
        and 'class="rc-undo">恢复</button>' in js
    # 恢复: 确认面板 (恢复文案 + 确认钮跟语境走「恢复」) → undeleted + 落盘
    assert 'const b = e.target.closest("button.rc-undo");' in js
    restore_pin = ('`恢复「${it.category ? it.category.split("/").pop() : "未分类"} '
                   '${(it.kind === "income" ? "+" : "-")'
                   ' + Number(it.amount).toFixed(2)}」？`, "恢复");')
    assert restore_pin in js
    # 确认面板: okLabel 参数换确认钮文案 (默认删除); 两钮 删除/恢复 + 取消
    assert 'function confirmSheet(pane, msg, okLabel = "删除")' in js \
        and '`<button type="button" class="rp-act rp-act-del">${esc(okLabel)}</button>`' in js
    assert "it.deleted = false;" in js and "dirty.add(it.id);" in js \
        and "persist(); render(); scheduleSync();" in js
    # 回收站挂在报表族活层登记里 (数据变了列表跟着新)
    assert 'RP_LIVE.push({ pane: target.parentElement, refresh });' in js
