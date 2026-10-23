"""推入层返回钮 (2.0 报表九轮, 2026-10-22 用户令「每个从右侧弹出的界面, 在
左上角都要加一个返回按钮」): pushView 落壳渲染完给非根层挂 .pp-back (渲染
函数整铺 innerHTML, 挂钮只能渲染后再来), 点 = 收到自己在栈里的位置 (同 Esc
收顶层)。十轮 (2026-10-23 用户令「页面的后退按钮和标题放在一排」): 非根层
不再整条让出 46px 钮位带 — 头行左让 46px 与钮同行。十四轮 (同日用户令
「返回的按钮和旁边的文字视觉上没有对齐」): 头行恒高 46px 弹性居中 — 文字
行盒中心与钮行中心严格重合 (十轮的顶衬补法被行高漂移咬: 实际行高 ~1.45,
顶衬按行高 ~1.2 配的数, 字都低 2-4px)。层机制主钉在
test_bookkeeping_subpages.py — 此文件是九轮顶满 200 行帽拆出的家。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_push_back_button_beside_title():
    """返回钮: 渲染完才挂 (innerHTML 整铺), RP_CHEV_L 左箭头, 点 =
    closePushStack 收到自己那层; 搜索页例外不挂 (顶部件自带取消收层, 全宽
    粘头不让位); .pp-back 钉 var(--content-top) 行 (绝对定位不随内容滚),
    左缘跟 560px 主栏对齐 (宽屏不飘); 头部件与钮同行 — 头行恒高 46px 弹性
    居中 (行盒中心 = 钮行中心 23px, 十四轮), 左让 46px (钮占内容列左缘
    38px + 8px 缝)。"""
    js = _static("bookkeeping-push.js")
    panes = _static("css/bookkeeping-panes.css")
    assert 'back.className = "pp-back";' in js \
        and 'back.innerHTML = RP_CHEV_L;' in js \
        and 'if (idx >= 0) closePushStack(idx);' in js \
        and 'view !== "search"' in js
    assert "pane-back" not in js and ".pane-back" not in panes
    # 非根层上沿 = --content-top (十轮并排后不再垫钮位带, 旧值防回魂)
    strip = panes.split("/* 非根层 (2.0 报表九轮加钮")[1].split("}")[0]
    for view in ("ledger", "bill-cal", "cat-trend", "cat-bill", "day-bill",
                 "pick", "recycle", "categories", "changelog", "tags", "cyc"):
        assert f'[data-view="{view}"]' in strip, f"非根层 {view} 没走上沿令牌"
    assert "padding-top: var(--content-top);" in strip
    assert "calc(var(--content-top) + 46px)" not in panes
    assert ".push-pane .pp-back {" in panes \
        and "top: var(--content-top); z-index: 6;" in panes \
        and "left: max(8px, calc(50% - 312px));" in panes
    assert '.push-pane[data-view="search"] .pane-scroll { padding-top: 0; }' in panes
    # 头行一排 (十四轮恒高居中): 大标题 (选择页/回收站/类别管理/更新日志/
    # 标签/周期账) 恒高 46px 弹性居中 + 左让
    assert ".push-pane .pane-title {" in panes \
        and "height: 46px; display: flex; align-items: center;" in panes \
        and "padding-left: 46px; margin-bottom: 12px;" in panes
    # 类别趋势 (步进行让位) / 类别账单 (标题行恒高, 副题随缩进) / 当日账单
    # (标题行恒高, 批量管理头满宽) / 明细 (只 chips 行让位且恒高, 筛选钮贴
    # 右缘) / 账单日历 (居中月头不吃左让, 只恒高对中)
    assert ".push-pane .ct-step { height: 46px; padding-left: 46px;" in panes
    assert ".push-pane .cb-head { padding-left: 46px; }" in panes \
        and "height: 46px; display: flex; align-items: center; }" in panes
    assert ".push-pane .db-title {" in panes \
        and "height: 46px; display: flex; align-items: center;" in panes
    assert ".push-pane .lg-head { margin-bottom: 12px; }" in panes \
        and ".push-pane .lg-head .rp-bar { padding-left: 46px; height: 46px; }" in panes
    assert ".push-pane .bc-head { height: 46px; margin-bottom: 2px; }" in panes
    # 十轮顶衬补法防回魂 (被行高漂移咬过的三档衬值)
    for gone in ("padding: 8px 0 12px 46px;", "padding: 6px 0 0 46px;",
                 "padding: 10px 0 0 46px;", "padding-top: 6px;"):
        assert gone not in panes, f"旧顶衬 {gone} 回魂了"
