"""截图记账的表单通行证跳板 (1.18.6): 免登录打开预填表单。

快捷指令的「显示 Web 视图」不共享登录态, 表单链接会被登录墙 302 ——
双击完还要登一次, 断体验。跳板方案: 收图时 (令牌已验) 给这张草稿签
一张 30 分钟的通行证 (HMAC, 与会话同密钥), form_url 直指跳板; 打开
时验签 → 换正式会话 cookie → 302 落回带参数的账本页, 表单当场弹开,
全程无感。票据只盖「这一张草稿 + 这个用户」, 过期走正常登录。
"""
import time
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from .. import authentication, config

form_router = APIRouter()

_TTL_S = 30 * 60          # 通行证 30 分钟: 双击到弹表单就几秒, 30 分钟够宽


def make_form_pass(rc: int, user: str) -> str:
    """签通行证: exp.rc.user.sig (sig 盖三者, 会话同密钥)。"""
    exp = int(time.time()) + _TTL_S
    payload = f"form-pass:{exp}:{rc}:{user}"
    return f"{exp}.{rc}.{user}.{authentication.sign_payload(payload)}"


def _check_form_pass(st: str, rc: int) -> str:
    """验通行证 → 用户 uuid; 过期/错签/错草稿号 → 异常 (走正常登录)。"""
    parts = st.split(".")
    if len(parts) != 4:
        raise HTTPException(401, "通行证不认识")
    exp, got_rc, user, sig = parts
    if got_rc != str(rc) or int(exp) <= time.time():
        raise HTTPException(401, "通行证过期了")
    if not authentication.verify_payload(
            f"form-pass:{exp}:{got_rc}:{user}", sig):
        raise HTTPException(401, "通行证签名不对")
    return user


@form_router.get("/form/{rc}")
def receipt_form_entry(rc: int, request: Request) -> Response:
    """跳板: 验通行证 → 发会话 → 302 落回带参数的账本页 (表单弹开)。"""
    st = request.query_params.get("st", "")
    user = _check_form_pass(st, rc)
    params = {key: value for key, value in request.query_params.items()
              if key not in ("st",)}
    resp = RedirectResponse(
        "/bookkeeping/" + (f"?{urlencode(params)}" if params else ""),
        status_code=302)
    resp.delete_cookie("auth", path="/tesla")   # 旧 path 残留先清 (同登录)
    resp.set_cookie("auth", authentication.make_token(user),
                    max_age=config.SESSION_DAYS * 86400, httponly=True,
                    samesite="lax", path="/")
    return resp
