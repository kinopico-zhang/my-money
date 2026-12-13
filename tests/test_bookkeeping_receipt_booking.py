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


def test_receipt_auto_enters_when_category_guessed(usersdb, monkeypatch, tmp_path):
    """1.18.0 交互入账 (用户令「判断不出来类别才让用户选」): AI 猜中树内
    类别 → 收图当场直接落账 (草稿即收档, 通知一句完事); AI 幻觉的树外
    类别当没猜中 → 待选路。服务端行 = recurring.materialize 同款,
    同步协议本来就认 —— 下次 sync 下行带这笔。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (15.99, "拼多多", "expense", "购物"))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    r = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token)
    body = r.json()
    assert body["entered"] and body["category"] == "购物" and not body["categories"]
    assert jia.get(_LIST).json() == []              # 草稿已收档
    rows = _sync(jia)                                # 下行: 服务端行的正常路
    made = [e for e in rows["entries"]
            if e["amount"] == 15.99 and e["note"] == "拼多多"]
    assert made and made[0]["created_by_name"] == "记账人甲"
    # 幻觉类别 (树外): 当没猜中 → 待选回执带候选
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (9.9, "某店", "expense", "不存在的类"))
    r2 = jia.post(_RC, json={"image": _b64(_JPG)}, headers=token)
    assert not r2.json()["entered"] and r2.json()["categories"]


def test_receipt_confirm_books_entry(usersdb, monkeypatch, tmp_path):
    """确认入账: 快捷指令「从列表中选取」点完类别 POST confirm → 服务端
    落账 + 草稿收档; 金额没认出的草稿不许 confirm (进 app 补); 别人的
    草稿 404; 重复 confirm 400。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (98.0, "全家便利店", "expense", ""))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    body = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    rid = body["receipt_id"]
    cats = body["categories"]
    assert cats                          # 候选大类在场 (弹列表用)
    pick = cats[0]
    r = jia.post(f"{_LIST}/{rid}/confirm", json={"category": pick})
    assert r.status_code == 200 and r.json()["entered"] and r.json()["category"] == pick
    assert jia.get(_LIST).json() == []
    rows = _sync(jia)
    assert any(e["amount"] == 98.0 and e["category"] == pick
               for e in rows["entries"])
    # 重复 confirm: 400 (已经记过)
    assert jia.post(f"{_LIST}/{rid}/confirm",
                    json={"category": pick}).status_code == 400
    # 金额没认出: 400 (进 app 补)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt", lambda *a: (0, "", "expense", ""))
    b2 = jia.post(_RC, json={"image": _b64(_JPG)}, headers=token).json()
    assert jia.post(f"{_LIST}/{b2['receipt_id']}/confirm",
                    json={"category": pick}).status_code == 400
    # 别人的草稿: 404
    yi, _ = _user(usersdb, "记账人乙")
    assert yi.post(f"{_LIST}/{b2['receipt_id']}/confirm",
                   json={"category": pick}).status_code == 404


def test_receipt_delete_removes_row_and_image(usersdb, monkeypatch, tmp_path):
    """删草稿 (用户令「待记草稿支持删除」): 行 + 图文件一起走; 别人的 404;
    收档的也能删 (图不留)。"""
    folder = _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (5.0, "店", "expense", ""))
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
                        lambda *a: (15.99, "拼多多", "expense", "购物"))
    client, _ = _user(usersdb, "记账人甲")
    token = _token_of(client)
    r = client.post(f"{_RC}?token={token}",
                    files={"image": ("pay.png", _PNG, "image/png")})
    body = r.json()
    assert r.status_code == 200, r.text
    assert body["entered"] and body["category"] == "购物"
    assert body["notify"] == "已记 拼多多 ¥15.99 → 购物"
    # 令牌错在 URL 里: 401 (会话兜底没带)
    bare = TestClient(m_app.app)
    bad = bare.post(f"{_RC}?token=wrong", files={"image": ("p.png", _PNG, "image/png")})
    assert bad.status_code == 401
    # 类别没猜中: notify 引导进 app
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a: (9.9, "店", "expense", ""))
    r2 = client.post(f"{_RC}?token={token}",
                     files={"image": ("p2.jpg", _JPG, "image/jpeg")})
    assert "打开账本" in r2.json()["notify"]


def test_receipt_notify_for_zero_amount(usersdb, monkeypatch, tmp_path):
    """金额没认出: notify 如实说「打开账本补一下」, 草稿照落。"""
    _setup(monkeypatch, tmp_path, ocr_text="")
    client, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(client)}
    r = client.post(_RC, json={"image": _b64(_PNG)}, headers=token)
    assert "打开账本" in r.json()["notify"]
    assert r.json()["amount"] == 0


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
