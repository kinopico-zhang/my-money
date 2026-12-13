"""截图记账的识别 (1.17.0): RapidOCR 跑中文支付截图 + 从文本抽金额/商户。

OCR 引擎懒加载 (onnx 首次加载 1~2 秒, 之后常驻; 引擎缺席/跑不动的环境
里返回空文本 —— 草稿照落, 金额待人工填, 不挡收图)。

parse_payment 是纯函数 (pytest 直测): 微信/支付宝支付成功页的版式是
固定几套 —— 金额行找 ¥/￥ 后面的数 (「支付/实付/合计」语境行优先,
否则取最大值: 支付总额 ≥ 页面里任何明细); 商户行认「给·/付款给/
收款方/商户/来自」这几个记号。识别是启发式的, 错了在确认页一眼能改
(草稿的意义): 准确率优先覆盖微信/支付宝标准支付页。
"""
import functools
import re
from typing import Any

_AMOUNT_RE = re.compile(r"[￥¥]\s*(\d+(?:\.\d{1,2})?)")
_AMOUNT_HINTS = ("支付", "实付", "合计", "总计", "付款", "收款")
_MERCHANT_MARKERS = ("给·", "给 ", "付款给", "收款方", "商户", "来自")
_NOISE_LINE = ("微信", "支付宝", "支付成功", "付款成功", "收款成功", "今天", "星期")


def ocr_receipt(path: str) -> str:
    """跑一遍 OCR, 返回整页文本 (一行一条, 换行连接)。

    引擎缺席 (未装 rapidocr) / 单张跑挂了都返回空串: 草稿照落 (amount 0),
    收图接口不为识别失败退货 —— 图已在, 人工看得见。"""
    try:
        result, _ = _engine()(path)
    except Exception:                    # pylint: disable=broad-except
        return ""                        # 识别挂了不当失败: 图照收
    if not result:
        return ""
    return "\n".join(str(item[1]) for item in result)


@functools.cache
def _engine() -> Any:
    """OCR 引擎单例 (懒加载: 首次调用才 import + 装模型)。

    引擎封装层没有类型桩 (mypy 按忽略处理), Any 只在本模块内部流转,
    ocr_receipt 边界上收窄成 str —— 类型债不出门。"""
    from rapidocr_onnxruntime import RapidOCR   # pylint: disable=import-outside-toplevel
    return RapidOCR()


def parse_payment(text: str) -> tuple[float, str]:
    """从 OCR 文本抽 (金额, 商户)。金额没认出 = 0.0, 商户没认出 = 空串。"""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    amount = _pick_amount(lines)
    merchant = _pick_merchant(lines)
    return amount, merchant


def _pick_amount(lines: list[str]) -> float:
    """金额: 语境行 (支付/实付/合计…) 里的 ¥ 数优先, 否则全页最大 (总额≥明细)。"""
    contextual: list[float] = []
    plain: list[float] = []
    for line in lines:
        for match in _AMOUNT_RE.finditer(line):
            value = float(match.group(1))
            (contextual if any(h in line for h in _AMOUNT_HINTS) else plain
             ).append(value)
    pool = contextual or plain
    return max(pool) if pool else 0.0


def _pick_merchant(lines: list[str]) -> str:
    """商户: 记号行 (给·/收款方/…) 取记号后的余文; 兜底 = 金额行下面第一条
    非噪声行 (支付宝版式: 金额下头一行就是店名)。"""
    for line in lines:
        for marker in _MERCHANT_MARKERS:
            if marker in line:
                rest = line.split(marker, 1)[1].strip(" ·:：|")
                if rest:
                    return rest[:40]
    try:
        idx = next(i for i, ln in enumerate(lines) if _AMOUNT_RE.search(ln))
    except StopIteration:
        return ""
    for line in lines[idx + 1:idx + 4]:
        if (_AMOUNT_RE.search(line) or any(n in line for n in _NOISE_LINE)
                or len(line) > 30):
            continue
        return line.strip(" ·:：|")[:40]
    return ""
