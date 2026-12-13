"""快捷指令生成测试 (1.18.0): 模板结构 + 令牌/地址替换 + 端点鉴权与
content-disposition。模板由 python-shortcuts 离线生成 (库不进运行依赖),
这里钉的是「烤出来的是合法 plist、占位符换干净、谁下载谁的令牌」。"""
import plistlib
from pathlib import Path

_STATIC_APP = Path(__file__).resolve().parent.parent / "app" / "bookkeeping"
_RC = "/bookkeeping/api/receipt-shortcut"


def _strings(obj) -> list[str]:
    """plist 树里所有字面字符串 (找占位符/实值用)。"""
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for value in obj.values():
            out.extend(_strings(value))
    elif isinstance(obj, list):
        for value in obj:
            out.extend(_strings(value))
    return out


def test_shortcut_template_is_valid_and_uses_ascii_variables():
    """模板是合法二进制 plist; 27 个动作 (截屏→base64→收图→取值→如果→
    选列表→确认→通知); 变量名全 ASCII (库的插值正则不认中文 —— 生成时的
    坑, 留钉)。"""
    data = plistlib.loads((_STATIC_APP / "receipt_shortcut.template.shortcut"
                           ).read_bytes())
    actions = data["WFWorkflowActions"]
    assert len(actions) == 27
    idents = {a["WFWorkflowActionIdentifier"] for a in actions}
    assert "is.workflowkit.actions.take.screenshot" in idents
    assert "is.workflow.actions.downloadurl" in idents
    assert "is.workflow.actions.choosefromlist" in idents
    # 令牌占位符在模板里 (下载时替换)
    assert any("PLACEHOLDER_TOKEN" in s for s in _strings(data))
    assert any("https://placeholder.example" in s for s in _strings(data))


def test_build_shortcut_bakes_token_and_urls():
    """烤制: 令牌与两个地址 (收图/confirm) 全替换, 占位符零残留; 产出的
    是合法二进制 plist (bplist00 魔数, 可回读)。"""
    from app.bookkeeping.receipt_shortcut import build_shortcut
    token = "a" * 40
    url = "https://nas.example:8500/bookkeeping/api/receipt"
    out = build_shortcut(token, url)
    assert out[:8] == b"bplist00"
    strings = _strings(plistlib.loads(out))
    assert strings.count(token) == 2               # 收图 + 确认两个请求头
    assert url in strings                          # 收图地址
    assert any(s.endswith("/receipts/￼/confirm") for s in strings)
    assert not any("PLACEHOLDER" in s for s in strings)
    # 收图地址不带尾缀的入参被拒 (防手滑喂错端点)
    try:
        build_shortcut(token, "https://nas.example/bookkeeping")
        raise AssertionError("应拒非收图端点地址")
    except ValueError:
        pass


def test_shortcut_endpoint_serves_baked_file(usersdb):
    """端点: 会话鉴权 (401 拦未登录); 谁下载烤谁的令牌 (一人一枚); 文件
    名落 content-disposition。"""
    from fastapi.testclient import TestClient
    import app.main as m_app
    from tests.bookkeeping_sync_helpers import _user
    bare = TestClient(m_app.app)
    assert bare.get(_RC).status_code == 401
    jia, _ = _user(usersdb, "记账人甲")
    r = jia.get(_RC, headers={"host": "nas.example:8500"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/octet-stream")
    assert "UTF-8" in r.headers.get("content-disposition", "")
    assert r.content[:8] == b"bplist00"
    strings = _strings(plistlib.loads(r.content))
    assert not any("PLACEHOLDER" in s for s in strings)
    assert any("nas.example:8500" in s for s in strings)
    yi, _ = _user(usersdb, "记账人乙")
    r2 = yi.get(_RC)
    assert r2.content != r.content                 # 令牌一人一枚 (文件体不同)
