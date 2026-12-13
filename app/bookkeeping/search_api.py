"""搜索接口 (1.16.0 远端口径): 以库为准的账单搜索路由层。

查询逻辑住在 store.search; 独立成模块是 webapp.py 的 200 行帽所迫
(与 category_admin / recurring_admin 同款拆法)。页面端搜索页
(bookkeeping-search.js) 每次搜打这里 —— 客户端本地副本可能滞后/有洞,
搜真账; 断网时页面端回落本地过滤。
"""
import re
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from .. import account_store, database
from ..models import User
from .schemas import EntryOut, SearchResponse
from . import store
from .store.search import FIELDS as SEARCH_FIELDS

router = APIRouter(prefix="/api")


def _require_user(request: Request, users: Session) -> User:
    """已登录账号, 否则 401 (同 webapp 那枚 — 拆文件防环引, 各留一份)。"""
    user = account_store.user_for_cookie(request.cookies.get("auth", ""), users)
    if user is None:
        raise HTTPException(401, "未登录")
    return user


@router.get("/search", response_model=SearchResponse)
def bookkeeping_search(q: str, request: Request,
                       field: str = "all",
                       date_from: str = Query(..., alias="from"),
                       date_to: str = Query(..., alias="to"),
                       users: Session = Depends(database.get_users_db),
                       bk: Session = Depends(store.get_db)) -> SearchResponse:
    """搜索: 字段与日期口径与搜索页同构; q 为空返回空列表。"""
    _require_user(request, users)
    needle = q.strip().lower()
    if field not in SEARCH_FIELDS:
        raise HTTPException(400, "field 不合法")
    for d in (date_from, date_to):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            raise HTTPException(400, "日期格式应为 YYYY-MM-DD")
    rows = (store.search_entries(bk, needle, field, date_from, date_to)
            if needle else [])
    names = {u.uuid: u.name for u in account_store.list_users(users)}
    return SearchResponse(entries=[
        EntryOut(
            id=row.id, receipt_id=row.receipt_id,
            date=row.date, time=row.time, amount=row.amount,
            kind=row.kind, category=row.category,
            tags=row.tags.split(",") if row.tags else [],
            note=row.note, deleted=row.deleted,
            updated_at=row.updated_at.replace(tzinfo=timezone.utc),
            created_by_name=names.get(row.created_by, "未知"),
            updated_by_name=names.get(row.updated_by, "未知")) for row in rows])
