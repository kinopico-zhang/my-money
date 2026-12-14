"""截图放大层测试 (拆自 test_bookkeeping_receipts_wiring.py, 200 行帽):
zoom 层的迭代线 (v14 假戳 → 12-14 admin 会话裂图无言 → 顶带窜位)
单独立档, 往后放大层的钉都落这里。"""
from pathlib import Path

_STATIC = Path(__file__).resolve().parent.parent / "app" / "bookkeeping" / "static"


def test_receipt_zoom_version_stamp_and_404_reason():
    """版本戳从自家 <script> 的 ?v= 动态取 (1.18.13: v14 手抄假戳没跟
    升号, 用户误判旧缓存); 看图失败 alt 直显服务端成因 (12-14 admin
    会话看大导子图, 裂图无言 → JSON detail 进 alt/打点)。"""
    receipts = (_STATIC / "bookkeeping-receipts.js").read_text(encoding="utf-8")
    assert "const RC_JS_VER" in receipts and "currentScript.src" in receipts
    assert 'v${RC_JS_VER}' in receipts and '">v1' not in receipts
    assert 'JSON.parse(err.body || "{}").detail' in receipts


def test_receipt_zoom_drag_down_to_dismiss():
    """按住下滑退出 (12-14 用户令「截图按住往下滑退出」): 拖跟手 (浮层
    随拖变淡, 上滑不倒飞), 松手过 110 收层、不足弹回 (CSS transition
    接管); 滑完的收尾点击当场吃掉 (行滑动同款), 轻点照旧收。"""
    receipts = (_STATIC / "bookkeeping-receipts.js").read_text(encoding="utf-8")
    panes = (_STATIC / "css" / "bookkeeping-panes.css").read_text(encoding="utf-8")
    assert "function bindZoomDismiss(layer) {" in receipts
    assert "if (dy > 110) { layer.remove(); return; }" in receipts
    assert "const down = Math.max(0, dy);" in receipts   # 上滑不倒飞
    gesture = receipts.split("function bindZoomDismiss")[1]
    assert "e.preventDefault();" in gesture        # 跟手段钉住页面
    assert 'if (!moved) layer.remove();' in gesture   # 轻点收; 滑过只清旗
    img_rule = panes.split("#rc-zoom img")[1].split("}")[0]
    assert "transition: transform .25s ease;" in img_rule   # 弹回落幕
    zoom_rule = panes.split("#rc-zoom {")[1].split("}")[0]
    assert "transition: opacity .25s ease;" in zoom_rule


def test_receipt_zoom_clears_ios_top_band():
    """放大层顶带让位 (12-14 用户实报「截图太高, 窜进 PWA 上方模糊区」):
    图钉在 --top-clear 之下 (iOS27 独立模式地板 80), 高度上限跟内容区
    走 (百分比) 不再 vh 裸顶; 版本小字避开 home 条。"""
    panes = (_STATIC / "css" / "bookkeeping-panes.css").read_text(encoding="utf-8")
    zoom = panes.split("#rc-zoom {")[1].split("}")[0]
    assert "padding-top: var(--top-clear);" in zoom
    assert "env(safe-area-inset-bottom, 0px)" in zoom
    assert "max-height: 88vh" not in panes
    ver = panes.split(".rc-zoom-ver {")[1].split("}")[0]
    assert "env(safe-area-inset-bottom, 0px)" in ver
