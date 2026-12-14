"""表单通行证跳板测试 (1.18.6): 免登录换会话落表单; 票过期/错签 401。"""
import base64

from fastapi.testclient import TestClient

import app.main as m_app
from app.bookkeeping import receipt_api, receipt_draft_api
from tests.bookkeeping_sync_helpers import _user

_RC = "/bookkeeping/api/receipt"
_LIST = "/bookkeeping/api/receipts"
_TOKEN = "/bookkeeping/api/receipt-token"
_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
_OCR_TEXT = "支付成功\n￥12.50\n给·瑞幸咖啡(上梅林店)"


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(receipt_api, "_receipts_dir", lambda: tmp_path / "receipts")
    monkeypatch.setattr(receipt_draft_api, "_receipts_dir",
                        lambda: tmp_path / "receipts")
    monkeypatch.setattr(receipt_api, "ocr_receipt", lambda path: _OCR_TEXT)


def _token_of(client) -> str:
    r = client.get(_TOKEN)
    assert r.status_code == 200
    return str(r.json()["token"])


def test_receipt_form_pass_grants_session(usersdb, monkeypatch, tmp_path):
    """表单通行证跳板 (1.18.6 用户令「弹出的页面要登录, 优化体验」):
    快捷指令 Web 视图不带登录态 — form_url 的跳板验票换会话 302 落表单;
    票过期/错签 401, 错草稿号 401。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (6.0, "面馆", "牛肉面", "expense",
                                    "餐饮", "12:30", ""))
    jia, jia_user = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    body = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    form = body["form_url"]
    st = form.split("st=")[1].split("&")[0]
    rc = body["receipt_id"]
    # 无登录的裸 client: 跳板 → 302 + 会话 cookie → 落表单页
    bare = TestClient(m_app.app, follow_redirects=False)
    r = bare.get(f"/bookkeeping/form/{rc}?st={st}&rc={rc}&amt=6")
    assert r.status_code == 302
    assert r.headers["location"].startswith("/bookkeeping/?rc=")
    assert "auth=" in r.headers.get("set-cookie", "")
    # 换来的会话真能用 (带 cookie 拉列表)
    authed = TestClient(m_app.app)
    authed.cookies.update(r.cookies)
    assert authed.get(_LIST).status_code == 200
    # 票过期/错签/错草稿号: 401
    bad_exp = f"1.{rc}.{jia_user.uuid}.deadbeef"
    assert bare.get(f"/bookkeeping/form/{rc}?st={bad_exp}").status_code == 401
    assert bare.get(f"/bookkeeping/form/{rc}?st={st[:-4]}0000").status_code == 401
    assert bare.get(f"/bookkeeping/form/999?st={st}").status_code == 401


def test_front_log_endpoint(usersdb, monkeypatch, tmp_path):
    """front-log 落盘 + 字段封顶; 匿名 401。"""
    from app.bookkeeping import front_log_routes
    monkeypatch.setattr(front_log_routes, "_log_path",
                        lambda: tmp_path / "front-doctor.jsonl")
    bare = TestClient(m_app.app)
    assert bare.post("/bookkeeping/api/front-log", json={
        "ua": "x", "events": [{"line": "boot", "detail": "d"}]}).status_code == 401
    jia, _ = _user(usersdb, "记账人甲")
    r = jia.post("/bookkeeping/api/front-log", json={
        "ua": "probe-ua", "events": [
            {"t": 1, "line": "boot", "detail": "receipts.js?v=15 boot.js?v=18"},
            {"t": 2, "line": "img-fail", "detail": "HTTP 401 /receipts/9/image"}]})
    assert r.status_code == 200
    import json as _json
    rows = [_json.loads(x) for x in
            (tmp_path / "front-doctor.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert rows[0]["user"] != "匿名" and rows[0]["detail"].startswith("receipts")
    assert rows[1]["line"] == "img-fail"


def test_image_404_logs_reason(usersdb, monkeypatch, tmp_path):
    """404 自报成因 (1.18.12): 行不在/不是自己的/文件不在, 服务端落
    front-doctor —— 裂图排障不猜。"""
    from app.bookkeeping import front_log_routes
    monkeypatch.setattr(front_log_routes, "_log_path",
                        lambda: tmp_path / "front.jsonl")
    monkeypatch.setattr(receipt_api, "_receipts_dir", lambda: tmp_path / "receipts")
    monkeypatch.setattr(receipt_draft_api, "_receipts_dir",
                        lambda: tmp_path / "receipts")
    jia, _ = _user(usersdb, "记账人甲")
    # 行不在 (HTTP 体也带人话)
    r = jia.get("/bookkeeping/api/receipts/999/image")
    assert r.status_code == 404 and "没记录" in r.json()["detail"]
    # 文件不在 (行在)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a, **k: (5.0, "店", "货", "expense", "餐饮", "12:00", ""))
    tok = {"x-receipt-token": _token_of(jia)}
    body = jia.post("/bookkeeping/api/receipt", json={"image": _b64(_PNG)},
                    headers=tok).json()
    rid = body["receipt_id"]
    import json as _json
    (tmp_path / "front.jsonl").unlink(missing_ok=True)
    for f in (tmp_path / "receipts").iterdir():       # 收图真写了盘 — 删掉造缺档
        f.unlink()
    yi, _ = _user(usersdb, "记账人乙")
    # 不是自己的 (12-14 实锤场景: iPhone 会话登成 admin, 看大导子的图)
    r3 = yi.get(f"/bookkeeping/api/receipts/{rid}/image")
    assert r3.status_code == 404 and "不是当前账号" in r3.json()["detail"]
    r2 = jia.get(f"/bookkeeping/api/receipts/{rid}/image")
    assert r2.status_code == 404                      # 图文件不在
    assert "文件不在" in r2.json()["detail"]
    rows = [_json.loads(x) for x in
            (tmp_path / "front.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any(x["line"] == "img-404" and "不是自己的" in x["detail"] for x in rows)
    assert any(x["line"] == "img-404" and "图文件不在" in x["detail"] for x in rows)
