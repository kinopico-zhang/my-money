"""截图记账草稿的存取 (1.17.0): 收图落草稿 / 列待记 / 记好收档 / 上传令牌。

草稿不进 entries (账行必须客户端生成 —— 见 models.Receipt 头注), 令牌
是快捷指令那头的鉴权 (没 cookie, 头里带过来)。令牌比对走
hmac.compare_digest (防时序侧信道, 家庭口径下属于顺手做对)。"""
import hmac
import secrets
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Receipt, ReceiptToken


def _now() -> datetime:
    """统一时区口径 (与 sync 一致: 存 UTC, 出接口时带 tz)。"""
    return datetime.now(timezone.utc)


def find_receipt_by_md5(bk: Session, user: str, md5: str) -> Receipt | None:
    """同一张图 (md5 相同) 之前已收过: 返回旧草稿 (手抖双击两下只落一张)。"""
    return bk.scalar(select(Receipt).where(Receipt.user == user,
                                           Receipt.md5 == md5))


def create_receipt(bk: Session, user: str, image: str, md5: str,
                   amount: float, merchant: str, ocr_text: str) -> Receipt:
    """落一张草稿 (草稿不删行: 记好的收档成 done, 图供回看)。"""
    row = Receipt(user=user, created_at=_now(), image=image, md5=md5,
                  amount=amount, merchant=merchant[:60], ocr_text=ocr_text[:4000])
    bk.add(row)
    bk.commit()
    return row


def get_receipt(bk: Session, receipt_id: int) -> Receipt | None:
    """按 id 取草稿 (看图/收档用)。"""
    return bk.get(Receipt, receipt_id)


def list_pending(bk: Session, user: str) -> list[Receipt]:
    """待记草稿 (新的在前; done 的不列)。"""
    rows = bk.scalars(select(Receipt).where(Receipt.user == user)).all()
    return sorted((r for r in rows if r.status == "pending"),
                  key=lambda r: r.created_at, reverse=True)


def mark_done(bk: Session, receipt_id: int) -> bool:
    """草稿收档 (记一笔保存后调); 没这张草稿返回 False (404 用)。"""
    row = bk.get(Receipt, receipt_id)
    if row is None or row.status == "done":
        return row is not None
    row.status = "done"
    bk.commit()
    return True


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
