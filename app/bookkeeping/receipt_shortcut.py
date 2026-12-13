"""生成用户的「双击记账」快捷指令文件 (.shortcut, 二进制 plist, 1.18.0)。

模板是离线产物 (python-shortcuts 库在构建机上生成后入库): 库不进运行
依赖 —— 模板是数据不是代码。端点按下载者的令牌 + 实际访问地址现替换
占位串后原样下发。

生成时的两个坑 (留档): 库的变量插值正则只认 ASCII, 变量名全用 ASCII
(IMG/RESP/…); Python 3.13 移除了 plistlib.Data, 库的图标步要猴补丁。
**iOS 18.7 实测拒导入未签名 .shortcut (2026-12-13 用户实报「不支持导
入未签名的快捷指令文件」), 签名要走 Apple (iCloud 分享/Mac 的
shortcuts sign) —— 端点保留但不再是主推路: 主推 = 页内 4 动作手工配
置 + 带 token 的收图 URL 一键复制 (receipts.js)。**
"""
from pathlib import Path
from plistlib import PlistFormat, dumps, loads
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import database
from . import store
from .receipt_api import _require_user

_TEMPLATE_PATH = Path(__file__).resolve().parent / "receipt_shortcut.template.shortcut"
_PLACEHOLDER_URL = "https://placeholder.example"
_PLACEHOLDER_TOKEN = "PLACEHOLDER_TOKEN"

shortcut_router = APIRouter(prefix="/api")


def build_shortcut(token: str, receipt_url: str) -> bytes:
    """烤出一份快捷指令: receipt_url 是收图端点全地址
    (https://域名:8500/bookkeeping/api/receipt)。模板里收图/确认两个
    文本动作共用同一前缀 (占位域名), 按前缀一并替换 —— 附件里的变量
    ({{RID}} 已是替换字符) 不受影响。"""
    if not receipt_url.endswith("/bookkeeping/api/receipt"):
        raise ValueError("receipt_url 应是收图端点全地址")
    base = receipt_url.removesuffix("/bookkeeping/api/receipt")
    data = loads(_TEMPLATE_PATH.read_bytes())
    _replace(data, _PLACEHOLDER_TOKEN, token)
    _replace(data, _PLACEHOLDER_URL, base)
    return dumps(data, fmt=PlistFormat.FMT_BINARY)


@shortcut_router.get("/receipt-shortcut")
def download_receipt_shortcut(request: Request,
                              users: Session = Depends(database.get_users_db),
                              bk: Session = Depends(store.get_db)) -> Response:
    """下载「双击记账」快捷指令 (.shortcut, 未签名二进制 plist)。

    谁下载就烤谁的令牌; 地址按本次请求的访问口径现算 (公网域名/局域
    网 IP 都对)。iOS 18.7 起拒导入未签名文件 —— 能导入的环境 (旧版/
    开了信任开关) 装完即用, 拒的话走页内的 4 动作手工配置。"""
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


def _replace(obj: object, old: str, new: str) -> None:
    """递归替换 plist 树里所有字面字符串 (占位符 → 实值)。"""
    if isinstance(obj, str):
        return                     # str 不可原地换, 由容器层重写
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str) and old in value:
                obj[key] = value.replace(old, new)
            else:
                _replace(value, old, new)
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            if isinstance(value, str) and old in value:
                obj[i] = value.replace(old, new)
            else:
                _replace(value, old, new)
