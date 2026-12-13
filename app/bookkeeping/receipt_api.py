"""截图记账接口 (1.17.0 起, 1.18.0 交互入账): 快捷指令「双击背面 → 截图
→ 上传」的收图端点 + 令牌管理。

两套鉴权: POST /api/receipt 走令牌头 (X-Receipt-Token) 或会话 cookie
(页内相册导入), 两条路都落到上传者名下; 令牌管理走会话。

1.18.0 交互入账: AI 连类别一起猜 (从家里的真树里选) —— 猜中了收图时
直接落账 (回执 entered=true, 通知一句完事); 没猜中回执带候选类别
(categories), 快捷指令「从列表中选取」弹给用户点, 点完 POST confirm
落账。草稿的列/确认/删/看图住 receipt_draft_api (200 行帽分家)。
"""
import hashlib
import json
import secrets
from urllib.parse import urlencode
from datetime import timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import account_store, database
from ..models import User
from . import store
from .receipt_body import decode_bytes, read_image
from .receipt_llm import llm_parse_receipt
from .receipt_ocr import ocr_receipt, parse_payment
from .schemas import TokenOut
from .store.models import Receipt
from .store.engine import PROJECT_DIR

router = APIRouter(prefix="/api")

_HOME_TZ = timezone(timedelta(hours=8))   # 家用口径: 表单日期时刻按东八区


class ReceiptReport(BaseModel):
    """收图回执 (快捷指令的通知内容按它拼; confirm 路复用同形)。"""

    ok: bool = True
    duplicate: bool = False          # 手抖双击两下: 第二张直接回旧草稿
    receipt_id: int
    amount: float
    merchant: str
    goods: str = ""                  # 买的东西 (备注用它; 空 = 店铺兜底)
    kind: str = "expense"            # expense / income
    category: str = ""               # AI 认出的类别 (树内全名; 空 = 待选)
    form_url: str = ""               # 打开即预填的记一笔表单 (快捷指令末步)


def _auth_user(request: Request, users: Session, bk: Session) -> str:
    """令牌或会话, 有一条就认 (快捷指令带令牌头; 页内导入带 cookie)。"""
    token = request.headers.get("x-receipt-token", "") \
        or request.query_params.get("token", "")
    token_user = store.user_for_token(bk, token)
    if token_user:
        return token_user
    session_user = account_store.user_for_cookie(
        request.cookies.get("auth", ""), users)
    if session_user:
        return session_user.uuid
    raise HTTPException(401, "要上传令牌 (快捷指令) 或登录会话 (页内导入)")


def _require_user(request: Request, users: Session) -> User:
    """已登录账号, 否则 401 (同 webapp 那枚 — 拆文件防环引, 各留一份)。"""
    user = account_store.user_for_cookie(request.cookies.get("auth", ""), users)
    if user is None:
        raise HTTPException(401, "未登录")
    return user


def _receipts_dir() -> Path:
    """落图位置 (函数化: 测试 monkeypatch 到临时目录, 不写真档)。"""
    return PROJECT_DIR / "data" / "receipts"


@router.post("/receipt", response_model=None)
async def upload_receipt(request: Request,
                         users: Session = Depends(database.get_users_db),
                         bk: Session = Depends(store.get_db)) -> ReceiptReport | Response:
    """收一张图: 存档 → 识别 (AI 优先/OCR 兜底) → 落草稿; 类别猜中直接落账。

    三种入参 (2026-12-13 iOS 未签名快捷指令拒导入后定型): JSON body
    {image: base64} (页内导入/旧快捷指令); multipart 文件字段 image=
    (快捷指令 4 动作版 —— 请求体选「自定义/文件」, 免变量插值); 令牌
    可在 X-Receipt-Token 头或 ?token= 查询参数 (URL 里带令牌, 快捷指
    令的 URL 一行纯文本可复制)。回执多一枚 notify 文案 —— 快捷指令的
    「显示通知」直接展示它, 不用在指令里拼字段。"""
    user = _auth_user(request, users, bk)
    raw, ext = decode_bytes(await read_image(request))
    md5 = hashlib.md5(raw).hexdigest()      # noqa: S324 (去重指纹, 非安全用途)
    old = store.find_receipt_by_md5(bk, user, md5)
    if old is not None:
        # 手抖双击两下: 回执也要给表单网址 (照旧弹预填表单, 保存只记一笔)
        report = _report(old, "expense", "", request)
        report.duplicate = True
        if request.query_params.get("fmt") == "text":
            return Response(report.form_url, media_type="text/plain; charset=utf-8")
        return report
    folder = _receipts_dir()
    folder.mkdir(parents=True, exist_ok=True)
    fname = f"{secrets.token_hex(8)}{ext}"
    (folder / fname).write_bytes(raw)
    amount, merchant, goods, kind, category, clock = _recognize(
        str(folder / fname), bk)
    if category and category not in store.category_names(bk, kind):
        category = ""                       # AI 幻觉的树外名: 当没认出
    category = _final_category(bk, user, merchant, kind, category, clock)
    row = store.create_receipt(bk, user, fname, md5, amount, merchant, goods,
                               f"{amount} {merchant} {goods} {kind} {category}",
                               ai_raw=json.dumps(
                                   {"amount": amount, "note": goods,
                                    "category": category, "kind": kind,
                                    "time": clock}, ensure_ascii=False))
    # 表单流 (1.18.3 用户定稿「弹出表单, 填好之后再提交」): 不自动入账,
    # 回执带 form_url —— 快捷指令最后一步「打开 URL」弹出记一笔表单,
    # 全部预填, 用户过目调整后点保存才入账 (走正常建账路)。
    # ?fmt=text: 回纯文本整条网址 (快捷指令 4 动作版: 上游输出直接给
    # 「打开 URL」, 免「获取词典值」—— JSON 字符串会被 iOS 当多信息
    # 文本, 打开 URL 拒转, 2026-12-13 用户实报)。
    report = _report(row, kind, category, request)
    if request.query_params.get("fmt") == "text":
        return Response(report.form_url, media_type="text/plain; charset=utf-8")
    return report


def _report(row: Receipt, kind: str, category: str,
            request: Request) -> ReceiptReport:
    """收图回执 (表单流): form_url 打开即预填的记一笔表单 —— 金额/备注
    (买的东西)/类别/日期时刻全带, 快捷指令「打开 URL」一步弹给用户,
    检查调整后保存才入账 (填好之后再提交)。"""
    # 时刻口径 (1.18.4 用户点名): 页面上的交易钟点优先, 认不出回落当前
    when = row.created_at.astimezone(_HOME_TZ)
    if row.ai_raw:
        try:
            clock = json.loads(row.ai_raw).get("time", "")
        except ValueError:
            clock = ""
        if clock:
            when = when.replace(hour=int(clock[:2]), minute=int(clock[3:5]))
    display = row.goods or row.merchant          # 备注口径: 买的东西优先
    form = urlencode({
        "rc": row.id, "amt": row.amount or "", "note": display,
        "merch": row.merchant, "cat": category, "kind": kind,
        "d": when.strftime("%Y-%m-%d"), "t": when.strftime("%H:%M")})
    origin = f"{request.url.scheme}://{request.url.netloc}"   # 打开 URL 要绝对地址
    return ReceiptReport(
        receipt_id=row.id, amount=row.amount, merchant=row.merchant,
        goods=row.goods, kind=kind, category=category,
        form_url=f"{origin}/bookkeeping/?{form}")


def _final_category(bk: Session, user: str, merchant: str, kind: str,
                    category: str, clock: str) -> str:
    """类别三关 (1.18.4): 学习覆盖 (同商户用户改过的直接生效, 不让 AI
    重犯) → 树内校验 (幻觉当没认出) → 餐饮按钟点细分早/午/晚/夜宵。"""
    for pick in (store.learned_category(bk, user, merchant), category):
        if pick and pick in store.category_names(bk, kind):
            category = pick
            break
    return store.meal_detail(bk, kind, category, clock)


def _recognize(path: str, bk: Session
               ) -> tuple[float, str, str, str, str, str]:
    """识别: AI 优先 (真树猜类别 + 同商户修正史喂习惯) → OCR 兜底。

    第六位是页面上的交易钟点 (HH:MM), 认不出空串 (回落当前时刻)。"""
    parsed = llm_parse_receipt(path, store.category_names(bk, "expense"),
                               store.category_names(bk, "income"))
    if parsed is not None:
        return parsed                    # 学习在调用方做覆盖 (learned_category)
    text = ocr_receipt(path)
    amount, merchant = parse_payment(text)
    return amount, merchant, "", "expense", "", ""




@router.get("/receipt-token", response_model=TokenOut)
def get_receipt_token(request: Request,
                      users: Session = Depends(database.get_users_db),
                      bk: Session = Depends(store.get_db)) -> TokenOut:
    """取令牌 (第一次生成, 之后不变 —— 设置页展示给快捷指令贴)。"""
    user = _require_user(request, users)
    return TokenOut(token=store.token_for(bk, user.uuid))


@router.post("/receipt-token/reset", response_model=TokenOut)
def reset_receipt_token(request: Request,
                        users: Session = Depends(database.get_users_db),
                        bk: Session = Depends(store.get_db)) -> TokenOut:
    """换新令牌 (旧的即废): 手机丢了/怀疑泄露时用。"""
    user = _require_user(request, users)
    return TokenOut(token=store.reset_token(bk, user.uuid))
