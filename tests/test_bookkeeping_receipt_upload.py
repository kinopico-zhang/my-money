"""截图记账的上传入参形态测试 (1.18.x): MIME 折行/data: 前缀宽容 /
会话路 / 重复图回执。拆自 receipt_api/booking (200 行帽分家)。"""
import base64

from app.bookkeeping import receipt_api, receipt_draft_api
from tests.bookkeeping_sync_helpers import _user

_RC = "/bookkeeping/api/receipt"
_LIST = "/bookkeeping/api/receipts"
_TOKEN = "/bookkeeping/api/receipt-token"
_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
_OCR_TEXT = "支付成功\n￥12.50\n给·瑞幸咖啡(上梅林店)"


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _setup(monkeypatch, tmp_path, ocr_text: str = _OCR_TEXT):
    """图落临时目录 + OCR 桩 + 双路由的 _receipts_dir 桩 (导入绑定坑)。"""
    monkeypatch.setattr(receipt_api, "_receipts_dir", lambda: tmp_path / "receipts")
    monkeypatch.setattr(receipt_draft_api, "_receipts_dir",
                        lambda: tmp_path / "receipts")
    monkeypatch.setattr(receipt_api, "ocr_receipt", lambda path: ocr_text)
    return tmp_path / "receipts"


def _token_of(client) -> str:
    r = client.get(_TOKEN)
    assert r.status_code == 200
    return str(r.json()["token"])


def test_receipt_accepts_mime_wrapped_and_dataurl_base64(usersdb, monkeypatch, tmp_path):
    """宽容化 (2026-12-13 用户实报「通知显示不是合法 base64」): iOS 快捷指令
    的 Base64 输出可能带 76 字符一折的 MIME 换行或 data: URL 前缀 —— 都收;
    乱输入仍由魔数关拒。"""
    _setup(monkeypatch, tmp_path)
    client, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(client)}
    plain = _b64(_PNG)
    wrapped = "\n".join(plain[i:i + 76] for i in range(0, len(plain), 76))
    dataurl = "data:image/png;base64," + plain
    for image in (wrapped, dataurl, f" {wrapped} "):
        r = client.post(_RC, json={"image": image}, headers=token)
        assert r.status_code == 200, r.text
    assert client.post(_RC, json={"image": "这不是图"},
                       headers=token).status_code == 400


def test_receipt_accepts_session_instead_of_token(auth, monkeypatch, tmp_path):
    """会话路 (页内相册导入): 有 cookie 没令牌也通, 草稿归会话主人。"""
    _setup(monkeypatch, tmp_path)
    r = auth.post(_RC, json={"image": _b64(_PNG)})   # 无令牌头, 走 cookie
    assert r.status_code == 200, r.text
    assert r.json()["amount"] == 12.5
    assert len(auth.get(_LIST).json()) == 1

def test_receipt_duplicate_also_returns_form(usersdb, monkeypatch, tmp_path):
    """手抖双击两下 (md5 撞): 回执照给 form_url (表单照弹, 保存只记
    一笔); fmt=text 回的也是网址文本。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (3.3, "店", "", "expense", ""))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    r1 = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    r2 = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    assert r2["duplicate"] and r2["form_url"] and f"rc={r1['receipt_id']}" in r2["form_url"]
    r3 = jia.post(f"{_RC}?fmt=text", json={"image": _b64(_PNG)}, headers=token)
    assert r3.text.startswith("http://") and "rc=" in r3.text
