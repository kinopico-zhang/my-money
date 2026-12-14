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
    # 首页卡退役 (1.18.7 用户令「当时没记就忽略」): 不插卡不提醒
    assert "async function refreshReceipts()" in receipts
    assert "hm-stats" not in receipts and "rc-card" not in receipts
    # 装车序: receipts.js 在 entry-sheet 之前 (noteReceiptSaved 定义先于调用方)
    assert html.index("bookkeeping-receipts.js") < html.index("bookkeeping-entry-sheet.js")
    assert 'bookkeeping-receipts.js?v=17"' in html
    # 放大层版本戳从 ?v= 动态取 (不再手抄): v14 假戳曾让用户误判旧缓存
    assert "const RC_JS_VER" in receipts and "currentScript.src" in receipts
    assert 'v${RC_JS_VER}' in receipts and '">v1' not in receipts


def test_receipt_to_entry_prefill_and_done_hook():
    """草稿 → 记一笔: 预填走 openSheet (id null = 新账, 商户进备注, 日期
    时刻跟截图), 保存走正常建账路; amount-pad 的 saveEntry 落账后调
    noteReceiptSaved 收档 (草稿收了, 首页卡/列表刷新)。"""
    receipts = _js("bookkeeping-receipts.js")
    pad = _js("bookkeeping-amount-pad.js")
    assert "function openReceiptSheet(row)" in receipts
    assert 'note: row.goods || row.merchant || ""' in receipts
    assert "row.amount || \"\"" in receipts          # 0 (没认出) = 空着等手填
    assert "rcState.sheetReceiptId = row.id;" in receipts
    assert "function noteReceiptSaved(entry)" in receipts
    assert "amount: String(entry.amount)" in receipts      # 提交值带回
    assert "function importReceiptFile(file)" in receipts   # 相册导入兜底
    assert "/bookkeeping/api/receipts\" &&" not in pad     # 收档逻辑不进键盘模块
    assert "noteReceiptSaved(entry);" in pad       # 落账后带提交值收档 (学习闭环)
    # 令牌接口路径 + 令牌鉴权头
    assert '"/bookkeeping/api/receipt-token"' in receipts
    assert '"x-receipt-token"' not in receipts      # 页内导入走会话, 令牌只给快捷指令
    # 404 成因直显 (12-14 实锤: 会话登成 admin, 大导子的图 404 裂图无言):
    # 服务端 JSON detail 进 alt/打点, 裂图自带人话
    assert 'JSON.parse(err.body || "{}").detail' in receipts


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
    assert "parsed = llm_parse_receipt(path, store.category_names" in api
    assert api.index("llm_parse_receipt(path") < api.index("ocr_receipt(path)")
    assert "vision = _recognize(str(folder / fname), bk)" in api
    assert "MYMONEY_RECEIPT_LLM_URL" in llm
    assert "MYMONEY_RECEIPT_LLM_TOKEN" in llm
    assert "MYMONEY_RECEIPT_LLM_MODEL" in llm
    assert "deepseek-v4.1-flash" in llm          # 缺省模型 (每轮现读可换)


def test_receipt_shortcut_install_wiring():
    """一键安装 (1.18.0 追加): 下载钮挂端点 (谁下载烤谁的令牌), 说明
    带 iOS 信任确认; 模板与烤制钉在 test_bookkeeping_receipt_shortcut。"""
    receipts = _js("bookkeeping-receipts.js")
    sc = _js_path("../receipt_shortcut.py")
    api = _js_path("../receipt_api.py")
    css = (_STATIC / "css" / "bookkeeping-panes.css").read_text(encoding="utf-8")
    # 5 动作引导 (2026-12-13 修: 「自定义+文件字段」在 iOS 上不存在 —
    # 请求体只有 JSON/表单; JSON+Base64 是用户实证可行的形态) +
    # 带 token 的整条 URL (复制即用, 免请求头)
    assert "rc-steps" in receipts
    assert "Base64 编码" in receipts and "JSON" in receipts
    # 备注口径 (1.18.3 用户点名「备注是买的东西」): goods 优先店铺兜底
    assert "note: row.goods || row.merchant" in receipts
    assert "image" in receipts and "Web" in receipts
    assert "token=${body.token}&fmt=text" in receipts
    assert "download_receipt_shortcut" in sc        # 端点住 shortcut 模块
    assert "build_shortcut(token, receipt_url)" in sc
    assert "filename*=UTF-8" in sc                  # 中文文件名走 RFC 5987
    assert ".rc-steps {" in css
    # iOS 18.7 拒未签名文件后的主推路: 4 动作手工配置 + 带 token 的 URL
    assert "ReceiptVision" in api                     # 识别结果收拢 (1.18.4)
    assert 'request.query_params.get("token", "")' in api   # 令牌可进 URL


def test_receipts_styles_present():
    """样式: 首页卡在 page.css, 层内容 (令牌行/草稿行/放大层/提示条) 在
    panes.css —— 卡隐藏态有 [hidden] 收口。"""
    page_css = (_STATIC / "css" / "bookkeeping-page.css").read_text(encoding="utf-8")
    panes_css = (_STATIC / "css" / "bookkeeping-panes.css").read_text(encoding="utf-8")
    assert "#rc-card" not in page_css           # 首页卡样式随卡退役拆净
    for sel in (".rc-token-row {", ".rc-row {", ".rc-thumb {",
                "#rc-zoom {", "#rc-toast {"):
        assert sel in panes_css


def test_receipt_confirm_and_delete_wiring():
    """1.18.0 交互入账 + 删草稿 (用户令「通知可交互, 判不出类别让用户选」
    +「待记草稿支持删除」): 收图端点 AI 猜中树内类别直接落账 (entered/
    category 回执), 没猜中回候选大类 (categories); confirm 端点落账;
    delete 端点行+图一起走; 前端行上两击删除。"""
    api = _js_path("../receipt_api.py")
    draft = _js_path("../receipt_draft_api.py")
    receipts = _js("bookkeeping-receipts.js")
    css = (_STATIC / "css" / "bookkeeping-panes.css").read_text(encoding="utf-8")
    # AI 猜类别: 树喂进提示词, 幻觉树外名当没猜中
    assert '"category": "类别"' in api or 'category' in api
    assert "form_url" in api and "urlencode" in api
    assert '"填好之后再提交"' in api or "填好之后再提交" in api
    # 回执字段: form_url (快捷指令末步「打开 URL」弹预填表单)
    assert 'form_url: str = ""' in api
    # confirm / delete 路由 (draft 分家文件)
    assert '@router.post("/receipts/{receipt_id}/confirm"' in draft
    assert '@router.delete("/receipts/{receipt_id}")' in draft
    assert "store.delete_receipt" in draft
    assert "unlink(missing_ok=True)" in draft            # 图文件跟行一起走
    # 前端: 行删除钮两击确认 + 样式
    assert 'class="rc-bin"' in receipts
    assert "function bindRowDelete(btn, row)" in receipts
    assert "确认删" in receipts
    assert ".rc-bin {" in css and ".rc-bin.on {" in css
    assert ".rc-del" not in css   # 别撞退役字面量 .rc-d 的回魂钉


def test_receipt_time_meal_learning_wiring():
    """1.18.4 (用户三令): 页面钟点识别 (认不出回落当前) / 餐饮按钟点细分
    / 学习闭环 (提交值落 submitted, 同商户类别覆盖)。"""
    api = _js_path("../receipt_api.py")
    store_rs = _js_path("../store/receipts.py")
    assert "store.final_category(bk, user, vision.merchant" in api  # 类别三关在 store
    assert "row.ai_raw" in api and "json.loads(row.ai_raw)" in api  # 钟点优先
    assert "def meal_detail" in store_rs                 # 餐饮钟点细分
    assert "餐饮/夜宵" in store_rs
    assert "record_submission" in store_rs               # 提交值入库
    models = (Path(__file__).resolve().parent.parent
              / "app" / "bookkeeping" / "store" / "models.py").read_text(encoding="utf-8")
    assert "ai_raw: Mapped[str]" in models and "submitted: Mapped[str]" in models


def test_receipt_receipt_image_in_bill_wiring():
    """账单里能看截图 (1.18.7 用户令): entry 带 receipt_id (上行下行全链),
    编辑层亮缩略图 (点击放大) —— 手记的行不受影响。"""
    pad = _js("bookkeeping-amount-pad.js")
    sheet = _js("bookkeeping-entry-sheet.js")
    merge = _js("bookkeeping-merge.js")
    sync = _js("bookkeeping-sync.js")
    models = (Path(__file__).resolve().parent.parent / "app" / "bookkeeping"
              / "store" / "models.py").read_text(encoding="utf-8")
    sync_py = (Path(__file__).resolve().parent.parent / "app" / "bookkeeping"
               / "store" / "sync.py").read_text(encoding="utf-8")
    schemas = (Path(__file__).resolve().parent.parent / "app" / "bookkeeping"
               / "schemas.py").read_text(encoding="utf-8")
    css = (_STATIC / "css" / "bookkeeping-entry-sheet.css").read_text(encoding="utf-8")
    assert "receiptId: rcState.sheetReceiptId || 0" in pad    # saveEntry 带关联
    assert "receipt_id: receiptId || 0" in merge              # 上行
    assert "receiptId: e.receipt_id || 0" in sync             # 下行
    assert "renderReceiptThumb(entry);" in sheet              # 编辑层看图钮
    assert '$("#note-btn").after(shot);' in sheet               # 备注行最右 (1.18.8)
    assert "function openReceiptZoom" in _js("bookkeeping-receipts.js")
    assert "receipt_id: Mapped[int]" in models                # 落库
    assert "receipt_id=entry.receipt_id" in sync_py           # 新行
    assert "stored.receipt_id = entry.receipt_id" in sync_py  # LWW 覆盖
    assert "receipt_id: int = Field(default=0" in schemas     # EntryIn
    assert "receipt_id: int = 0" in schemas                   # EntryOut
    assert "#note-shot-btn {" in css and ".row-shot {" in css


def test_receipt_row_shot_mark_wiring():
    """流水行标记 (1.18.8 用户令「列表里能看出自动记还是手动记」):
    flatRowHtml 尾行带相机标 (仅 receiptId), 手记行无。"""
    stats = (_STATIC / "bookkeeping-stats.js").read_text(encoding="utf-8")
    assert 'e.receiptId ? \' <i class="row-shot"' in stats
