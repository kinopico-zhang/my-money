"""截图记账的解析测试 (1.17.0): parse_payment 纯函数 —— 微信/支付宝
标准支付页版式的金额/商户启发式。"""
from app.bookkeeping.receipt_ocr import parse_payment


def test_parse_wechat_payment_page():
    """微信支付成功页 (合成截图 OCR 实测口径): 金额行 + 给·商户行。"""
    text = "微信支付\n支付成功\n￥12.50\n给·瑞幸咖啡(上梅林店)\n今天 14:23"
    assert parse_payment(text) == (12.5, "瑞幸咖啡(上梅林店)")


def test_parse_alipay_merchant_below_amount():
    """支付宝版式: 金额带负号, 店名在金额下一行 (无记号 → 兜底取下一行)。"""
    text = "支付宝\n支付成功\n-￥58.00\n全家便利店\n今天 09:12"
    assert parse_payment(text) == (58.0, "全家便利店")


def test_parse_prefers_contextual_amount():
    """页面里有明细金额时, 「合计/支付」语境行的总额优先 (总额 ≥ 明细)。"""
    text = "￥3.50\n￥12.50\n合计支付 ￥12.50\n给·便利店"
    assert parse_payment(text)[0] == 12.5


def test_parse_marker_variants():
    """商户记号家族: 收款方/付款给/来自 (收款码/转账场景)。"""
    assert parse_payment("￥200.00\n收款方: 老王")[1] == "老王"
    assert parse_payment("付款成功\n￥9.90\n付款给美团")[1] == "美团"
    assert parse_payment("收款成功\n￥500.00\n来自 张三")[1] == "张三"


def test_parse_no_amount_still_merchant():
    """没认出金额 (0 = 待人工): 商户照样抽, 草稿照落。"""
    assert parse_payment("转账成功\n给·张三") == (0.0, "张三")


def test_parse_empty_text():
    """OCR 全空 (引擎缺席/跑挂): 两头都空, 草稿照落待人工。"""
    assert parse_payment("") == (0.0, "")


def test_parse_noise_below_amount_not_merchant():
    """金额下面的噪声行 (时间/平台名) 不当商户。"""
    text = "支付成功\n￥12.50\n今天 14:23"
    assert parse_payment(text) == (12.5, "")
