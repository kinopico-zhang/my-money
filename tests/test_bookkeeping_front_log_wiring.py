"""前端遥测接线测试 (1.18.12): front-log 最先装, boot 报版本全集,
看图/同步成败打点, 服务器端点 + 滚动。拆自 receipts_wiring (200 帽)。"""
from pathlib import Path

_STATIC = Path(__file__).resolve().parent.parent / "app" / "bookkeeping" / "static"


def test_front_log_wiring():
    """前端遥测 (1.18.12 用户令「多加前端日志, 不要瞎猜」): front-log.js
    最先装; boot 报 JS 版本全集; 看图成败打点; sync 成败打点; 服务器端
    front-log 路由 + 2MB 滚动。"""
    html = (_STATIC / "bookkeeping.html").read_text(encoding="utf-8")
    boot = (_STATIC / "bookkeeping-boot.js").read_text(encoding="utf-8")
    sync = (_STATIC / "bookkeeping-sync.js").read_text(encoding="utf-8")
    receipts = (_STATIC / "bookkeeping-receipts.js").read_text(encoding="utf-8")
    front = (_STATIC / "bookkeeping-front-log.js").read_text(encoding="utf-8")
    # 装车序: 打点发送器在所有业务脚本之前 (boot 都能报)
    assert html.index("bookkeeping-front-log.js") < html.index("bookkeeping-boot.js")
    assert 'bookkeeping-front-log.js?v=1"' in html
    assert 'bookkeeping-receipts.js?v=19"' in html
    assert 'bookkeeping-boot.js?v=19"' in html
    assert 'bookkeeping-sync.js?v=11"' in html
    # boot 报版本全集 (设备跑哪代代码, 服务器一眼可见)
    assert 'logFront("boot"' in boot
    assert "s2.src.split" in boot
    # 看图成败 + sync 成败 + 运行错
    assert 'logFront("img-ok"' in receipts
    assert 'logFront("img-fail"' in receipts
    assert 'logFront("sync-ok"' in sync
    assert 'logFront("sync-fail"' in sync
    assert "js-error" in front and "js-rejection" in front
    # 服务器端点
    routes = (Path(__file__).resolve().parent.parent / "app" / "bookkeeping"
              / "front_log_routes.py").read_text(encoding="utf-8")
    assert '@router.post("/front-log")' in routes
    assert "front-doctor.jsonl" in routes
    assert "append_jsonl" in routes
