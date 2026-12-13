"""记账库表 (data/bookkeeping.db, 独立文件): 一笔账 + 类别树。

一笔账的 id 由客户端生成 (crypto.randomUUID), 上行按 id 幂等 —— 新建/
修改同一协议; 删除是墓碑 (deleted=True), 不真删行 (离线删除也要能同步
给别人); 记账人不由客户端声称: 服务端按会话落 created_by / updated_by
(uuid)。其余同步语义见 sync.py。"""
from datetime import datetime
from typing import Literal

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class EntryBase(DeclarativeBase):
    """记账库基类 (data/bookkeeping.db, 独立文件)。"""


class Entry(EntryBase):
    """一笔账: id 由客户端生成 (离线可建), 同步上来按 id 幂等合并。

    created_by / updated_by 是账号 uuid (记账人: 每一笔都记是谁记的,
    展示时由账号库解析成名称); updated_at 是客户端版本时间 (LWW 合并),
    synced_at 是服务端接收时间 (增量下发的游标)。

    deleted 是墓碑: 离线删除也要能同步给其他人, 不真删行。"""

    __tablename__ = "entries"

    id: Mapped[str] = mapped_column(primary_key=True)     # 客户端 uuid
    date: Mapped[str] = mapped_column(String)             # 记账日期 YYYY-MM-DD
    time: Mapped[str] = mapped_column(String, default="") # 时刻 HH:MM (可空)
    amount: Mapped[float]                                 # 元 (恒正, 收支看 kind)
    kind: Mapped[Literal["expense", "income"]] = mapped_column(String)
    category: Mapped[str] = mapped_column(String, default="")
    tags: Mapped[str] = mapped_column(String, default="") # 标签, 逗号连接 (≤5 个)
    note: Mapped[str] = mapped_column(String, default="")
    created_by: Mapped[str]                                # 记账人 (账号 uuid)
    created_at: Mapped[datetime]
    updated_by: Mapped[str]
    updated_at: Mapped[datetime]                          # 客户端版本时间
    synced_at: Mapped[datetime]                           # 服务端接收时间
    deleted: Mapped[bool] = mapped_column(default=False)
    receipt_id: Mapped[int] = mapped_column(default=0)    # 出自截图记账的行 (1.18.7: 账单里能看原图; 0 = 手记)


class Recurring(EntryBase):
    """周期账规则 (1.15.0): 记一笔时顺手立下的重复设定。

    只存「怎么重复」, 账本行不预生成 — 同步时由 store/recurring.materialize
    现落。anchor_date 是手工记的那笔首账 (只往后生成, 不回头补); next_date
    是待落的下一笔 (空 = 收摊); 入账日期随周期各表一个字段: weekly 用
    post_day 0-6 (周日=0), monthly/yearly 用 post_day 1-31 (短月自动收
    月底) + yearly 的 post_month 1-12; post_time 是入账时刻 (空 = 当天
    零点就算到点)。删除也是墓碑: 已落的账留着, 之后不再生成。"""

    __tablename__ = "recurring"

    id: Mapped[str] = mapped_column(primary_key=True)     # 服务端 uuid
    amount: Mapped[float]                                  # 元 (恒正, 收支看 kind)
    kind: Mapped[Literal["expense", "income"]] = mapped_column(String)
    category: Mapped[str] = mapped_column(String, default="")
    tags: Mapped[str] = mapped_column(String, default="")  # 逗号连接 (≤5)
    note: Mapped[str] = mapped_column(String, default="")
    cycle: Mapped[str] = mapped_column(String)             # daily/weekly/monthly/yearly
    post_day: Mapped[int] = mapped_column(default=0)       # weekly 周几 0-6 / 月·年 几号 1-31
    post_month: Mapped[int] = mapped_column(default=1)     # yearly 几月 1-12
    post_time: Mapped[str] = mapped_column(String, default="")   # 入账时刻 HH:MM (可空)
    start_date: Mapped[str] = mapped_column(String)        # 从哪天起 YYYY-MM-DD
    end_date: Mapped[str] = mapped_column(String, default="")    # 空 = 不限
    anchor_date: Mapped[str] = mapped_column(String)       # 首账日期 (手工那笔)
    next_date: Mapped[str] = mapped_column(String, default="")   # 待落下一笔 (空 = 收摊)
    created_by: Mapped[str]                                # 立规则的记账人 (uuid)
    created_at: Mapped[datetime]
    deleted: Mapped[bool] = mapped_column(default=False)   # 墓碑 (已落的账不撤)


class Category(EntryBase):
    """类别树 (大类 + 子类), 种子数据来自挖财账本导出 (default_categories)。

    条目 (entries.category) 不建外键, 存组合名: 大类 "餐饮" 或
    "大类/子类" ("餐饮/早餐") —— 自明、离线可造、旧平铺值兼容。"""

    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("kind", "parent", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, index=True)
    kind: Mapped[Literal["expense", "income"]] = mapped_column(String)
    parent: Mapped[str] = mapped_column(String, default="")   # "" = 大类
    sort: Mapped[int] = mapped_column(default=0)          # 同层展示顺序
    color: Mapped[str | None] = mapped_column(default=None)   # 图标自选色 #rrggbb (空 = 方向色)
    icon: Mapped[str | None] = mapped_column(default=None)    # 图标自选 slug (空 = 按名字映射)


class Receipt(EntryBase):
    """截图记账草稿 (1.17.0): 快捷指令「双击背面截图记账」传上来的支付图,
    本地 OCR 解析后待确认。

    只备草稿不入账 —— 账行必须客户端生成 (离线 LWW 架构, 见 Entry 头注):
    用户在 app 里看图 (金额/商户已预填进记一笔) 选类目入账, 那笔账走正常
    建账路; 记好后草稿收档 (status=done)。amount 0 / merchant 空 = 没认
    出来, 待人工填。md5 是图指纹: 手抖双击两下只落一张草稿。"""

    __tablename__ = "receipts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user: Mapped[str]                                     # 草稿主人 (账号 uuid)
    created_at: Mapped[datetime]                          # 收图时刻 (双击那拍)
    image: Mapped[str]                                    # 文件名 (data/receipts/ 下)
    md5: Mapped[str]                                      # 图指纹 (去重)
    amount: Mapped[float] = mapped_column(default=0.0)    # 认出的金额 (0 = 待人工)
    merchant: Mapped[str] = mapped_column(default="")     # 店铺/收款方 (空 = 待人工)
    goods: Mapped[str] = mapped_column(default="")        # 买的东西 (1.18.3: 备注用它, 空 = 店铺兜底)
    ai_raw: Mapped[str] = mapped_column(default="")      # AI 原始识别 (JSON, 1.18.4 学习闭环的对照面)
    submitted: Mapped[str] = mapped_column(default="")   # 用户最终提交 (JSON; 同商户修正史喂回 AI)
    ocr_text: Mapped[str] = mapped_column(default="")     # OCR 全文 (复核/排障)
    status: Mapped[str] = mapped_column(default="pending")   # pending / done


class ReceiptToken(EntryBase):
    """截图上传令牌 (1.17.0): 快捷指令没有会话 cookie, 在请求头里带这枚
    令牌调收图接口。设置页生成/换新 (泄露了换一枚, 旧的即废); 权限只有
    「交一张图成草稿」, 碰不了账。"""

    __tablename__ = "receipt_tokens"

    user: Mapped[str] = mapped_column(primary_key=True)   # 谁的令牌 (账号 uuid)
    token: Mapped[str]                                     # 令牌 (hex, 生成见 store)
    created_at: Mapped[datetime]
