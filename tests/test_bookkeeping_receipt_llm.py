"""截图记账的 LLM 识别层测试 (1.17.0 起, 1.18.0 加类别猜测): 没配置 →
None (降级正路); 网关答文抠 JSON 的宽容度; 类别/方向的归一。"""
import urllib.error
from pathlib import Path

from app.bookkeeping import receipt_llm
from app.bookkeeping.receipt_llm import _extract, llm_parse_receipt

_PATH = str(Path(__file__).parent.parent / "app" / "bookkeeping" / "receipt_llm.py")
_CATS = ["餐饮", "餐饮/饮品", "购物", "交通"]
_IN_CATS = ["工资", "红包"]


def _call():
    """带家里真树形状的调用封装 (签名演进测试少改)。"""
    return llm_parse_receipt(_PATH, _CATS, _IN_CATS)


def test_llm_none_without_gateway_config():
    """没配网关 (测试环境天然没配): None —— 调用方走本地 OCR。"""
    assert _call() is None


def test_extract_takes_json_object():
    """干净 JSON / fenced 前后带杂字都认; 没对象/金额不像钱/商户空 → None。"""
    assert _extract('{"amount": 12.5, "merchant": "瑞幸", "goods": "拿铁", '
                    '"time": "14:23", "kind": "expense", "category": "餐饮/饮品"}') \
        == (12.5, "瑞幸", "拿铁", "expense", "餐饮/饮品", "14:23", "")
    assert _extract('好的!```json\n{"amount": 58, "merchant": "全家",'
                    ' "goods": "便当", "kind": "income", "category": "工资"}\n```以上') \
        == (58.0, "全家", "便当", "income", "工资", "", "")  # 没钟点 = 空
    assert _extract("我看不清这张图") is None
    assert _extract('{"amount": 0, "merchant": "x"}') is None      # 金额不像钱
    assert _extract('{"amount": 12.5, "merchant": ""}') is None    # 商户空


def test_extract_normalizes_kind_and_caps():
    """方向认不出的归支出; 类别/商户超长截断 (不入库的脏值不外带)。"""
    got = _extract('{"amount": 9.9, "merchant": "店", "kind": "花销"}')
    assert got is not None and got[3] == "expense"
    long_cat = _extract('{"amount": 9.9, "merchant": "店", "kind": "income",'
                        ' "category": "' + "长" * 40 + '"}')
    assert long_cat is not None and long_cat[4] == "长" * 24
    bad_clock = _extract('{"amount": 9.9, "merchant": "店", "time": "25:00",'
                         ' "kind": "expense", "category": ""}')
    assert bad_clock is not None and bad_clock[5] == ""  # 假钟点当没认出


def test_llm_parses_gateway_answer(monkeypatch):
    """配了网关 + 回包带 thinking 块: 只取 text 块的 JSON (探针实测口径)。"""
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_URL", "https://gw.example/v1/messages")
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_TOKEN", "tok")

    def fake_post(url, token, payload):
        text = str(payload["messages"][0]["content"][-1]["text"])
        assert "餐饮/饮品" in text and "工资" in text   # 树真喂进了提示词
        return '思考中…\n{"amount": 12.50, "merchant": "瑞幸(上梅林店)", '\
               '"goods": "生椰拿铁", "time": "14:23", "kind": "expense", '\
               '"category": "餐饮/饮品"}'

    monkeypatch.setattr(receipt_llm, "_post_messages", fake_post)
    assert _call() == (12.5, "瑞幸(上梅林店)", "生椰拿铁", "expense",
                       "餐饮/饮品", "14:23", "")


def test_llm_failure_degrades_to_none(monkeypatch):
    """网关炸了/超时: None (降级 OCR), 不把异常带出去。"""
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_URL", "https://gw.example/v1/messages")
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_TOKEN", "tok")

    def boom(url, token, payload):
        raise urllib.error.URLError("gateway down")

    monkeypatch.setattr(receipt_llm, "_post_messages", boom)
    assert _call() is None
