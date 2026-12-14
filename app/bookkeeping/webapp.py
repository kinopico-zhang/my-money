"""My Money (家庭记账) 的路由层 —— 独立小应用, 挂在主应用的 /bookkeeping 下。

与 My Tesla 只共享账号体系: 同一枚会话 cookie (authentication) +
同一个账号库 (account_store / users.db)。页面、静态资源、数据库、
路由都在本包; 未登录拦截在主应用中间件 (页面 302 / API 401), 这里再兜一层。
"""
from datetime import timezone
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import account_store, database
from ..home.staticfiles import VersionedStaticFiles
from ..models import User
from ..schemas import ChangelogVersion
from . import changelog, store
from .receipt_api import router as receipt_router
from .front_log_routes import router as front_log_router
from .receipt_form import form_router
from .receipt_shortcut import shortcut_router
from .receipt_draft_api import router as receipt_draft_router
from .search_api import router as search_router
from .category_admin import admin as category_admin
from .recurring_admin import admin as recurring_admin
from .schemas import (CategoryTree, EntryOut, SyncRequest, SyncResponse)

STATIC_DIR = Path(__file__).resolve().parent / "static"
HOME_STATIC_DIR = Path(__file__).resolve().parents[1] / "home" / "static"

bk_app = FastAPI(title="My Money", docs_url=None, redoc_url=None,
                 openapi_url=None)
api = APIRouter(prefix="/api")


@bk_app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(
        _: Request, exc: SQLAlchemyError) -> JSONResponse:
    """数据库异常统一 503 (挂载的子应用各自处理, 主应用的兜不到这里)。"""
    return JSONResponse({"detail": f"数据库查询失败: {exc}"}, status_code=503)


def _page(fname: str, request: Request, directory: Path | None = None) -> FileResponse:
    """HTML 页面: 带 ?v= 的一年 immutable (?v= 家规配套 — 2026-10-03 点子页
    秒开的主修, 手机公网点页不再先等服务器点头), 不带的 **no-store** —
    no-cache+ETag 的协商版 iOS PWA 首启根本不发 (直接吃磁盘缓存, 旧
    JS 滞留数日, 2026-12-14 实报「PWA 里旧代码看图裂」); no-store 每次
    启动必拿最新页面 (页面几 KB, 家用无感)。

    目录缺省记账应用自己的静态目录; 登录页是门厅共享层的。"""
    resp = FileResponse((directory or STATIC_DIR) / fname)
    resp.headers["Cache-Control"] = (
        "public, max-age=31536000, immutable"
        if "v" in request.query_params else "no-store")
    return resp


def _require_user(request: Request, users: Session) -> User:
    """已登录账号, 否则 401 (中间件已拦, 这里兜底)。"""
    user = account_store.user_for_cookie(request.cookies.get("auth", ""), users)
    if user is None:
        raise HTTPException(401, "未登录")
    return user


@bk_app.get("/")
def bookkeeping_page(request: Request) -> FileResponse:
    """记账页: 离线优先 (本地保存, 联网同步), 多人账本。"""
    return _page("bookkeeping.html", request)


bare_root = APIRouter()


@bare_root.get("/bookkeeping", include_in_schema=False)
def bookkeeping_root(request: Request) -> FileResponse:
    """记账页, 挂载点裸地址版: /bookkeeping (无斜杠) 是 manifest 的 start_url、
    门厅账号页链接、登录后回跳共同的落点, 而 Mount 不收裸地址 — 原先 307 跳
    /bookkeeping/ 再取页, 手机公网冷启动每次白付一跳往返 (2026-10-03 砍掉)。
    本路由由宿主 (组合仓 / 单仓跑) include, 认同一枚会话中间件。"""
    return _page("bookkeeping.html", request)


@bk_app.get("/login")
def bookkeeping_login_page(request: Request) -> FileResponse:
    """记账应用 scope 内的登录页 (门厅那张): 会话过期 302 过来不越界。"""
    return _page("login.html", request, directory=HOME_STATIC_DIR)


@bk_app.get("/changelog")
def bookkeeping_changelog_page() -> RedirectResponse:
    """更新日志页 (1.8.0 起住推入层, 独立页退役): 老链接/收藏落回记账主页,
    进去后点「设置 → 更新日志」即见同一份内容。"""
    return RedirectResponse("/bookkeeping/", status_code=307)


@bk_app.get("/settings")
def bookkeeping_settings_page() -> RedirectResponse:
    """设置页 (1.8.0 起住推入层, 独立页退役): 老链接/收藏落回记账主页。"""
    return RedirectResponse("/bookkeeping/", status_code=307)


@bk_app.get("/stats")
def bookkeeping_stats_page() -> RedirectResponse:
    """统计页 (1.8.0 起住推入层, 独立页退役): 老链接/收藏落回记账主页。"""
    return RedirectResponse("/bookkeeping/", status_code=307)


@bk_app.get("/categories")
def bookkeeping_categories_page() -> RedirectResponse:
    """类别管理页 (1.8.0 起住推入层, 独立页退役): 老链接/收藏落回记账主页。"""
    return RedirectResponse("/bookkeeping/", status_code=307)


@bk_app.get("/changelog/api/entries")
def bookkeeping_changelog_entries(
        request: Request,
        users: Session = Depends(database.get_users_db)) -> list[ChangelogVersion]:
    """更新日志版本 (新→老), 每版是一批改动的合并。"""
    _require_user(request, users)
    return changelog.entries()


@api.post("/logout")
def logout() -> JSONResponse:
    """登出 (清本设备的 cookie; 与 My Tesla 是同一枚会话)。"""
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("auth", path="/tesla")   # 单用户时代的旧 path cookie
    resp.delete_cookie("auth", path="/")
    return resp


@api.get("/categories")
def bookkeeping_categories(request: Request,
                           users: Session = Depends(database.get_users_db),
                           bk: Session = Depends(store.get_db)
                           ) -> CategoryTree:
    """类别树 + 标签种子 (挖财导入): 支出/收入各自的大类 + 子类 + 历史标签,
    画弹层胶囊和标签胶囊用。"""
    _require_user(request, users)
    return store.category_tree(bk)


@api.post("/sync", response_model=SyncResponse)
def bookkeeping_sync(body: SyncRequest, request: Request,
                     users: Session = Depends(database.get_users_db),
                     bk: Session = Depends(store.get_db)) -> SyncResponse:
    """同步: 上行本地改动 (LWW 合并) + 增量下发别人的改动。

    记账人 (created_by / updated_by) 由服务端按会话落, 客户端说了不算。
    """
    user = _require_user(request, users)
    try:
        store.materialize(bk)   # 周期账先落账: 到点的这拨随本次增量一起下发
        rows, server_now = store.sync_entries(
            bk, user.uuid, body.entries, body.last_sync)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    names = {u.uuid: u.name for u in account_store.list_users(users)}
    entries = [EntryOut(
        id=row.id, receipt_id=row.receipt_id,
        date=row.date, time=row.time, amount=row.amount, kind=row.kind,
        category=row.category, tags=row.tags.split(",") if row.tags else [],
        note=row.note, deleted=row.deleted,
        updated_at=row.updated_at.replace(tzinfo=timezone.utc),
        created_by_name=names.get(row.created_by, "未知"),
        updated_by_name=names.get(row.updated_by, "未知")) for row in rows]
    return SyncResponse(
        server_now=server_now.replace(tzinfo=timezone.utc),
        entries=entries)


bk_app.include_router(api)
bk_app.include_router(search_router)
bk_app.include_router(receipt_router)
bk_app.include_router(shortcut_router)
bk_app.include_router(form_router)
bk_app.include_router(front_log_router)
bk_app.include_router(receipt_draft_router)
bk_app.include_router(category_admin)
bk_app.include_router(recurring_admin)
# 记账静态: 带 ?v= 的回一年 immutable (?v= 家规配套 — 手机公网导航提速的主修)
bk_app.mount("/static", VersionedStaticFiles(directory=STATIC_DIR), name="static")
