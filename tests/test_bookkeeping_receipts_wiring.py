"""截图记货行测试 (1.17.0): 前端三件 (首页卡/推入层/记一笔预填) + 收档钩
+ 令牌接口路径 + 中间件白名单 (快捷指令无会话 cookie 的那条路)。"""
from pathlib import Path

_STATIC = Path(__file__).resolve().parent.parent / "app" / "bookkeeping" / "static"


def _js(name: str) -> str:
    return (_STATIC / name).read_text(encoding="utf-8")


def _js_path(rel: str) -> str:
    return (_STATIC / rel).resolve().read_text(encoding="utf-8")


def test_receipts_view_and_home_card_wiring():
    """推入层注册 (TAB_OF 归首页 tab) + 首页卡挂点 (hm-stats 之后插入) +
    我的页行入口 (data-push)。"""
    push = _js("bookkeeping-push.js")
    settings = _js("bookkeeping-settings.js")
    receipts = _js("bookkeeping-receipts.js")
    html = (_STATIC / "bookkeeping.html").read_text(encoding="utf-8")
    assert 'receipts: "home"' in push
    assert 'renderReceiptsView(target);' in push
    assert 'data-push="receipts"' in settings
    assert "截图记账" in settings
    # 首页卡: 刷新拉列表, 有草稿才亮, 挂在统计卡后面
    assert "async function refreshReceipts()" in receipts
    assert '$("#hm-stats").after(card);' in receipts
    assert 'pushView("receipts")' in receipts
    # 装车序: receipts.js 在 entry-sheet 之前 (noteReceiptSaved 定义先于调用方)
    assert html.index("bookkeeping-receipts.js") < html.index("bookkeeping-entry-sheet.js")
    assert 'bookkeeping-receipts.js?v=1"' in html


def test_receipt_to_entry_prefill_and_done_hook():
    """草稿 → 记一笔: 预填走 openSheet (id null = 新账, 商户进备注, 日期
    时刻跟截图), 保存走正常建账路; amount-pad 的 saveEntry 落账后调
    noteReceiptSaved 收档 (草稿收了, 首页卡/列表刷新)。"""
    receipts = _js("bookkeeping-receipts.js")
    pad = _js("bookkeeping-amount-pad.js")
    assert "function openReceiptSheet(row)" in receipts
    assert 'note: row.merchant,' in receipts
    assert "row.amount || \"\"" in receipts          # 0 (没认出) = 空着等手填
    assert "rcState.sheetReceiptId = row.id;" in receipts
    assert "function noteReceiptSaved()" in receipts
    assert "function importReceiptFile(file)" in receipts   # 相册导入兜底
    assert "/bookkeeping/api/receipts\" &&" not in pad     # 收档逻辑不进键盘模块
    assert "noteReceiptSaved();" in pad             # 落账后的收档钩在 saveEntry 尾
    # 令牌接口路径 + 令牌鉴权头
    assert '"/bookkeeping/api/receipt-token"' in receipts
    assert '"x-receipt-token"' not in receipts      # 页内导入走会话, 令牌只给快捷指令


def test_receipt_middleware_allows_token_path():
    """中间件白名单: /bookkeeping/api/receipt 免会话 (快捷指令没 cookie) —
    令牌鉴权在端点本体; 其余截图接口 (列表/看图/收档/令牌管理) 照旧要会话。"""
    middleware = (Path(__file__).resolve().parent.parent / "app" / "home"
                  / "middleware.py").read_text(encoding="utf-8")
    assert '"/bookkeeping/api/receipt"' in middleware
    assert '"/bookkeeping/api/receipts"' not in middleware
    assert '"/bookkeeping/api/receipt-token"' not in middleware


def test_receipt_llm_first_ocr_fallback_wiring():
    """识别两路 (用户点名「截图优先让 AI 处理, 处理不了降级 OCR」):
    receipt_api 的 _recognize 先问 llm_parse_receipt (网关配置在 .env,
    receipt_llm 模块), None 才走本地 OCR; 两头空草稿照落。"""
    api = _js_path("../receipt_api.py")
    llm = _js_path("../receipt_llm.py")
    assert "parsed = llm_parse_receipt(path)" in api
    assert api.index("llm_parse_receipt(path)") < api.index("ocr_receipt(path)")
    assert 'llm: ' in api                        # 留档文本带来源前缀
    assert "MYMONEY_RECEIPT_LLM_URL" in llm
    assert "MYMONEY_RECEIPT_LLM_TOKEN" in llm
    assert "MYMONEY_RECEIPT_LLM_MODEL" in llm
    assert "deepseek-v4.1-flash" in llm          # 缺省模型 (每轮现读可换)


def test_receipts_styles_present():
    """样式: 首页卡在 page.css, 层内容 (令牌行/草稿行/放大层/提示条) 在
    panes.css —— 卡隐藏态有 [hidden] 收口。"""
    page_css = (_STATIC / "css" / "bookkeeping-page.css").read_text(encoding="utf-8")
    panes_css = (_STATIC / "css" / "bookkeeping-panes.css").read_text(encoding="utf-8")
    assert "#rc-card {" in page_css and "#rc-card[hidden] { display: none; }" in page_css
    for sel in (".rc-token-row {", ".rc-row {", ".rc-thumb {",
                "#rc-zoom {", "#rc-toast {"):
        assert sel in panes_css
