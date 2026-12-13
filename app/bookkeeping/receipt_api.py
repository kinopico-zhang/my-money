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
from datetime import datetime, timedelta, timezone
import secrets
from urllib.parse import urlencode
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import account_store, database
from ..models import User
from . import store
from .receipt_body import decode_bytes, read_image
from .receipt_llm import ReceiptVision, llm_parse_receipt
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
    """收一张图: 存档 → 识别 (AI 优先/OCR 兜底) → 落草稿 + 表单回执。

    入参: JSON {image: base64} (页内导入) 或 multipart 文件字段 (快捷
    指令); 令牌在 X-Receipt-Token 头或 ?token= (URL 整条可复制)。"""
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
    vision = _recognize(str(folder / fname), bk)
    category = store.final_category(bk, user, vision.merchant, vision.kind,
                                    vision.category, vision.clock)
    row = store.create_receipt(
        bk, user, fname, md5, vision.amount, vision.merchant, vision.goods,
        f"{vision.amount} {vision.merchant} {vision.goods} "
        f"{vision.kind} {category}",
        ai_raw=_ai_raw_dump(vision.amount, vision.goods, category,
                            vision.kind, vision.clock, vision.day))
    # 表单流 (1.18.3 用户定稿): 不自动入账, 回执带 form_url, 快捷指令
    # 末步「显示 Web 视图/打开 URL」弹预填表单, 用户过目保存才入账。
    # ?fmt=text: 回纯文本整条网址 (JSON 字符串被 iOS 当多信息文本,
    # 打开 URL 拒转 — 2026-12-13 用户实报)。
    report = _report(row, vision.kind, category, request)
    if request.query_params.get("fmt") == "text":
        return Response(report.form_url, media_type="text/plain; charset=utf-8")
    return report


def _report(row: Receipt, kind: str, category: str,
            request: Request) -> ReceiptReport:
    """收图回执 (表单流): form_url 打开即预填的记一笔表单 —— 金额/备注
    (买的东西)/类别/日期时刻全带, 快捷指令「打开 URL」一步弹给用户,
    检查调整后保存才入账 (填好之后再提交)。"""
    when = _form_when(row)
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


def _ai_raw_dump(amount: float, goods: str, category: str, kind: str,
                clock: str, day: str) -> str:
    """AI 原始识别留档 (学习闭环的对照面)。"""
    return json.dumps({"amount": amount, "note": goods, "category": category,
                       "kind": kind, "time": clock, "date": day},
                      ensure_ascii=False)


def _form_when(row: Receipt) -> datetime:
    """表单的日期时刻: 页面上的交易日期+钟点优先 (付款时间, 订单页则
    下单时间 —— 往日订单的日期别拼到今天, 2026-12-13 品胜订单实报),
    认不出回落收图时刻。"""
    when = row.created_at.astimezone(_HOME_TZ)
    if row.ai_raw:
        try:
            raw = json.loads(row.ai_raw)
            day, clock = raw.get("date", ""), raw.get("time", "")
        except ValueError:
            return when
        if day:
            try:
                when = when.replace(year=int(day[:4]), month=int(day[5:7]),
                                    day=int(day[8:10]))
            except ValueError:
                pass
        if clock:
            when = when.replace(hour=int(clock[:2]), minute=int(clock[3:5]))
    return when




def _recognize(path: str, bk: Session) -> ReceiptVision:
    """识别: AI 优先 (真树猜类别) → OCR 兜底 (金额/店铺, 其余空)。"""
    parsed = llm_parse_receipt(path, store.category_names(bk, "expense"),
                               store.category_names(bk, "income"))
    if parsed is not None:              # 桩/旧代码可能回裸元组 — 收拢
        return parsed if isinstance(parsed, ReceiptVision) \
            else ReceiptVision(*parsed)
    amount, merchant = parse_payment(ocr_receipt(path))
    return ReceiptVision(amount, merchant, "", "expense", "", "", "")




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
