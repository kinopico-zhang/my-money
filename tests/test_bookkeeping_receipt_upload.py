"""截图记账的上传入参形态测试 (1.18.x): MIME 折行/data: 前缀宽容 /
会话路 / 重复图回执。拆自 receipt_api/booking (200 行帽分家)。"""
import base64

from app.bookkeeping import receipt_api, receipt_draft_api
from tests.bookkeeping_sync_helpers import _entry, _sync, _user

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
                        lambda *a: (3.3, "店", "", "expense", "", "", ""))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    r1 = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    r2 = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    assert r2["duplicate"] and r2["form_url"] and f"rc={r1['receipt_id']}" in r2["form_url"]
    r3 = jia.post(f"{_RC}?fmt=text", json={"image": _b64(_PNG)}, headers=token)
    assert r3.text.startswith("http://") and "rc=" in r3.text


def test_receipt_uses_page_clock_and_meal_detail(usersdb, monkeypatch, tmp_path):
    """时刻与餐饮细分 (1.18.4 用户点名): 页面钟点 14:23 进表单 (不是收图
    时刻); AI 只给「餐饮」大类时按钟点落子类 (14:23 → 午餐)。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a, **k: (6.0, "面馆", "牛肉面", "expense",
                                         "餐饮", "12:30", ""))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    r = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    assert r["category"] == "餐饮/午餐"          # 钟点 12:30 → 午餐
    assert "t=12%3A30" in r["form_url"]          # 表单时刻 = 页面钟点



def test_receipt_learning_loop(usersdb, monkeypatch, tmp_path):
    """学习闭环 (1.18.4 用户令「要有学习能力」): 用户把 AI 给的类别改掉
    提交 → 同商户再收图时, 修正史注入 AI 提示词 (hints 进参可验)。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(receipt_api, "llm_parse_receipt",
                        lambda *a, **k: (12.0, "面馆", "牛肉面", "expense",
                                         "餐饮", "12:00", ""))
    jia, _ = _user(usersdb, "记账人甲")
    token = {"x-receipt-token": _token_of(jia)}
    first = jia.post(_RC, json={"image": _b64(_PNG)}, headers=token).json()
    assert first["category"] == "餐饮/午餐"      # AI: 大类 + 钟点细分
    # 收档闸 (1.18.17): 账行先上服务器才准收档
    _sync(jia, [_entry(f"gate-row-{first['receipt_id']:06d}", "2026-12-13T04:00:00Z",
                       receipt_id=first["receipt_id"], amount=12.0)])
    # 用户把类别改成「餐饮/早餐」提交 (学习样本入库)
    jia.post(f"{_LIST}/{first['receipt_id']}/done", json={
        "amount": "12", "note": "红烧牛肉面", "category": "餐饮/早餐",
        "kind": "expense", "date": "2026-12-13", "time": "12:00"})
    # 同商户再收图: 类别直接用用户改过的 (不再让 AI/钟点重犯)
    second = jia.post(_RC, json={"image": _b64(_JPG)}, headers=token).json()
    assert second["category"] == "餐饮/早餐"     # 学习生效
