"""截图记账接口 (1.17.0 起, 1.18.0 交互入账): 快捷指令「双击背面 → 截图
→ 上传」的收图端点 + 令牌管理。

两套鉴权: POST /api/receipt 走令牌头 (X-Receipt-Token) 或会话 cookie
(页内相册导入), 两条路都落到上传者名下; 令牌管理走会话。

1.18.0 交互入账: AI 连类别一起猜 (从家里的真树里选) —— 猜中了收图时
直接落账 (回执 entered=true, 通知一句完事); 没猜中回执带候选类别
(categories), 快捷指令「从列表中选取」弹给用户点, 点完 POST confirm
落账。草稿的列/确认/删/看图住 receipt_draft_api (200 行帽分家)。
"""
import base64
import binascii
import hashlib
import secrets
from urllib.parse import quote
from datetime import timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import account_store, database
from ..models import User
from . import store
from .receipt_llm import llm_parse_receipt
from .receipt_shortcut import build_shortcut
from .receipt_ocr import ocr_receipt, parse_payment
from .schemas import ReceiptIn, TokenOut
from .store.models import Receipt
from .store.engine import PROJECT_DIR

router = APIRouter(prefix="/api")

_MAX_IMAGE_BYTES = 6_500_000        # 截图上限 (≈ 截屏 2~3MB, 留足余量)
_HOME_TZ = timezone(timedelta(hours=8))   # 家用口径: 入账日期时刻按东八区


class ReceiptReport(BaseModel):
    """收图回执 (快捷指令的通知内容按它拼; confirm 路复用同形)。"""

    ok: bool = True
    duplicate: bool = False          # 手抖双击两下: 第二张直接回旧草稿
    receipt_id: int
    amount: float
    merchant: str
    kind: str = "expense"            # expense / income
    category: str = ""               # AI 认出的类别 (树内全名; 空 = 待选)
    categories: list[str] = []       # 待选时候选 (大类, 快捷指令弹列表用)
    entered: bool = False            # 已直接落账 (通知一句完事)


def _auth_user(request: Request, users: Session, bk: Session) -> str:
    """令牌或会话, 有一条就认 (快捷指令带令牌头; 页内导入带 cookie)。"""
    token_user = store.user_for_token(bk, request.headers.get("x-receipt-token", ""))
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


def _decode_image(body: ReceiptIn) -> tuple[bytes, str]:
    """base64 → 原始字节 + 扩展名 (PNG/JPEG 魔数认, 别的拒收)。

    宽容化 (2026-12-13 用户实报「通知显示不是合法 base64」): iOS 快捷指令
    的 Base64 编码输出可能带 MIME 换行 (76 字符一折) 或 data: URL 前缀
    —— 剥前缀 + 默认解码 (丢弃换行等表外字符), 乱输入由魔数关兜底。"""
    image = body.image.strip()
    if image.startswith("data:"):
        image = image.split(",", 1)[-1]        # data:image/png;base64,xxxx
    try:
        raw = base64.b64decode(image)          # validate=False: 容换行
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(400, "图不是合法的 base64") from exc
    if len(raw) > _MAX_IMAGE_BYTES:
        raise HTTPException(413, "图太大了 (上限约 6MB)")
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return raw, ".png"
    if raw.startswith(b"\xff\xd8"):
        return raw, ".jpg"
    raise HTTPException(400, "只收截图 (PNG/JPEG)")


@router.post("/receipt", response_model=ReceiptReport)
def upload_receipt(body: ReceiptIn, request: Request,
                   users: Session = Depends(database.get_users_db),
                   bk: Session = Depends(store.get_db)) -> ReceiptReport:
    """收一张图: 存档 → 识别 (AI 优先/OCR 兜底) → 落草稿; 类别猜中直接落账。"""
    user = _auth_user(request, users, bk)
    raw, ext = _decode_image(body)
    md5 = hashlib.md5(raw).hexdigest()      # noqa: S324 (去重指纹, 非安全用途)
    old = store.find_receipt_by_md5(bk, user, md5)
    if old is not None:
        return ReceiptReport(duplicate=True, receipt_id=old.id,
                             amount=old.amount, merchant=old.merchant)
    folder = _receipts_dir()
    folder.mkdir(parents=True, exist_ok=True)
    fname = f"{secrets.token_hex(8)}{ext}"
    (folder / fname).write_bytes(raw)
    amount, merchant, kind, category = _recognize(str(folder / fname), bk)
    if category and category not in store.category_names(bk, kind):
        category = ""                       # AI 幻觉的树外名: 当没认出
    entered = bool(amount and category)
    row = store.create_receipt(bk, user, fname, md5, amount, merchant,
                               f"{amount} {merchant} {kind} {category}")
    if entered:
        _book_receipt(bk, row, kind, category)
    return _report(bk, row, kind, category, entered)


def _report(bk: Session, row: Receipt, kind: str, category: str,
            entered: bool) -> ReceiptReport:
    """收图回执: 已入账的带类别; 待选的带候选大类 (快捷指令弹列表用)。"""
    if entered:
        return ReceiptReport(receipt_id=row.id, amount=row.amount,
                             merchant=row.merchant, kind=kind,
                             category=category, entered=True)
    tops = [name for name in store.category_names(bk, kind) if "/" not in name]
    return ReceiptReport(receipt_id=row.id, amount=row.amount,
                         merchant=row.merchant, kind=kind,
                         category="", categories=tops)


def _book_receipt(bk: Session, row: Receipt, kind: str, category: str) -> None:
    """草稿直接落账 (recurring.materialize 同款服务端行) + 草稿收档。"""
    when = row.created_at.astimezone(_HOME_TZ)
    store.create_entry_from_receipt(
        bk, row.user, when.strftime("%Y-%m-%d"), when.strftime("%H:%M"),
        row.amount, kind, category, row.merchant)
    store.mark_done(bk, row.id)


def _recognize(path: str, bk: Session) -> tuple[float, str, str, str]:
    """识别: AI 优先 (喂家里的真树猜类别) → 本地 OCR 兜底 (不猜类别)。"""
    parsed = llm_parse_receipt(path, store.category_names(bk, "expense"),
                               store.category_names(bk, "income"))
    if parsed is not None:
        return parsed
    text = ocr_receipt(path)
    amount, merchant = parse_payment(text)
    return amount, merchant, "expense", ""


@router.get("/receipt-shortcut")
def download_receipt_shortcut(request: Request,
                              users: Session = Depends(database.get_users_db),
                              bk: Session = Depends(store.get_db)) -> Response:
    """下载「双击记账」快捷指令 (.shortcut, 未签名二进制 plist)。

    谁下载就烤谁的令牌 (装完即用零配置); 地址按本次请求的访问口径现算
    (公网域名/局域网 IP 都对)。iOS 导入时弹「不受信任的快捷指令」确认
    一次即可 (家庭自用文件)。"""
    user = _require_user(request, users)
    token = store.token_for(bk, user.uuid)
    here = str(request.url)                    # …/bookkeeping/api/receipt-shortcut
    receipt_url = here[: here.rfind("/")] + "/receipt"
    content = build_shortcut(token, receipt_url)
    return Response(
        content, media_type="application/octet-stream",
        headers={"Content-Disposition":
                 'attachment; filename="bookkeeping-shortcut.shortcut"; '
                 f"filename*=UTF-8''{quote('双击记账.shortcut')}"})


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
