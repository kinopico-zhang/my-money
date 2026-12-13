"""截图记账的 LLM 识别层测试 (1.17.0): 没配置 → None (降级正路);
网关答文抠 JSON 的宽容度; 网络失败不当收图失败。"""
import urllib.error
from pathlib import Path

from app.bookkeeping import receipt_llm
from app.bookkeeping.receipt_llm import _extract, llm_parse_receipt

_PNG = Path(__file__).parent.parent / "app" / "bookkeeping" / "receipt_llm.py"
_PATH = str(_PNG)   # 内容无所谓: HTTP 层全打桩


def test_llm_none_without_gateway_config():
    """没配网关 (测试环境天然没配): None —— 调用方走本地 OCR。"""
    assert llm_parse_receipt(_PATH) is None


def test_extract_takes_json_object():
    """干净 JSON / fenced 前后带杂字都认; 没对象/金额不像钱/商户空 → None。"""
    assert _extract('{"amount": 12.5, "merchant": "瑞幸咖啡"}') == (12.5, "瑞幸咖啡")
    assert _extract('好的!```json\n{"amount": 58, "merchant": "全家"}\n```以上') \
        == (58.0, "全家")
    assert _extract("我看不清这张图") is None
    assert _extract('{"amount": 0, "merchant": "x"}') is None      # 金额不像钱
    assert _extract('{"amount": 12.5, "merchant": ""}') is None    # 商户空


def test_llm_parses_gateway_answer(monkeypatch):
    """配了网关 + 回包带 thinking 块: 只取 text 块的 JSON (探针实测口径)。"""
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_URL", "https://gw.example/v1/messages")
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_TOKEN", "tok")

    def fake_post(url, token, payload):
        assert "deepseek" in str(payload["model"])
        return '思考中…\n{"amount": 12.50, "merchant": "瑞幸咖啡(上梅林店)"}'

    monkeypatch.setattr(receipt_llm, "_post_messages", fake_post)
    assert llm_parse_receipt(_PATH) == (12.5, "瑞幸咖啡(上梅林店)")


def test_llm_failure_degrades_to_none(monkeypatch):
    """网关炸了/超时: None (降级 OCR), 不把异常带出去。"""
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_URL", "https://gw.example/v1/messages")
    monkeypatch.setenv("MYMONEY_RECEIPT_LLM_TOKEN", "tok")

    def boom(url, token, payload):
        raise urllib.error.URLError("gateway down")

    monkeypatch.setattr(receipt_llm, "_post_messages", boom)
    assert llm_parse_receipt(_PATH) is None
