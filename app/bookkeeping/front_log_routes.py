"""前端打点回传路由 (1.18.12): 关键节点落 data/front-doctor.jsonl。

用户令「多加一些前端的日志, 不要每次都瞎猜」—— 开机版本/看图成败/
同步成败/运行错, 一行一事件 (2MB 滚动, 配方同 my-music playback-
doctor)。谁登录都能报, 事件字段封顶 (front_schemas)。"""
import time
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import account_store, database
from ..config import PROJECT_DIR
from .telemetry_common import append_jsonl

router = APIRouter(prefix="/api")

_LOG_LIMIT = 2 * 1024 * 1024


class FrontEvent(BaseModel):
    """单条前端事件 (字段封顶, 遥测不当日志炸弹)。"""

    t: int = 0
    line: str = Field(max_length=24)
    detail: str = Field(default="", max_length=200)


class FrontLogReport(BaseModel):
    """客户端回传一批前端事件。"""

    ua: str = Field(default="", max_length=200)
    events: list[FrontEvent] = Field(max_length=8)


@router.post("/front-log")
def front_log(body: FrontLogReport, request: Request,
              users: Session = Depends(database.get_users_db)) -> dict[str, bool]:
    """追加进 data/front-doctor.jsonl (谁登录都能报)。"""
    user = account_store.user_for_cookie(request.cookies.get("auth", ""), users)
    append_jsonl(_log_path(), [
        {"recv": round(time.time(), 3),
         "user": user.uuid[:8] if user else "匿名",
         "ua": body.ua, **event.model_dump()} for event in body.events])
    return {"ok": True}


def log_server_front(line: str, detail: str) -> None:
    """服务端侧打点 (1.18.12): 404 等自报成因, 与前端事件同一份档。"""
    append_jsonl(_log_path(), [{
        "recv": round(time.time(), 3), "user": "server", "ua": "",
        "t": int(time.time() * 1000), "line": line[:24],
        "detail": detail[:200]}])


def _log_path() -> Path:
    """落盘位置 (函数化: 测试 monkeypatch 到临时目录, 不写真档)。"""
    return PROJECT_DIR / "data" / "front-doctor.jsonl"
