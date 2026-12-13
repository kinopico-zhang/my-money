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
from typing import NamedTuple

_TIMEOUT_S = 12
_DEFAULT_MODEL = "deepseek-v4.1-flash"
_PROMPT_HEAD = ("这是支付截图。只输出 JSON (不要多余文字): "
                '{"amount": 金额数字, "merchant": "店铺", "goods": "买的东西", '
                '"date": "YYYY-MM-DD或空", "time": "HH:MM或空", '
                '"kind": "expense或income", "category": "类别"}。'
                "merchant 只填收款的店铺/平台主体名 (如「拼多多」「瑞幸」), "
                "去掉「小程序」「App」「商户」后缀与乱码符号; goods 填买的"
                "商品或服务 (页面上的商品名/订单摘要, 如「拖把」「拿铁咖啡」), "
                "认不出填空串 —— 用户备注要的是买的东西, 不是店铺名"
                " (2026-12-13 用户点名)。"
                "date/time 是页面上的交易时刻, 优先付款/成交时间, 没有"
                "就报下单时间 (订单页常见): 页面写「今天」则 date 填空串"
                "(按收图日处理), 页面有明确日期 (含往日订单) 就填 "
                "YYYY-MM-DD; 钟点认不出 time 填空串。别把日期和钟点配错"
                " (2026-12-13 用户实报: 往日订单的钟点被拼到今天)。"
                "支付/消费页 kind=expense, 收款/转账到账页 kind=income; "
                "category 从下面两份列表里选全名, 都不贴切或看不出填空串。"
                "支出类别: ")

_JSON_OBJ_RE = re.compile(r"\{[^{}]*}")


class ReceiptVision(NamedTuple):
    """一次识别的全部结果 (NamedTuple: 按元组解包/比较的旧代码也成立)。"""
    amount: float
    merchant: str
    goods: str
    kind: str
    category: str
    clock: str      # 页面钟点 HH:MM (空 = 认不出, 回落当前)
    day: str        # 页面日期 YYYY-MM-DD (空 = 今天/认不出, 回落收图日)


def llm_parse_receipt(image_path: str,
                      categories: list[str],
                      income_categories: list[str],
                      hints: list[str] | None = None
                      ) -> ReceiptVision | None:
    """视觉模型读图 → (金额, 店铺, 买的东西, 方向, 类别, 钟点, 日期);
    不顺利 None。

    类别列表由调用方喂 (家里的真树): AI 只能从中选全名, 选不出给空串。
    goods 是用户点名的备注口径: 买的东西优先, 店铺只做兜底。
    hints 是学习注入 (1.18.4): 同商户的用户修正史 —— 「类别=X、备注=Y」,
    AI 照用户的记账习惯预填, 不重犯用户改过的错。"""
    url = _conf("MYMONEY_RECEIPT_LLM_URL")
    token = _conf("MYMONEY_RECEIPT_LLM_TOKEN")
    if not url or not token:
        return None                       # 没配网关: 本地 OCR 就是正路
    try:
        raw = Path(image_path).read_bytes()
        media = "image/jpeg" if raw.startswith(b"\xff\xd8") else "image/png"
        prompt = (_PROMPT_HEAD + "、".join(categories[:60])
                  + "。收入类别: " + "、".join(income_categories[:40])
                  + "。金额单位元。")
        if hints:
            prompt += ("用户对这类商户的记账习惯 (优先照此预填, 用户改过"
                       "的别再犯): " + "; ".join(hints[:3]) + "。")
        payload = {
            "model": _conf("MYMONEY_RECEIPT_LLM_MODEL") or _DEFAULT_MODEL,
            "max_tokens": 300,
            "thinking": {"type": "disabled"},   # 不关思考会吃光 max_tokens
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {
                    "type": "base64", "media_type": media,
                    "data": base64.b64encode(raw).decode()}},
                {"type": "text", "text": prompt}]}],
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


def _extract(answer: str) -> ReceiptVision | None:
    """从模型答文里抠六个字段; 不像话 None。date 合到时刻里返回吗 — 不,
    date 不走模型返 (页面「今天」占多数, 服务端按收图日兜更稳), 模型
    给的明确日期由调用方另行校验消费。这里只抠 time。"""
    match = _JSON_OBJ_RE.search(answer)
    if not match:
        return None
    try:
        obj = json.loads(match.group(0))
        amount = float(obj["amount"])
        merchant = str(obj.get("merchant", "")).strip()
        goods = str(obj.get("goods", "")).strip()
        kind = str(obj.get("kind", "expense")).strip()
        category = str(obj.get("category", "")).strip()
        clock = str(obj.get("time", "")).strip()
    except (KeyError, TypeError, ValueError):
        return None
    if not (0 < amount <= 1e9) or not merchant:
        return None                    # 金额不像钱/店铺空: 交给 OCR 再试
    if kind not in ("expense", "income"):
        kind = "expense"
    if not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", clock):
        clock = ""                     # 时刻不像钟点: 当没认出 (回落当前)
    day = str(obj.get("date", "")).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        day = ""                       # 日期不像日期: 当没认出 (回落收图日)
    return ReceiptVision(amount, merchant[:40], goods[:40], kind,
                         category[:24], clock, day)
