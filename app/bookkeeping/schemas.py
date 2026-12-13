"""记账应用的接口模型 (与主应用的 schemas 分开, 各管各的)。"""
import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class _EntryCore(BaseModel):
    """记账上传模型的公共体 (EntryIn / 周期账 RecurringIn 共用): 金额恒正、
    收支方向、类别/标签/备注 — 标签同一副清洗 (去空白/井号, 去重截断)。"""

    amount: float = Field(gt=0, le=1e9)                 # 元 (恒正, 收支看 kind)
    kind: Literal["expense", "income"]
    category: str = Field(default="", max_length=20)
    tags: list[str] = Field(default_factory=list)       # 标签 (≤5 个)
    note: str = Field(default="", max_length=200)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        """标签清洗: 去空白/井号, 去重去空, 超出的截断 (家庭标签, 宽松)。"""
        out: list[str] = []
        for tag in value:
            tag = tag.strip().lstrip("#").strip()[:12]
            if tag and tag not in out:
                out.append(tag)
        return out[:5]


class EntryIn(_EntryCore):
    """客户端上传的一笔账 (id 由客户端生成, 离线可建)。

    不带记账人字段: 服务端按会话落 created_by / updated_by,
    谁同步的这版就记谁 (每一笔都记是谁记的)。"""

    id: str = Field(min_length=8, max_length=64)
    receipt_id: int = Field(default=0, ge=0)   # 出自截图记账 (0 = 手记)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")    # 记账日期
    time: str = Field(default="",
                      pattern=r"^$|^([01][0-9]|2[0-3]):[0-5][0-9]$")   # 时刻
    deleted: bool = False
    updated_at: datetime                                # 客户端版本时间 (LWW)


class _EntryOutCore(BaseModel):
    """记账下发模型的公共体 (EntryOut / RecurringOut 共用)。"""

    amount: float
    kind: Literal["expense", "income"]
    category: str
    tags: list[str] = Field(default_factory=list)
    note: str


class EntryOut(_EntryOutCore):
    """下发给客户端的账目 (记账人已解析成名称)。"""

    id: str
    receipt_id: int = 0            # 出自截图记账 (编辑层显原图; 0 = 手记)
    date: str
    time: str = ""
    deleted: bool
    updated_at: datetime
    created_by_name: str
    updated_by_name: str


class ReceiptOut(BaseModel):
    """草稿行 (页内列表): 金额 0 = 没认出来待人工。"""

    id: int
    created_at: datetime
    amount: float
    merchant: str
    goods: str = ""                  # 买的东西 (备注预填用它; 空 = 店铺兜底)
    image_url: str


class TokenOut(BaseModel):
    """上传令牌 (设置页生成给快捷指令贴)。"""

    token: str


class SyncRequest(BaseModel):
    """同步请求: 上行本地条目 + 上次同步游标 (空 = 全量拉)。"""

    last_sync: datetime | None = None
    entries: list[EntryIn] = Field(default_factory=list, max_length=1000)


class SearchResponse(BaseModel):
    """搜索结果: 与同步下行同形的行 (搜索页按远端口径渲染)。"""

    entries: list[EntryOut]


class SyncResponse(BaseModel):
    """同步应答: 该下发的条目 + 服务端本次时间 (下次同步的游标)。"""

    server_now: datetime
    entries: list[EntryOut]


class CategoryGroup(BaseModel):
    """一个大类: 名字 + 子类列表 (弹层两级胶囊)。"""

    name: str
    children: list[str]


class TagSeed(BaseModel):
    """一个历史标签: 名字 + 创建日期 (挖财迁来的种子, 按创建时间新→旧)。"""

    name: str
    created: str = ""


class CategoryTree(BaseModel):
    """类别树 + 标签种子 (选层数据): 支出/收入各自的大类列表按种子的
    sort 保序; tags 是挖财迁来的历史标签 (静态种子, 客户端与账本用过的合并);
    colors 是自选图标色 (设置页「类别管理」挑的): 全名 → #rrggbb;
    icons 是自选图标 (新建弹框挑的): 全名 → slug。"""

    expense: list[CategoryGroup]
    income: list[CategoryGroup]
    colors: dict[str, str] = Field(default_factory=dict)
    icons: dict[str, str] = Field(default_factory=dict)
    tags: list[TagSeed] = Field(default_factory=list)


class _CategoryTarget(BaseModel):
    """类别管理的三个写口共用的定位: 收支树 + 大类 (空 = 大类自己) + 名字。"""

    kind: Literal["expense", "income"]
    parent: str = Field(default="", max_length=20)
    name: str = Field(min_length=1, max_length=20)


def _check_hex_color(value: str) -> str:
    """自选色只收 #rrggbb (或空 = 撤掉自选), 别的形状一律拒 (挑色/新建两口共用)。"""
    if value and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError("颜色要 #rrggbb 形状")
    return value


class CategoryColorIn(_CategoryTarget):
    """给一个类别挑图标色 (空串 = 恢复方向色兜底)。"""

    color: str = ""

    @field_validator("color")
    @classmethod
    def check_color(cls, value: str) -> str:
        """自选色只收 #rrggbb (或空 = 撤掉自选), 别的形状一律拒。"""
        return _check_hex_color(value)


class CategoryAddIn(BaseModel):
    """加一个类别: parent 空 = 新建大类; 名字不带 / (组合名是路径分隔)。
    1.7.0 起新建弹框连图标和颜色一起挑好: icon 是 slug (空 = 按名字映射),
    color 是 #rrggbb (空 = 方向色)。"""

    kind: Literal["expense", "income"]
    parent: str = Field(default="", max_length=20)
    name: str = Field(min_length=1, max_length=10)
    icon: str = ""
    color: str = ""

    @field_validator("icon")
    @classmethod
    def check_icon(cls, value: str) -> str:
        """自选图标只收 slug 形状 (小写字母/数字/连字符), 空串 = 按名字映射;
        slug 集合在前端图标库里, 这里只把形状, 不认集。"""
        if value and not re.fullmatch(r"[a-z0-9-]{1,40}", value):
            raise ValueError("图标名只收小写字母数字和连字符")
        return value

    @field_validator("color")
    @classmethod
    def check_color(cls, value: str) -> str:
        """同挑色口那副形状守卫。"""
        return _check_hex_color(value)


class CategoryUpdateIn(CategoryAddIn):
    """改一个类别 (1.9.0 小类 / 1.10.0 大类): 名字/图标/颜色一起;
    new_name 与 name 相同 = 只改图标颜色。改名由接口迁账上的组合名
    (含墓碑; 大类是整组迁)。"""

    new_name: str = Field(min_length=1, max_length=10)


class CategoryDeleteIn(_CategoryTarget):
    """删一个类别 (在用/挂着小类会被拒)。"""
