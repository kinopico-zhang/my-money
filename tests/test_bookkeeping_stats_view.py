"""报表页测试 (renderStatsView, 2.0 批次 4a 推倒重写): 旧机器 (五档范围弹层/
筛选树/圆环引标/自创下钻, 1.15.0 三家分文件的钉) 全部退役, 本文件按挖财
v13.1.6 同构新版面重立 — 头部长条 (chips/选择器/筛选钮/维度 tab) + 段纵叠
(构成按维度而异) + 排行折叠 + 直落账单 + 游标 + 分享。图表几何专钉在
test_bookkeeping_stats_charts.py, 粒度菜单/日历选日在 gran_menu, 筛选面板在
stats_filter。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_stats_view_head_and_scope():
    """头部: chips [全部|年|月|更多] + 选择器行 (全部 = 起止双日期钮, 其余 =
    ‹ 段 › 步进, 只往过去) + 右缘高级筛选钮 (角标 = 活筛选项数) + 维度 tab
    4 枚; 口径/维度落盘 bk-report-v3 (图表形态九轮随切换方块退役); 头部机器
    是共用件 (明细层同一副)。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    assert "function renderStatsView(target)" in js
    assert "for (const e of entries)" in js and "e.deleted" in js \
        and "curMonth()" in js and "catIcon(" in js and "creatorName" in js   # 全局账本 + 行上记的人
    # 骨架: 头长条 (rp-head) 三行 + 段落容器 (rp-body) — 长条随页滚不钉顶
    assert '<div class="rp-head">' in js and '<div class="rp-body"></div>' in js
    for pin in ('data-mode="all">全部', 'data-mode="year">年',
                'data-mode="month">月', 'data-mode="gran">更多'):
        assert pin in js, f"chips 缺 {pin}"
    assert '<div class="rp-bar">' in js and '<div class="lg-chips rp-chips"' in js
    assert '<div class="rp-sel"><div class="rp-sel-in"></div>' in js \
        and 'class="rp-flt" aria-label="高级筛选"' in js \
        and '<i class="rp-flt-n" hidden></i>' in js
    assert 'const RP_TABS = [["trend", "趋势"], ["top", "大类"], ["sub", "小类"], ["tag", "标签"]];' in js
    assert 'class="rp-tabs" role="tablist"' in js
    # 口径落盘: 模式/粒度/步数/起止/维度 (v3); 各段图表形态九轮随切换方块
    # 全退役 (用户令「不需要曲线图和柱状图切换」) — 趋势恒柱状, 老键存过的
    # 形态字段读进来也不吃
    assert 'const saved = loadLS("bk-report-v3", null) || {};' in js \
        and 'const save = () => saveLS("bk-report-v3", st);' in js
    # 选择器行 = 共用件 repSelHtml/repSelSync (全部 = 双日期钮, 其余 = 步进)
    assert "function repSelHtml(st)" in js and "function repSelSync(selIn, st)" in js
    assert 'class="rp-dates"' in js and 'data-end="from"' in js and 'data-end="to"' in js
    assert 'step.querySelector(".rp-next").disabled = st.shift <= 0;' in js
    assert "function bindRepChips(" in js and "function repChipsSync(" in js \
        and "function repFltBadge(" in js
    # refresh: chips/选择器/角标/tab 亮态 + 段落重铺 (滚位可选保); 重铺本体
    # 走 body 局部 (十一轮切换动效摘挂类, 动效钉在 stats_anim)
    assert "repChipsSync(q(\".rp-chips\"), st);" in js \
        and "repSelSync(q(\".rp-sel-in\"), st);" in js \
        and "body.innerHTML = bodyHtml();" in js
    assert "bindRepChips(pane, q(\".rp-chips\"), st," in js \
        and "bindRepSel(pane, q(\".rp-sel\"), st," in js
    # 顶部长条随页滚 (钉顶的列布局/大标题退役; 内容上沿钉 --content-top 的
    # 组钉在 subpages)
    assert 'class="pane-title">报表' not in js
    for gone in ("gran-view", "gran-btn", "boardCards", "m-btn", "rg-seg", "rs-nav",
                 "flt-seg", "flt-pager", "stats-tools", "flt-btn", "out-donut",
                 "by-cat", "income-card", "dr-rows", "cat-subs", "cat-entries",
                 "dn-arc", "dn-lead", "STATS_RING_COLORS", "openCatSubs",
                 "matchFilters", "STATS_WIN", "renderWho"):
        assert gone not in js, f"旧机器 {gone} 回魂了"
    for gone in (".gran-view", ".gran-btn", ".gran-menu", ".rg-seg", ".rs-nav",
                 ".flt-seg", ".flt-pager", ".stats-tools", ".flt-btn", ".dn-",
                 ".ft-chk", ".ft-row", ".dr-sum", ".rc-grid", ".rc-track",
                 ".rc-month-bg", ".cat-row"):
        assert gone not in css, f"旧版面 {gone} 回魂了"


def test_stats_view_sections_and_actions():
    """段纵叠: 构成按维度而异 (趋势 = 支/收/结余趋势; 大类/小类/标签 = 支/收
    — 结余段八轮退役, 大类·小类流向段十二轮退役, 逐月流向推入页九轮随入口
    钮退役); 段卡 = 段头两行 + 方块钮 + 图 + 排行 (默认 3 行 + 点击展开/收起,
    列对齐 = 金额后格子定宽右齐; 趋势日行行名 = 日号徽记 + 完整日期, 结余日行
    收/支落第二行); 方块钮九轮起全站只剩分享 (图表切换退役, 趋势恒柱状);
    维度排行行 → 直落类别账单 (动作面板七轮退役, 账单页底栏十三轮退役),
    趋势日行 → 当日账单, 月桶行 → 整月账单 (九轮);
    游标点按落最近数据点; 分享面板带隐藏金额开关 (海报金额全遮 ***)。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    assert 'const RP_SECS = {' in js
    rp_secs = [
        ('trend: [{ k: "expense", t: "支出趋势" }, { k: "income", t: "收入趋势" }, '
         '{ k: "balance", t: "结余趋势" }]'),
        ('top: [{ k: "expense", t: "大类支出" }, { k: "income", t: "大类收入" }]'),
        ('sub: [{ k: "expense", t: "小类支出" }, { k: "income", t: "小类收入" }]'),
        ('tag: [{ k: "expense", t: "标签支出" }, { k: "income", t: "标签收入" }]'),
    ]
    for pin in rp_secs:
        assert pin in js, f"RP_SECS 缺 {pin.split(':', maxsplit=1)[0]} 段"
    # 流向段退役 (十二轮, 2026-10-23 用户令「大类流向和小类流向面板都去掉」):
    # 段构成/段机器/箱画师全拆净, 非趋势维度统只剩支/收两段
    for gone in ('{ k: "flow"', '"flow"', "flowBoxSvg", 'class="rp-flows"',
                 "renderFlowMonthView", '"flow-month"', "window.FM",
                 'data-act="flowmon"', 'class="rp-fbtn"'):
        assert gone not in js, f"流向机器 {gone} 回魂了"
    # 段卡: 段头两行 (题 + 副题) + 方块钮 + 图 + 排行 (包在 .rp-ranks 里)
    assert '<section class="rp-sec" data-sk="${sec.k}">' in js \
        and '<div class="rp-sh"><div class="rp-t"><b>${sec.t}</b>' in js \
        and '<span class="rp-sub">${sub}</span>' in js \
        and '<div class="rp-sq">${squares}</div>' in js
    assert 'class="rp-chart" data-sk="${sec.k}"' in js \
        and '<div class="rp-tip" hidden></div>' in js
    assert 'ranks = `<div class="rp-ranks">${ranksHtml(rows, secOpen[sec.k])}</div>`;' in js
    # 趋势段头文案: 支/收报笔数与总额, 结余无笔数; 结余日行收/支拆两格 (rk-m.w)
    assert "总结余${v(\"balance\") < 0 ? \"-\" : \"\"}" in js \
        and '? { inc: b.inc, exp: b.exp } : { tail: `${b.n}笔` }) };' in js
    # 排行折叠: 默认 3 行, >3 行才有折叠器, 展开器就地重铺这一段
    assert "function ranksHtml(rows, open)" in js \
        and "const shown = open ? rows : rows.slice(0, 3);" in js
    assert 'rows.length > 3' in js and 'open ? "点击收起" : "点击展开"' in js
    assert 'const xp = e.target.closest("button.rp-xp");' in js \
        and "secOpen[sec.dataset.sk] = !secOpen[sec.dataset.sk];" in js \
        and 'const box = sec.querySelector(".rp-ranks");' in js
    # 维度排行行 → 直落类别账单 (七轮, 用户令「点击一个类型, 就直接展开账单
    # 明细」): 动作面板退役; 类别趋势页十三轮随类别账单底栏退役失去入口 —
    # 页面本体留守 (品名胶囊/月步进机器照旧, window.CT 只剩本页自存)
    assert 'st.dim === "tag" ? { tag: name, cat: null } : { cat: name, tag: null };' in js \
        and 'window.CB = { ...handoff, kind: sd.kind,' in js \
        and 'pushView("cat-bill");' in js
    assert 'window.CT = { ...ct, mon };' in js
    # 底栏十三轮退役 (用户令「进入明细, 底栏都去掉, 什么回收站, 趋势,
    # 记一笔」): 回收站/记一笔两钮当日账单与搜索层底栏还挂着 (ownBarHtml
    # 共用件保留), 趋势钮是类别账单独有的 — 钉它 + 图标不回魂
    for gone in ('pushView("cat-trend")', "RP_ICON_CHART"):
        assert gone not in js, f"类别账单底栏 {gone} 回魂了"
    # 报表侧「明细」方块七轮全退役 (ledger 入口只剩我的页快捷行); 动作面板
    # 本体留着 — 搜索/明细层还在用
    assert "function openActSheet(pane, title, actions, onPick)" in js
    for gone in ('data-act="detail"', "RP_ICON_LIST", "LG_HANDOFF"):
        assert gone not in js, f"报表侧明细方块 {gone} 回魂了"
    # 类别账单副题: 区间·笔数·总额 — 标签 (支出/收入) 已表意, 求和取绝对值不叠负号
    assert '`${kindLabel(cb.kind)}${lgAmt(Math.abs(out.reduce(' in js
    # 趋势日/月行 → 账单页 (九轮: 月桶行点得进 — 全部档跨月下钻整月,
    # 日行照旧当日口径, day-bill 按 DB.month/DB.date 分面)
    assert ('window.DB = sd.monthly ? { month: row.dataset.rk } : { date: row.dataset.rk };'
            in js) and 'pushView("day-bill");' in js
    # 图表方块 (九轮: 切换方块退役, 全站只剩分享一枚 — 折线只活在明细层
    # 迷你图); 列对齐 — 金额后格子 CSS 定宽右齐, 结余行收/支拆两格
    assert 'data-act="chart"' not in js and "RP_ICON_LINE" not in js \
        and "RP_ICON_BAR" not in js
    assert 'chart: { type: "bar", buckets: bm, kind: sec.k }' in js \
        and 'trendSvg(bm, ct.kind, "bar")' in js
    assert '<span class="rk-m w">收 ${lgAmt(r.inc)}</span>' in js \
        and '<span class="rk-m w">支 ${lgAmt(r.exp)}</span>' in js
    assert ".push-pane .rk-m { flex: none; width: 48px; text-align: right;" in css \
        and ".push-pane .rk-m.w { width: 84px; }" in css \
        and ".push-pane .rk-p { flex: none; width: 48px; text-align: right;" in css
    assert "function openShareSheet(pane, posterFn)" in js \
        and '<div class="rp-share-tg"><span>隐藏金额</span>' in js \
        and 'class="rp-sw" ' in js
    assert 'data-a="save">保存图片' in js and 'data-a="share">分享' in js
    assert "navigator.canShare({ files: [file] })" in js \
        and "a.download = `报表-${curMonth()}.png`;" in js
    # 海报口径: 隐藏金额时副题/尾注的金额全遮 *** (mm 助手), 结余日行尾注带收支拆分也遮
    assert "function reportPoster(hideAmt)" in js \
        and 'const mm = v => hideAmt ? "***" : lgAmt(v);' in js \
        and 'rows: hideAmt' in js
    # 游标: 点按落最近数据点 (拖拽不跟手), 浮标两行 (日期 + 数值)
    assert "function bindScrub(container, buckets, kind)" in js \
        and "let best = 0, bd = 1e9;" in js and "scrub.setAttribute(\"opacity\", \"1\");" in js \
        and "tip.innerHTML = `<i>${esc(b.full)}</i><b>" in js
    # 八轮 (2026-10-22): 标签结余段退役 (用户令「标签结余panel删掉吧」) —
    # 标签维度只剩支/收两段, 标签净额行机器整个拆净; 标签维度只排真标签
    # (六轮用户令「标签支出不显示无标签」) 的口径不受影响 — 无标签伪行与
    # 空标签特判仍不得回魂, 明细层自己的标签分组不受影响 (钉在 ledger 测试)
    assert '{ k: "balance", t: "标签结余" }' not in js and "function tagNets" not in js
    assert 'add("无标签", e);' not in js and 'tag === ""' not in js \
        and '{ tag: name, cat: null }' in js
    # 八轮: 趋势日行行名 = 日号徽记 + 完整日期 (挖财日排行 20|2026年10月20日|
    # 5.00|2笔; 之前只挂了图表 x 轴的日号裸数字 — 用户问「为啥第一列都是数字」);
    # 月桶 (全部档跨月) 无日号只挂「2026年10月」; 类别趋势页日行同款;
    # 结余日行收/支落第二行 (挖财结余日行本就是两行行高)
    assert '<b class="rk-d">${esc(r.day)}</b> ' in js \
        and 'name: b.full, day: monthly ? null : b.label, amt: val, key: b.key,' in js \
        and 'name: x.full, day: x.label, amt: bucketVal(x, ct.kind), key: x.key,' in js
    assert '<span class="rk-w2"><span class="rk-m w">收 ${lgAmt(r.inc)}</span>' in js \
        and '<span class="rk-m w">支 ${lgAmt(r.exp)}</span>' in js
    assert ".push-pane .rk-d { font-weight: 600; margin-right: 5px; }" in css \
        and ".push-pane .rk-w2 { flex: 1 1 100%; display: flex; justify-content: flex-end;" in css
    assert ".push-pane .rp-rank { display: flex; flex-wrap: wrap; align-items: baseline;" in css
    # 九轮两块 (当日账单整月面 + 选择类别页折叠/全家跟亮) 拆到
    # test_bookkeeping_stats_drilldown.py (stats_view 顶满 200 行帽, 家规
    # 拆新文件, 别往顶上摞)
    # CSS: 段卡白卡平贴 (挖财口径不加边不投影), 排行行/方块钮/展开器/tab 橘杠
    assert ".push-pane .rp-sec {" in css and ".push-pane .rp-sh {" in css \
        and ".push-pane .rp-sq button {" in css and ".push-pane .rp-rank {" in css \
        and ".push-pane .rk-nm {" in css and ".push-pane .rp-xp {" in css
    sec = css.split(".push-pane .rp-sec {")[1].split("}")[0]
    assert "background: var(--surface);" in sec and "border-radius: 14px;" in sec \
        and "border" not in sec.replace("border-radius", "").replace("border-bottom", "")
    assert ".push-pane .rp-tabs button.on::after {" in css \
        and ".push-pane .rp-flt-n {" in css and ".push-pane .rp-share-tg {" in css \
        and ".push-pane .rp-sw.on i { transform: translateX(18px); }" in css
    # 层内弹框抬栈 (弹框开着 z65 → 75 压过 tab 栏 69): 开/关成对
    assert 'classList.add("over")' in js and 'classList.remove("over")' in js \
        and "#push-stack.over { z-index: 75; }" in css
