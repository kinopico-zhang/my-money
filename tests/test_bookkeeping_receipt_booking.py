"""截图记账的入账与删除测试 (1.18.0): AI 猜中类别直接落账 / confirm
确认入账 / 删草稿 (行+图)。拆自 test_bookkeeping_receipt_api.py
(超 200 行帽按域分家)。"""
import base64

from fastapi.testclient import TestClient

import app.main as m_app
from app.bookkeeping import receipt_api, receipt_draft_api
from tests.bookkeeping_sync_helpers import _sync, _user

_RC = "/bookkeeping/api/receipt"
_LIST = "/bookkeeping/api/receipts"
_TOKEN = "/bookkeeping/api/receipt-token"

_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64          # 1x1 占位 (OCR 桩不看内容)
_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64         # 第二张 (去重口径分开)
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


def test_receipt_form_flow_when_category_guessed(usersdb, monkeypatch, tmp_path):
    """1.18.3 表单流 (用户定稿「弹出表单, 填好之后再提交」): 收图不自动
    入账 —— 回执带 form_url (打开即预填的记一笔表单), 草稿留待记; 幻觉
    树外类别当没认出 (cat 空)。账行只在用户保存后才出现。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (15.99, "拼多多", "拖把", "expense", "购物"))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    r = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token)
    body = r.json()
    assert body["category"] == "购物"
    form = body["form_url"]
    assert form.startswith("http://") and "/bookkeeping/?" in form
    for frag in ("rc=", "amt=15.99", "note=%E6%8B%96%E6%8A%8A", "cat="):
        assert frag in form, frag              # 金额/买的东西/类别全带
    assert _sync(jia)["entries"] == []         # 没自动入账 (等表单保存)
    rows = jia.get(_LIST).json()
    assert len(rows) == 1 and rows[0]["amount"] == 15.99
    # 幻觉类别 (树外): cat 空, 表单照弹
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (9.9, "某店", "", "expense", "不存在的类"))
    r2 = jia.post(_RC, json={"image": _b64(_JPG)}, headers=token)
    assert "cat=&" in r2.json()["form_url"]



def test_receipt_confirm_books_entry(usersdb, monkeypatch, tmp_path):
    """确认入账 (API 路; 快捷指令主路已改表单流): 用户点了类别 → 服务端
    落账 + 草稿收档; 金额没认出的草稿不许 confirm (进表单补); 别人的
    草稿 404; 重复 confirm 400。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (98.0, "全家便利店", "便当", "expense", ""))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    body = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    rid = body["receipt_id"]
    r = jia.post(f"{_LIST}/{rid}/confirm", json={"category": "餐饮"})
    assert r.status_code == 200 and r.json()["category"] == "餐饮"
    assert jia.get(_LIST).json() == []
    rows = _sync(jia)
    assert any(e["amount"] == 98.0 and e["category"] == "餐饮"
               and e["note"] == "便当" for e in rows["entries"])
    # 重复 confirm: 400 (已经记过)
    assert jia.post(f"{_LIST}/{rid}/confirm",
                    json={"category": "餐饮"}).status_code == 400
    # 金额没认出: 400 (进表单补)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt", lambda *a: (0, "", "", "expense", ""))
    b2 = jia.post(_RC, json={"image": _b64(_JPG)}, headers=token).json()
    assert jia.post(f"{_LIST}/{b2['receipt_id']}/confirm",
                    json={"category": "餐饮"}).status_code == 400
    # 别人的草稿: 404
    yi, _ = _user(usersdb, "记账人乙")
    assert yi.post(f"{_LIST}/{b2['receipt_id']}/confirm",
                   json={"category": "餐饮"}).status_code == 404



def test_receipt_delete_removes_row_and_image(usersdb, monkeypatch, tmp_path):
    """删草稿 (用户令「待记草稿支持删除」): 行 + 图文件一起走; 别人的 404;
    收档的也能删 (图不留)。"""
    folder = _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (5.0, "店", "", "expense", ""))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    body = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    rid = body["receipt_id"]
    files = list(folder.iterdir())
    assert files
    yi, _ = _user(usersdb, "记账人乙")
    assert yi.delete(f"{_LIST}/{rid}").status_code == 404
    assert jia.delete(f"{_LIST}/{rid}").status_code == 200
    assert jia.get(_LIST).json() == []
    assert not list(folder.iterdir())            # 图文件也删了
    assert jia.delete(f"{_LIST}/{rid}").status_code == 404


def test_receipt_accepts_multipart_and_token_query(usersdb, monkeypatch, tmp_path):
    """快捷指令 4 动作版入参 (2026-12-13 iOS 拒未签名文件后定型): multipart
    文件字段直传 + 令牌进 URL 查询参数 —— 免请求头免变量插值。回执带
    notify 通知文案 (快捷指令「显示通知」直出)。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (15.99, "拼多多", "拖把", "expense", "购物"))
    client, _ = _user(usersdb, "记账人甲")
    token = _token_of(client)
    r = client.post(f"{_RC}?token={token}",
                    files={"image": ("pay.png", _PNG, "image/png")})
    body = r.json()
    assert r.status_code == 200, r.text
    assert body["category"] == "购物" and "form_url" in body
    assert "note=%E6%8B%96%E6%8A%8A" in body["form_url"]   # 备注口径: 商品
    # 令牌错在 URL 里: 401 (会话兜底没带)
    bare = TestClient(m_app.app)
    bad = bare.post(f"{_RC}?token=wrong", files={"image": ("p.png", _PNG, "image/png")})
    assert bad.status_code == 401
    # 类别没猜中: notify 引导进 app
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (9.9, "店", "", "expense", ""))
    r2 = client.post(f"{_RC}?token={token}",
                     files={"image": ("p2.jpg", _JPG, "image/jpeg")})
    assert "form_url" in r2.json()


def test_receipt_form_url_for_zero_amount(usersdb, monkeypatch, tmp_path):
    """金额没认出: form_url 照带 (amt 空), 表单弹开等手填。"""
    _setup(monkeypatch, tmp_path, ocr_text="")
    client, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(client)}
    r = client.post(_RC, json={"image": _b64(_PNG)}, headers=token)
    assert r.json()["amount"] == 0 and "amt=&" in r.json()["form_url"]


def test_receipt_body_diagnoses_wrong_shapes(usersdb, monkeypatch, tmp_path):
    """错形态自述 (2026-12-13 用户双击 400 排障): 表单全文本字段 → 第一个
    值当 base64 兜底认; 真 JSON 缺 image 字段 → 400 带收到的字段名;
    乱 JSON → 400 自述该配什么。通知里直接可读, 不再靠猜。"""
    _setup(monkeypatch, tmp_path)
    client, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(client)}
    # 表单文本字段装 base64 (快捷指令表单体误配的形态): 也认
    r = client.post(_RC, data={"image": _b64(_PNG)}, headers=token)
    assert r.status_code == 200, r.text
    assert r.json()["amount"] == 12.5
    # JSON 缺 image 字段: 400 带字段名诊断
    r2 = client.post(_RC, json={"img": "x"}, headers=token)
    assert r2.status_code == 400 and "img" in r2.text
    # 非对象 JSON: 400 自述配置
    r3 = client.post(_RC, json=["x"], headers=token)
    assert r3.status_code == 400 and "JSON" in r3.text


def test_receipt_text_format_returns_plain_url(usersdb, monkeypatch, tmp_path):
    """fmt=text (快捷指令 4 动作版): 回纯文本整条表单网址 —— JSON 字符串
    被 iOS 当多信息文本, 「打开 URL」拒转 (2026-12-13 用户实报); 纯文本
    上游输出直接给「打开 URL」吃。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (6.6, "便利店", "咖啡", "expense", "餐饮"))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    r = jia.post(f"{_RC}?fmt=text", json={"image": _b64(_PNG)}, headers=token)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    assert r.text.startswith("http://") and "rc=" in r.text and "note=" in r.text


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
