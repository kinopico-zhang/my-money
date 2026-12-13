"""截图记账接口测试 (1.17.0): 令牌鉴权 / 收图落草稿 (OCR 桩) / 去重 /
列表与收档 / 看图。令牌那条路 (快捷指令无 cookie) 的中间件白名单也在
test_standalone_auth 那头有口径。"""
import base64

from fastapi.testclient import TestClient

import app.main as m_app
from app.bookkeeping import receipt_api, receipt_draft_api
from tests.bookkeeping_sync_helpers import _user

_RC = "/bookkeeping/api/receipt"
_LIST = "/bookkeeping/api/receipts"
_TOKEN = "/bookkeeping/api/receipt-token"

_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64          # 1x1 占位 (OCR 桩不看内容)
_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64         # 第二张 (去重口径分开)
_OCR_TEXT = "支付成功\n￥12.50\n给·瑞幸咖啡(上梅林店)"
_LLM_NOCAT = (12.5, "瑞幸咖啡(上梅林店)", "expense", "")   # 类别没猜中: 待选路


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _setup(monkeypatch, tmp_path, ocr_text: str = _OCR_TEXT):
    """图落临时目录 + OCR 桩 (真引擎的口径在解析测试/E2E 那头盖)。"""
    monkeypatch.setattr(receipt_api, "_receipts_dir", lambda: tmp_path / "receipts")
    # draft 路由是按值导入的 _receipts_dir (导入绑定坑): 两个名字都要补桩
    monkeypatch.setattr(receipt_draft_api, "_receipts_dir",
                        lambda: tmp_path / "receipts")
    monkeypatch.setattr(receipt_api, "ocr_receipt", lambda path: ocr_text)
    return tmp_path / "receipts"


def _token_of(client) -> str:
    r = client.get(_TOKEN)
    assert r.status_code == 200
    return str(r.json()["token"])


def test_receipt_requires_valid_token(client, monkeypatch, tmp_path):
    """没令牌也没会话/令牌不对: 401 (快捷指令那头的鉴权门)。"""
    _setup(monkeypatch, tmp_path)
    for headers in ({}, {"x-receipt-token": "wrong"}):
        r = client.post(_RC, json={"image": _b64(_PNG)}, headers=headers)
        assert r.status_code == 401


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


def test_receipt_rejects_non_image(client, auth, monkeypatch, tmp_path):
    """base64 损坏 / 非图魔数 / 超限: 400/413, 草稿不落。"""
    _setup(monkeypatch, tmp_path)
    token = {"x-receipt-token": _token_of(auth)}
    assert client.post(_RC, json={"image": "!!!"}, headers=token).status_code == 400
    r = client.post(_RC, json={"image": _b64(b"RIFFnotimage" * 8)}, headers=token)
    assert r.status_code == 400
    r = client.post(_RC, json={"image": _b64(_PNG + b"\x00" * 6_500_001)},
                    headers=token)
    assert r.status_code == 413


def test_receipt_roundtrip_persists_draft(usersdb, monkeypatch, tmp_path):
    """全链: 令牌 → 收图 (LLM 没猜中类别) → 待选回执 (候选大类) → 草稿行 →
    图文件在 → 列表 → 看图 → 收档后列表空。"""
    folder = _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt", lambda *a: _LLM_NOCAT)
    client, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(client)}
    r = client.post(_RC, json={"image": _b64(_PNG)}, headers=token)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] and not body["duplicate"] and not body["entered"]
    assert body["amount"] == 12.5
    assert body["merchant"] == "瑞幸咖啡(上梅林店)"
    assert body["categories"]                # 候选大类给了 (弹列表用)
    assert (folder / f"{body['receipt_id']}.png").exists() or \
        any(p.suffix == ".png" for p in folder.iterdir())    # 图真落盘
    rows = client.get(_LIST).json()
    assert len(rows) == 1 and rows[0]["amount"] == 12.5
    img = client.get(rows[0]["image_url"])
    assert img.status_code == 200 and img.content == _PNG
    assert client.post(f"{_LIST}/{rows[0]['id']}/done").status_code == 200
    assert client.get(_LIST).json() == []


def test_receipt_dedupes_same_image(usersdb, monkeypatch, tmp_path):
    """手抖双击两下: 同一张图只落一张草稿, 第二张回执带 duplicate。"""
    _setup(monkeypatch, tmp_path)
    client, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(client)}
    first = client.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    second = client.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    assert second["duplicate"] and second["receipt_id"] == first["receipt_id"]
    assert len(client.get(_LIST).json()) == 1


def test_receipt_reset_token_invalidates_old(usersdb, monkeypatch, tmp_path):
    """换新令牌: 旧的即废 (手机丢了/泄露时用)。

    旧令牌的死刑在无会话的裸 client 上验 —— 会话路 (页内导入) 不看令牌,
    带会话的 client 会把旧令牌救活 (那正是双路设计)。"""
    _setup(monkeypatch, tmp_path)
    jia, _ = _user(usersdb, "记账人甲")
    old = {"x-receipt-token": _token_of(jia)}
    assert jia.post(_RC, json={"image": _b64(_PNG)},
                    headers=old).status_code == 200
    new = jia.post(f"{_TOKEN}/reset").json()["token"]
    assert new and new != old["x-receipt-token"]
    bare = TestClient(m_app.app)
    assert bare.post(_RC, json={"image": _b64(_PNG)},
                     headers=old).status_code == 401
    assert bare.post(_RC, json={"image": _b64(_PNG)},
                     headers={"x-receipt-token": new}).status_code == 200



def test_receipts_are_per_user(usersdb, monkeypatch, tmp_path):
    """草稿按人隔离: 甲的草稿乙看不见 (列表只列自己的)。"""
    _setup(monkeypatch, tmp_path)
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    assert jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).status_code == 200
    yi, _ = _user(usersdb, "记账人乙")
    assert yi.get(_LIST).json() == []


def test_receipt_ocr_failure_still_lands(usersdb, monkeypatch, tmp_path):
    """识别失败不当失败: OCR 全空 → 金额 0/商户空, 草稿照落 (人工填)。"""
    _setup(monkeypatch, tmp_path, ocr_text="")
    client, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(client)}
    r = client.post(_RC, json={"image": _b64(_PNG)}, headers=token)
    body = r.json()
    assert r.status_code == 200 and body["amount"] == 0 and not body["merchant"]
    assert len(client.get(_LIST).json()) == 1


def test_receipt_done_and_image_are_owner_only(usersdb, monkeypatch, tmp_path):
    """归属校验 (截图 api 要能识别用户): 令牌认主收图, 页内收档/看图
    只能动自己的草稿 —— 别人的按 404 不漏「存在」。"""
    _setup(monkeypatch, tmp_path)
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    body = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    yi, _ = _user(usersdb, "记账人乙")
    rid = body["receipt_id"]
    assert yi.post(f"{_LIST}/{rid}/done").status_code == 404
    assert yi.get(f"{_LIST}/{rid}/image").status_code == 404
    assert jia.post(f"{_LIST}/{rid}/done").status_code == 200   # 主人照常


def test_receipt_llm_first_ocr_fallback(usersdb, monkeypatch, tmp_path):
    """识别两路: 视觉模型优先 (llm_parse_receipt 有结果就用它, OCR 不跑);
    LLM 空手 → 降级本地 OCR。"""
    _setup(monkeypatch, tmp_path)
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (25.0, "星巴克", "expense", ""))
    r = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token)
    assert r.json()["amount"] == 25.0 and r.json()["merchant"] == "星巴克"
    rows = jia.get(_LIST).json()
    assert rows[0]["amount"] == 25.0
    # LLM 不认 → OCR 桩接手 (金额走桩文本)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt", lambda *a: None)
    r2 = jia.post(_RC, json={"image": _b64(_JPG)}, headers=token)
    assert r2.json()["amount"] == 12.5
    assert r2.json()["merchant"] == "瑞幸咖啡(上梅林店)"
