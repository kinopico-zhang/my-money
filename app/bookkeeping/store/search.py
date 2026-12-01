"""服务器端搜索: 以库为准的账单查询 (搜索页远端口径, 1.16.0 起)。

字段口径与页面端同构 (全部/类别/标签/备注/金额, 大小写不敏感子串)。
搜索是「真相在服务器」的口子 —— 客户端本地副本可能滞后或有洞
(多设备/多页面各自同步互相覆盖), 搜库不搜内存; 断网时页面端回落
本地过滤 (离线优先照旧)。
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Entry

FIELDS = ("all", "cat", "tag", "note", "amt")


def _amt_forms(amount: float) -> str:
    """金额的两种字面 (与页面端同口径: 两位小数 | 原值)。"""
    return f"{amount:.2f}|{amount}"


def _row_tags(row: Entry) -> list[str]:
    return [t for t in (row.tags or "").split(",") if t]


def _match(row: Entry, needle: str, field: str) -> bool:
    """一行是否命中 (与页面端 seMatch 同语义, 大小写不敏感子串)。"""
    def has(text: str | None) -> bool:
        return text is not None and needle in text.lower()
    if field == "cat":
        return has(row.category)
    if field == "tag":
        return any(has(t) for t in _row_tags(row))
    if field == "note":
        return has(row.note)
    if field == "amt":
        return has(_amt_forms(row.amount))
    return (has(row.note) or has(row.category)
            or any(has(t) for t in _row_tags(row))
            or has(_amt_forms(row.amount)))


def search_entries(session: Session, needle: str, field: str,
                   date_from: str, date_to: str) -> list[Entry]:
    """按关键字搜账: 日期范围 (含两端) 内未删除的行, 按日期倒序。

    needle 应为小写 (页面端同样先 lower); field 见 FIELDS。"""
    rows = session.execute(
        select(Entry).where(Entry.deleted.is_(False),
                            Entry.date >= date_from, Entry.date <= date_to)
        .order_by(Entry.date.desc(), Entry.created_at)).scalars().all()
    return [r for r in rows if _match(r, needle, field)]
