"""截图记账的草稿管理接口 (1.18.0): 列表 / 看图 / 收档 / 确认入账 / 删除。

拆自 receipt_api (200 行帽按域分家)。确认入账 (confirm) 是快捷指令
「从列表中选取」点完类别的回传: 服务端直接落账 (recurring.materialize
同款服务端行, 同步协议本来就认)。删除 = 行 + 图文件一起走。
"""
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import database
from ..models import User
from .front_log_routes import log_server_front
from . import store
from .receipt_api import ReceiptReport, _auth_user, _receipts_dir, _require_user
from .schemas import ReceiptOut

router = APIRouter(prefix="/api")

_HOME_TZ = timezone(timedelta(hours=8))   # 家用口径: 入账日期时刻按东八区


class ConfirmIn(BaseModel):
    """确认入账请求: 用户从候选里点的类别 (树内全名)。"""

    category: str = Field(min_length=1, max_length=24)


class ReceiptDoneIn(BaseModel):
    """收档请求 (1.18.4 学习闭环): 用户最终提交的表单值 —— 与草稿上的
    AI 原始识别 (ai_raw) 对照, 同商户的修正史喂回 AI 预填。全字段可选
    (老客户端不带也能收档)。"""

    amount: str = ""
    note: str = Field(default="", max_length=60)
    category: str = Field(default="", max_length=24)
    kind: str = ""
    date: str = ""
    time: str = ""


@router.get("/receipts", response_model=list[ReceiptOut])
def list_receipts(request: Request,
                  users: Session = Depends(database.get_users_db),
                  bk: Session = Depends(store.get_db)) -> list[ReceiptOut]:
    """待记草稿 (新的在前; 会话鉴权 —— 页内拉列表)。"""
    user = _require_user(request, users)
    return [ReceiptOut(
        id=row.id,
        created_at=row.created_at.replace(tzinfo=timezone.utc),
        amount=row.amount, merchant=row.merchant, goods=row.goods,
        image_url=f"/bookkeeping/api/receipts/{row.id}/image")
        for row in store.list_pending(bk, user.uuid)]


@router.post("/receipts/{receipt_id}/confirm", response_model=ReceiptReport)
def receipt_confirm(receipt_id: int, body: ConfirmIn, request: Request,
                    users: Session = Depends(database.get_users_db),
                    bk: Session = Depends(store.get_db)) -> ReceiptReport:
    """确认入账 (1.18.0 交互): 用户点了类别 → 服务端落账 + 草稿收档。

    鉴权与收图同款 (令牌或会话): 快捷指令那头带令牌, 页内带 cookie。"""
    user = _auth_user(request, users, bk)
    row = store.get_receipt(bk, receipt_id)
    if row is None or row.user != user:      # 归属: 只能动自己的草稿
        raise HTTPException(404, "没这张草稿")
    if row.status == "done":
        raise HTTPException(400, "这张已经记过了")
    if row.amount <= 0:
        raise HTTPException(400, "金额没认出来, 进 app 打开补一下再记")
    kind = _kind_for_category(bk, body.category)
    if kind is None:
        raise HTTPException(400, "类别不在账本里")
    when = row.created_at.astimezone(_HOME_TZ)
    store.create_entry_from_receipt(
        bk, row.user, when.strftime("%Y-%m-%d"), when.strftime("%H:%M"),
        row.amount, kind, body.category, row.goods or row.merchant)
    store.mark_done(bk, row.id)
    return ReceiptReport(receipt_id=row.id, amount=row.amount,
                         merchant=row.merchant, goods=row.goods, kind=kind,
                         category=body.category)


def _kind_for_category(bk: Session, category: str) -> str | None:
    """类别 → 方向 (它在支出树还是收入树; 两边同名按支出)。"""
    if category in store.category_names(bk, "expense"):
        return "expense"
    if category in store.category_names(bk, "income"):
        return "income"
    return None


@router.delete("/receipts/{receipt_id}")
def receipt_delete(receipt_id: int, request: Request,
                   users: Session = Depends(database.get_users_db),
                   bk: Session = Depends(store.get_db)) -> dict[str, bool]:
    """删草稿 (行 + 图文件一起走; 会话鉴权 —— 页内操作)。"""
    user = _require_user(request, users)
    row = store.get_receipt(bk, receipt_id)
    if row is None or row.user != user.uuid:
        raise HTTPException(404, "没这张草稿")
    if not store.delete_receipt(bk, receipt_id):
        raise HTTPException(404, "没这张草稿")
    (_receipts_dir() / row.image).unlink(missing_ok=True)
    return {"ok": True}


@router.post("/receipts/{receipt_id}/done")
def receipt_done(receipt_id: int, request: Request,
                 body: ReceiptDoneIn | None = None,
                 users: Session = Depends(database.get_users_db),
                 bk: Session = Depends(store.get_db)) -> dict[str, bool]:
    """草稿收档 (页内记一笔保存完调): 图留着, 列表里不再出现。

    body 带用户最终提交的表单值 (1.18.4 学习闭环): 存进 submitted ——
    收图时按同商户查修正史喂 AI, 不重犯用户改过的错。

    收档闸 (1.18.17): 对应账行必须已在服务器 —— 前端保存后 1.2 秒才
    上行, 秒关 Web 视图会把上行吞掉 (2026-12-21 三笔实案: 收了档账
    没上, 两头空)。没账行 400, 草稿留待记, 网恢复重记不丢。"""
    user = _require_user(request, users)
    if not _own_receipt(bk, user, receipt_id):
        raise HTTPException(404, "没这张草稿")
    if store.entry_for_receipt(bk, receipt_id) is None:
        raise HTTPException(400, "这笔还没入账, 先在表单里保存")
    if body is not None:
        store.record_submission(bk, receipt_id, body.model_dump())
    if not store.mark_done(bk, receipt_id):
        raise HTTPException(404, "没这张草稿")
    return {"ok": True}


def _own_receipt(bk: Session, user: User, receipt_id: int) -> bool:
    """这张草稿存在且归当前账号 (收图按令牌认主, 页内操作再验一次归属)。"""
    row = store.get_receipt(bk, receipt_id)
    return row is not None and row.user == user.uuid


@router.get("/receipts/{receipt_id}/image", response_model=None)
def receipt_image(receipt_id: int, request: Request,
                  users: Session = Depends(database.get_users_db),
                  bk: Session = Depends(store.get_db)) -> FileResponse | Response:
    """看原图 (1.18.14 用户令「所有的图都可以彼此看到」: 账本全家一本,
    截图跟着共享 —— 登录即可看, 收档/删除/确认仍只归主人)。

    所有响应 (含 401/404) 都带 no-cache (1.18.9): 401 裂图一旦被 iOS
    缓存住, 之后一直吐裂图 (用户实报「图片打不开」的服务端唯一可疑
    面); no-cache 走 ETag 协商, 图没变 304 省流量, 变了现拉。"""
    try:
        _require_user(request, users)    # 会话闸: 登录即可 (谁的不重要了)
    except HTTPException as exc:      # 401 也带 no-cache (裂图别被 iOS 缓存住)
        return Response(status_code=exc.status_code,
                        headers={"Cache-Control": "no-cache"})
    row = store.get_receipt(bk, receipt_id)
    path = _receipts_dir() / row.image if row is not None else None
    if path is None or not path.is_file():
        # 404 自报成因 (1.18.12): 行不在/文件不在 —— 服务端视角直接落
        # front-doctor, HTTP 体带人话 (客户端 alt 直显, 不再两头猜)
        if row is None:
            why, say = "行不在", "这张截图没记录了"
        else:
            why, say = "图文件不在", "截图文件不在了"
        log_server_front("img-404", f"rc={receipt_id} {why} "
                                    f"({row.image if row else '-'})")
        return JSONResponse({"detail": say}, status_code=404,
                            headers={"Cache-Control": "no-cache"})
    media = "image/png" if path.suffix == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media,
                        headers={"Cache-Control": "no-cache"})
