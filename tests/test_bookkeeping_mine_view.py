"""我的视图 (2.0 批次 4c, renderSettingsView 收编成挖财我的页): 暗色用户横幅
(账号名 (/api/me) + 陪伴N天 + 头像首字圆) + 快捷行四格 (明细/导入/导出/周期账)
+ 列表 (类别管理/标签管理/月预算/更新日志/版本/退出登录)。导入导出 = CSV 本地
往返 (数据主权不落服务器新接口); 更新日志视图的钉在 test_bookkeeping_changelog,
账号/登出/版本拉取的接线在 test_bookkeeping_subpages (别重复钉)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_mine_view_banner_and_quick_actions():
    """横幅: 陪伴天数 = 账本最早一笔 (含已删 — 迁库/重录也算起点) 到今天, 当天
    起算 1, 没账给「开始记第一笔账吧」; 头像 = 账号名首字大写。快捷行四格:
    明细/周期账推层, 导出即落文件, 导入走藏着的 file 框; 月预算写 bk-budget-v1
    (封面预算条读它), 改完即重铺封面。"""
    js = _static("bookkeeping-settings.js")
    css = _static("css/bookkeeping-panes.css")
    assert "async function renderSettingsView(target)" in js
    # 陪伴天数: 最早一笔起算 (含已删), 当天起算 1
    since_pin = "for (const e of entries) if (e.date && (!since || e.date < since)) since = e.date;"
    days_pin = ("Math.max(1, Math.floor((Date.now() - new Date(since + \"T00:00:00\")"
                ".getTime()) / 86400000) + 1)")
    assert since_pin in js and days_pin in js
    assert 'id="me-days">${days ? `陪伴${days}天` : "开始记第一笔账吧"}</span>' in js
    # 横幅 + 头像首字圆
    assert '<div class="mn-banner">' in js and '<div class="mn-me"><b id="me-name">…</b>' in js \
        and '<i class="mn-avatar" id="me-avatar">…</i>' in js \
        and "me.name.slice(0, 1).toUpperCase()" in js
    # 快捷行四格: 明细/导入/导出/周期账
    for pin in ('data-q="ledger"', 'data-q="import"', 'data-q="export"', 'data-q="cyc"'):
        assert pin in js, f"快捷行缺 {pin}"
    assert '<span>明细</span>' in js and '<span>导入</span>' in js \
        and '<span>导出</span>' in js and '<span>周期账</span>' in js
    # 接线: 明细/周期账推层, 导出即落, 导入点藏着的 file 框
    assert 'if (btn.dataset.q === "ledger") pushView("ledger");' in js \
        and 'else if (btn.dataset.q === "cyc") pushView("cyc");' in js \
        and 'else if (btn.dataset.q === "export") say(`已导出 ${mnExportCsv()} 笔账目`);' in js \
        and 'target.querySelector("#mn-file").click();' in js
    # 月预算: 写 bk-budget-v1, 清空即摘, 改完重铺封面
    assert 'localStorage.getItem("bk-budget-v1")' in js \
        and 'localStorage.setItem("bk-budget-v1", String(v));' in js \
        and 'localStorage.removeItem("bk-budget-v1");' in js
    # CSS: 横幅/头像/快捷行/预算输入框
    for pin in (".mn-banner", ".mn-me", ".mn-avatar", ".mn-quick",
                ".mn-io-note", ".mn-budget"):
        assert pin in css, f"css 缺 {pin}"
    # 防回魂: 1.15.0 设置列表的推送/手册类行随挖财我的页退役 (推送能力本就没有)
    for gone in ("每日提醒", "本位币", "用户手册", "mn-cfg"):
        assert gone not in js, f"旧设置行 {gone} 回魂了"


def test_mine_csv_round_trip():
    """CSV 往返: 导出 = 全量未删账 (BOM 让 Excel 认中文 + CRLF + RFC4180 引号
    规则, 标签并 | ), 文件名 记账导出-YYYYMMDD.csv; 导入 = 迷你解析器 (BOM/
    引号/双写引号/CRLF) + 按表头名认列 (日期/金额缺列拒收不瞎猜), 落账走记一笔
    同款路 (uuid + dirty + persist + 同步); 大批量 dirty 不走展开 (arg 上限)。"""
    js = _static("bookkeeping-settings.js")
    assert 'const MN_CSV_HEAD = ["日期", "时间", "金额", "类型", "类别", "备注", "标签", "记录人"];' in js
    # RFC4180: 含逗号/引号/换行的字段包引号, 引号双写
    assert "function mnCsvLine(vals)" in js \
        and '/[",\\r\\n]/.test(s) ? `"${s.replaceAll(\'"\', \'""\')}"` : s' in js
    # 解析器: BOM 剥掉, 引号态, CRLF 并一断, 空行跳过
    assert "function mnParseCsv(text)" in js \
        and 'text.replace(/^\\uFEFF/, "");' in js \
        and 'if (t[i + 1] === \'"\') { cell += \'"\'; i++; }' in js \
        and 'if (c === "\\r" && t[i + 1] === "\\n") i++;' in js \
        and "if (row.some(x => x !== \"\")) rows.push(row);" in js
    # 导出: 全量未删 (deleted 跳过), 标签并 |, BOM + CRLF, 文件名带日期
    assert "function mnExportCsv()" in js and "if (e.deleted) continue;" in js \
        and '(e.tags || []).join("|"), creatorName(e)]));' in js \
        and 'new Blob(["\\uFEFF" + lines.join("\\r\\n")], { type: "text/csv" })' in js \
        and "a.download = `记账导出-${todayStr().replaceAll(\"-\", \"\")}.csv`;" in js
    # 导入: 表头认列 (indexOf), 日期/金额缺列拒收; 日期格式 + 正金额闸;
    # 类型含「收」= 收入; 标签拆 | ; 落账 = uuid + dirty + persist + 同步
    assert "function mnImportCsv(text)" in js \
        and "for (const name of MN_CSV_HEAD) ci[name] = head.indexOf(name);" in js \
        and 'if (ci["日期"] < 0 || ci["金额"] < 0) return 0;' in js \
        and 'if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(date) || !(amount > 0)) continue;' in js \
        and 'kind: cell(r, "类型").includes("收") ? "income" : "expense",' in js \
        and 'tags: cell(r, "标签").split("|").filter(Boolean),' in js \
        and "id: uuid(), date, time: cell(r, \"时间\")," in js \
        and "amount: Math.round(amount * 100) / 100," in js \
        and 'for (const e of entries.slice(-n)) dirty.add(e.id);' in js \
        and "persist(); render(); scheduleSync();" in js
    # 导入结果报数: 成功报笔数, 拒收给表头提示
    assert 'say(n ? `已导入 ${n} 笔账目` : "没有可导入的账目 (表头需含 日期/金额 列)");' in js
