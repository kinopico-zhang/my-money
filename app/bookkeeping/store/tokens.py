"""截图上传令牌 (1.17.0, 1.18.17 拆自 receipts 按域分家): 快捷指令没有
会话 cookie, 设置页生成/换新, 收图接口按令牌认主。比对走
hmac.compare_digest (防时序侧信道, 家庭口径下属于顺手做对)。"""
import hmac
import secrets
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ReceiptToken


def _now() -> datetime:
    """统一时区口径 (与 sync 一致: 存 UTC, 出接口时带 tz)。"""
    return datetime.now(timezone.utc)


def token_for(bk: Session, user: str) -> str:
    """令牌 get-or-create: 设置页第一次打开时生成, 之后一直用它。"""
    row = bk.get(ReceiptToken, user)
    if row is None:
        row = ReceiptToken(user=user, token=secrets.token_hex(20),
                           created_at=_now())
        bk.add(row)
        bk.commit()
    return row.token


def reset_token(bk: Session, user: str) -> str:
    """换一枚令牌 (旧的即废: 旧手机丢了/令牌泄露时用)。"""
    row = bk.get(ReceiptToken, user)
    if row is None:
        return token_for(bk, user)
    row.token = secrets.token_hex(20)
    row.created_at = _now()
    bk.commit()
    return row.token


def user_for_token(bk: Session, token: str) -> str | None:
    """令牌 → 账号 uuid (收图接口的鉴权); 不认得返回 None。"""
    for row in bk.scalars(select(ReceiptToken)):
        if hmac.compare_digest(row.token, token):
            return row.user
    return None
