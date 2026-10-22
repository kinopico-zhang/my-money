"""推入层返回钮 (2.0 报表九轮, 2026-10-22 用户令「每个从右侧弹出的界面, 在
左上角都要加一个返回按钮」): pushView 落壳渲染完给非根层挂 .pp-back (渲染
函数整铺 innerHTML, 挂钮只能渲染后再来), 点 = 收到自己在栈里的位置 (同 Esc
收顶层); 非根层内容上沿统一再让一行钮位 (46px 带状条)。层机制主钉在
test_bookkeeping_subpages.py — 此文件是它顶满 200 行帽拆出的九轮新家。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_push_back_button_and_strip():
    """返回钮: 渲染完才挂 (innerHTML 整铺), RP_CHEV_L 左箭头, 点 =
    closePushStack 收到自己那层; 搜索页例外不挂 (顶部件自带取消收层, 全宽
    粘头不让位); 非根层 11 视图内容上沿统一 +46px 让出钮位, .pp-back 钉
    var(--content-top) 行, 左缘跟 560px 主栏对齐 (宽屏不飘)。"""
    js = _static("bookkeeping-push.js")
    panes = _static("css/bookkeeping-panes.css")
    assert 'back.className = "pp-back";' in js \
        and 'back.innerHTML = RP_CHEV_L;' in js \
        and 'if (idx >= 0) closePushStack(idx);' in js \
        and 'view !== "search"' in js
    assert "pane-back" not in js and ".pane-back" not in panes
    # 非根层让行: 11 视图统一 +46px (返回钮带状条, 挖财推入页顶栏同构)
    strip = panes.split("/* 非根层 (2.0 报表九轮")[1].split("}")[0]
    for view in ("ledger", "bill-cal", "cat-trend", "cat-bill", "day-bill",
                 "pick", "recycle", "categories", "changelog", "tags", "cyc"):
        assert f'[data-view="{view}"]' in strip, f"非根层 {view} 没让返回钮位"
    assert "padding-top: calc(var(--content-top) + 46px);" in strip
    assert ".push-pane .pp-back {" in panes \
        and "top: var(--content-top); z-index: 6;" in panes \
        and "left: max(8px, calc(50% - 312px));" in panes
    assert '.push-pane[data-view="search"] .pane-scroll { padding-top: 0; }' in panes
