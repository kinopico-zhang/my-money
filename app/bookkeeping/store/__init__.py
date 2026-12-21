"""记账应用的数据层门面: 库表 + 引擎 + 同步合并 (全部自持, 不依赖主应用)。

旧 store.py (235 行) 按域拆成包: models / engine / sync / categories;
调用方一律 `from app.bookkeeping import store` 后按属性取用, 拆分后
不变 (结构化重构)。同步合并的 LWW 规则见 sync.py。"""
from .categories import category_tree, seed_default_categories
from .engine import (
    DEFAULT_DB_URL,
    create_all,
    dispose_engine,
    engine,
    get_db,
    init_engine,
    migrate_columns,
    session_factory,
)
from .models import Category, Entry, EntryBase, Receipt, ReceiptToken, Recurring
from .receipts import (category_names, create_entry_from_receipt,
                       create_receipt, delete_receipt, entry_for_receipt,
                       find_receipt_by_md5, get_receipt, list_pending,
                       mark_done, final_category, learned_category,
                       meal_detail, record_submission)
from .tokens import reset_token, token_for, user_for_token
from .recurring import (RecurringIn, RecurringOut, create_rule, delete_rule,
                        list_rules, materialize)
from .search import search_entries
from .sync import MAX_SYNC_UPLOAD, sync_entries

__all__ = [
    "DEFAULT_DB_URL",
    "MAX_SYNC_UPLOAD",
    "Category",
    "Entry",
    "EntryBase",
    "Receipt",
    "ReceiptToken",
    "Recurring",
    "category_names",
    "create_entry_from_receipt",
    "create_receipt",
    "delete_receipt",
    "entry_for_receipt",
    "find_receipt_by_md5",
    "get_receipt",
    "list_pending",
    "mark_done",
    "final_category",
    "learned_category",
    "meal_detail",
    "record_submission",
    "reset_token",
    "token_for",
    "user_for_token",
    "RecurringIn",
    "RecurringOut",
    "category_tree",
    "create_all",
    "create_rule",
    "delete_rule",
    "dispose_engine",
    "engine",
    "get_db",
    "init_engine",
    "list_rules",
    "materialize",
    "migrate_columns",
    "seed_default_categories",
    "search_entries",
    "session_factory",
    "sync_entries",
]
