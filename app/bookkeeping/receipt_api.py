"""截图记账接口 (1.17.0): 快捷指令「双击背面 → 截图 → 上传」的收图端点。

两套鉴权: POST /api/receipt 走令牌头 (X-Receipt-Token —— 快捷指令没有
会话 cookie); 页内功能 (列草稿/看图/收档/令牌管理) 走会话 cookie。收图
同步等 OCR (1~3 秒) 把解析结果当场回给快捷指令通知 —— 用户双击完那声
「叮」里就带着金额。拆文件与 search_api 同款 (webapp 的 200 行帽)。
"""
import base64
import binascii
import hashlib
import secrets
from datetime import timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import account_store, database
from ..models import User
from . import store
from .receipt_llm import llm_parse_receipt
from .receipt_ocr import ocr_receipt, parse_payment
from .schemas import ReceiptIn, ReceiptOut, TokenOut
from .store.engine import PROJECT_DIR

router = APIRouter(prefix="/api")

_MAX_IMAGE_BYTES = 6_500_000        # 截图上限 (≈ 截屏 2~3MB, 留足余量)


class ReceiptReport(BaseModel):
    """收图回执 (快捷指令的通知内容按它拼)。"""

    ok: bool = True
    duplicate: bool = False          # 手抖双击两下: 第二张直接回旧草稿
    receipt_id: int
    amount: float
    merchant: str


def _require_user(request: Request, users: Session) -> User:
    """已登录账号, 否则 401 (同 webapp 那枚 — 拆文件防环引, 各留一份)。"""
    user = account_store.user_for_cookie(request.cookies.get("auth", ""), users)
    if user is None:
        raise HTTPException(401, "未登录")
    return user


def _recognize(path: str) -> tuple[float, str, str]:
    """识别: LLM 优先 → OCR 兜底; 返回 (金额, 商户, 留档文本)。"""
    parsed = llm_parse_receipt(path)
    if parsed is not None:
        return parsed[0], parsed[1], f"llm: {parsed[0]} {parsed[1]}"
    text = ocr_receipt(path)
    amount, merchant = parse_payment(text)
    return amount, merchant, text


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
    """收一张图成草稿 (令牌或会话, 有一条就认): 存档 → 识别 → 落库, 回执带金额。

    快捷指令那头没 cookie, 带令牌头; 页内相册导入有会话 cookie 没令牌 ——
    两条路都通, 都落到上传者自己名下的草稿 (谁交的图归谁待记)。"""
    user = store.user_for_token(bk, request.headers.get("x-receipt-token", ""))
    if not user:
        session_user = account_store.user_for_cookie(
            request.cookies.get("auth", ""), users)
        user = session_user.uuid if session_user else ""
    if not user:
        raise HTTPException(401, "要上传令牌 (快捷指令) 或登录会话 (页内导入)")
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
    # 识别两路 (1.17.0): 视觉模型优先 (网关配在 .env), 任何一步不顺
    # (没配/超时/回包不像话) 降级本地 OCR —— 两头都不成也照落草稿 (金额
    # 待人工), 收图不为识别失败退货。
    amount, merchant, text = _recognize(str(folder / fname))
    row = store.create_receipt(bk, user, fname, md5, amount, merchant, text)
    return ReceiptReport(receipt_id=row.id, amount=amount, merchant=merchant)


@router.get("/receipts", response_model=list[ReceiptOut])
def list_receipts(request: Request,
                  users: Session = Depends(database.get_users_db),
                  bk: Session = Depends(store.get_db)) -> list[ReceiptOut]:
    """待记草稿 (新的在前; 会话鉴权 —— 页内拉列表)。"""
    user = _require_user(request, users)
    return [ReceiptOut(
        id=row.id,
        created_at=row.created_at.replace(tzinfo=timezone.utc),
        amount=row.amount, merchant=row.merchant,
        image_url=f"/bookkeeping/api/receipts/{row.id}/image")
        for row in store.list_pending(bk, user.uuid)]


@router.post("/receipts/{receipt_id}/done")
def receipt_done(receipt_id: int, request: Request,
                 users: Session = Depends(database.get_users_db),
                 bk: Session = Depends(store.get_db)) -> dict[str, bool]:
    """草稿收档 (记一笔保存完调): 图留着, 列表里不再出现。

    归属校验: 只能动自己的草稿 (别人的 404, 同「不存在」口径不漏信息)。"""
    user = _require_user(request, users)
    if not _own_receipt(bk, user, receipt_id):
        raise HTTPException(404, "没这张草稿")
    if not store.mark_done(bk, receipt_id):
        raise HTTPException(404, "没这张草稿")
    return {"ok": True}


def _own_receipt(bk: Session, user: User, receipt_id: int) -> bool:
    """这张草稿存在且归当前账号 (收图按令牌认主, 页内操作再验一次归属)。"""
    row = store.get_receipt(bk, receipt_id)
    return row is not None and row.user == user.uuid


@router.get("/receipts/{receipt_id}/image")
def receipt_image(receipt_id: int, request: Request,
                  users: Session = Depends(database.get_users_db),
                  bk: Session = Depends(store.get_db)) -> FileResponse:
    """看原图 (确认时对照; 会话鉴权, 不带缓存头, 只看自己的)。"""
    user = _require_user(request, users)
    row = store.get_receipt(bk, receipt_id)
    if row is None or row.user != user.uuid:   # 归属一并验 (只看自己的)
        raise HTTPException(404, "没这张草稿")
    path = _receipts_dir() / row.image
    if not path.is_file():
        raise HTTPException(404, "图文件不在了")
    media = "image/png" if path.suffix == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media)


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
