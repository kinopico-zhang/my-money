"""截图记账的 LLM 识别 (1.17.0): 视觉模型优先, 失败降级 OCR。

网关与模型由环境变量配置 (NAS 的 .env 自留地):
    MYMONEY_RECEIPT_LLM_URL    兼容口完整地址 (…/v1/messages)
    MYMONEY_RECEIPT_LLM_TOKEN   网关令牌 (Authorization: Bearer)
    MYMONEY_RECEIPT_LLM_MODEL   模型名 (缺省 deepseek-v4.1-flash, 多模态)
没配/网关超时/回包不对 → 返回 None, 调用方降级走本地 OCR (receipt_ocr)。
超时 12 秒: 快捷指令那头等得起, 不拖成收图失败。

请求走 stdlib urllib (不引新依赖); 出参只认一个 JSON 对象
{amount: 正数, merchant: 字符串} —— 宽容 fenced/前后杂字, 认不出就 None。
"""
import base64
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

_TIMEOUT_S = 12
_DEFAULT_MODEL = "deepseek-v4.1-flash"
_PROMPT = ("这是支付截图。只输出 JSON (不要多余文字): "
           '{"amount": 金额数字, "merchant": "商户名"}。'
           "商户名只取店铺主体名 (如「拼多多」「瑞幸咖啡」), "
           "去掉「小程序」「App」「商户」这类后缀、乱码符号与页面边角字"
           " (2026-12-13 实报: 拼多多支付页抠出「拼多多川｝J 小程序 拼」)")

_JSON_OBJ_RE = re.compile(r"\{[^{}]*}")


def llm_parse_receipt(image_path: str) -> tuple[float, str] | None:
    """视觉模型读图 → (金额, 商户); 任何一步不顺利返回 None (降级 OCR)。"""
    url = _conf("MYMONEY_RECEIPT_LLM_URL")
    token = _conf("MYMONEY_RECEIPT_LLM_TOKEN")
    if not url or not token:
        return None                       # 没配网关: 本地 OCR 就是正路
    try:
        raw = Path(image_path).read_bytes()
        if raw.startswith(b"\xff\xd8"):
            media = "image/jpeg"
        else:
            media = "image/png"
        payload = {
            "model": _conf("MYMONEY_RECEIPT_LLM_MODEL") or _DEFAULT_MODEL,
            "max_tokens": 300,
            "thinking": {"type": "disabled"},   # 不关思考会吃光 max_tokens
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {
                    "type": "base64", "media_type": media,
                    "data": base64.b64encode(raw).decode()}},
                {"type": "text", "text": _PROMPT}]}],
        }
        answer = _post_messages(url, token, payload)
    except (OSError, ValueError, urllib.error.URLError):
        return None
    return _extract(answer)


def _conf(name: str) -> str:
    """环境配置 (每轮现读: 测试 monkeypatchenv 不用重启)。"""
    return os.environ.get(name, "").strip()


def _post_messages(url: str, token: str, payload: dict[str, object]) -> str:
    """打一发 Messages 兼容口, 返回拼好的正文文本 (异常上抛给调用方兜)。"""
    req = urllib.request.Request(       # noqa: S310 (https 地址来自自家 .env)
        url, data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {token}",
                 "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=_TIMEOUT_S) as resp:   # noqa: S310
        body = json.loads(resp.read().decode())
    blocks = body.get("content") or []
    if not isinstance(blocks, list):
        raise ValueError("回包 content 不认识")
    texts = [str(b.get("text", "")) for b in blocks
             if isinstance(b, dict) and b.get("type") == "text"]
    if not texts:
        raise ValueError("回包里没有 text 块")
    return "\n".join(texts)


def _extract(answer: str) -> tuple[float, str] | None:
    """从模型答文里抠 {amount, merchant}; 不像话就 None。"""
    match = _JSON_OBJ_RE.search(answer)
    if not match:
        return None
    try:
        obj = json.loads(match.group(0))
        amount = float(obj["amount"])
        merchant = str(obj.get("merchant", "")).strip()
    except (KeyError, TypeError, ValueError):
        return None
    if not (0 < amount <= 1e9) or not merchant:
        return None                    # 金额不像钱/商户空: 交给 OCR 再试
    return amount, merchant[:40]
