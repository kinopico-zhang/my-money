"""明细推入层 (2.0 挖财批次 3 → 批次 4b 全量) 的钉子: 账目瀑布流从主页整体搬
进推入层 (数据半边还在 render.js — feedGroups/feedMonths 全局共享, render()
每趟发 bk-render, 开着的层跟着重铺); 懒加载窗口从双向收成单向 (从最新单元
起头只往下展开)。批次 4b 补齐挖财全量: 顶条与报表共用一副机器 (chips 四槽
+ 选择器 + 高级筛选), 三统计块恒三块, 迷你趋势图可收起, 「账单明细」节标带
分组/批量/排序 3 图标, 六种分组形态, 批量管理行首复选框 + 底栏删除(N)。
账单日历层的钉在 test_bookkeeping_bill_cal.py (200 行帽拆出)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_ledger_head_scope_and_shared_machinery():
    """顶条 = 报表同一副共用件: chips [全部|年|月|更多] (更多 = 季/周/日粒度
    菜单) + 选择器行 + 右缘高级筛选 (类别/标签/来源, 与报表共用 bk-filter-v1);
    口径/分组/排序/迷你图开合存 bk-ledger-v2, 脏档兜底; 报表「明细」方块经
    LG_HANDOFF 携口径进来顶掉当前口径。"""
    js = _static("bookkeeping-ledger.js")
    assert "function renderLedgerView(target)" in js
    for pin in ('data-mode="all">全部', 'data-mode="year">年',
                'data-mode="month">月', 'data-mode="gran">更多'):
        assert pin in js, f"chips 缺 {pin}"
    # 口径落盘 + 默认: 逐日分组/时间排序/迷你图开
    assert 'const saved = loadLS("bk-ledger-v2", null) || {};' in js \
        and 'const st = { mode: "all", gran: "day", shift: 0, from: "", to: "",' in js \
        and 'grp: "day", sort: "time", mini: true, ...saved };' in js
    # 脏档兜底: 模式/粒度/分组/排序各认各的白名单, 步数非负
    assert 'if (!["all", "year", "month", "gran"].includes(st.mode)) st.mode = "all";' in js \
        and 'if (!["quarter", "week", "day"].includes(st.gran)) st.gran = "day";' in js \
        and "if (!LG_GRP.some(g => g[0] === st.grp)) st.grp = \"day\";" in js \
        and 'if (st.sort !== "amount") st.sort = "time";' in js \
        and "st.shift = Math.max(0, Number(st.shift) || 0);" in js
    assert 'const save = () => saveLS("bk-ledger-v2", st);' in js
    # 报表「明细」方块携口径进来: 顶掉当前口径 (用完即清, 重进层不带)
    assert "if (window.LG_HANDOFF) {" in js \
        and "Object.assign(st, window.LG_HANDOFF);" in js \
        and "window.LG_HANDOFF = null;" in js
    # 骨架: 头 (chips 行 + 选择器行 + 筛选钮带角标) + 统计块 + 迷你图 + 节标 +
    # 列表 + 懒加载哨兵 + 空态 + 到底
    assert '<div class="lg-head">' in js \
        and '<div class="rp-bar"><div class="lg-chips" role="group" aria-label="统计口径">' in js \
        and '<div class="rp-sel"><div class="rp-sel-in"></div>' in js \
        and '<button type="button" class="rp-flt" aria-label="高级筛选">' in js \
        and '<div class="lg-stats"></div>' in js and '<div class="lg-mini"></div>' in js \
        and '<div class="lg-sec"></div>' in js and '<div class="lg-more"></div>' in js
    # 共用件接线 (头部机器在 stats.js): 口径列表 = repScopeList(st, 筛选)
    assert 'bindRepChips(pane, q(".lg-chips"), st, () => { save(); refresh(false); });' in js \
        and 'bindRepSel(pane, q(".rp-sel"), st, () => { save(); refresh(false); });' in js \
        and 'openFilterSheet(pane, { cats: true, tags: true }, () => refresh(true))' in js \
        and "list = repScopeList(st, bkFilterLoad());" in js
    # 1.15.0 旧头部机器退役: lg-prev/lg-next 步进钮 + bk-ledger-v1 档
    assert "bk-ledger-v1" not in js and "lg-prev" not in js and "lg-next" not in js


def test_ledger_stats_groups_and_windowing():
    """统计区恒三块 (结余/支出(N)/收入(M) — 笔数各数各的不合笔) + 迷你趋势图
    (= 支出折线, 44px 钮收起/展开) + 节标 (账单明细 + 分组/批量/排序 3 图标)
    + 六种分组 (平铺无组头/逐日跨月垫月卡/逐月/大类/小类/标签, 类别标签组按
    |净额| 降序) + 组内排序 (金额↓ ↔ 时间↓) + 懒加载单向窗口 (哨兵 root 钉层
    内滚动本体, 首屏没填满接着喂)。行机器 = entry-sheet 的 bindEntryList。"""
    js = _static("bookkeeping-ledger.js")
    css = _static("css/bookkeeping-panes.css")
    assert "const LG_CHUNK = 12;" in js \
        and 'const LG_GRP = [["flat", "平铺展示"], ["month", "逐月分组"], ["day", "逐日分组"],' in js \
        and '["top", "大类分组"], ["sub", "小类分组"], ["tag", "标签分组"]];' in js
    assert "function lgAmt(n)" in js \
        and "if (Math.abs(n) >= 1e6)" in js and "return n.toFixed(2);" in js
    assert "bindEntryList(listEl);" in js
    # 三统计块: 结余带正负色; 笔数分家计数 (支出只数支出, 收入只数收入)
    assert "<i>结余</i>" in js and "<i>支出(${nExp})</i>" in js \
        and "<i>收入(${nInc})</i>" in js \
        and 'if (e.kind === "income") { inc += e.amount; nInc++; }' in js \
        and "const bal = inc - exp;" in js
    # 迷你趋势图: 支出折线, 收起只重铺图区不动列表
    assert 'class="lg-mini-tg" aria-label="${st.mini ? "收起" : "展开"}趋势图"' in js \
        and 'trendSvg(bm, "expense", "line", { h: 112, pt: 14 })' in js \
        and "st.mini = !st.mini;" in js
    # 节标: 常态 = 账单明细 + 3 图标; 批量态 = [全选|批量管理|完成]
    assert '<b>账单明细</b><div class="lg-icons">' in js \
        and 'data-ic="grp" aria-label="分组统计方式"' in js \
        and 'data-ic="batch" aria-label="批量管理"' in js \
        and 'data-ic="sort" aria-label="组内排序"' in js \
        and 'class="db-all">全选</button>' in js and 'class="lg-sec-bt">批量管理</span>' in js \
        and 'class="db-done">完成</button>' in js
    # 组头: 名 | 净额 (正负色) | 收支拆分; 月汇总卡 = N月 + 年 + 收/结/支三值
    assert 'class="tot${net < 0 ? " e" : " i"}"' in js \
        and '<span class="sub">收 ${lgAmt(inc)} 支 ${lgAmt(exp)}</span>' in js \
        and '<b>${+mon.slice(5, 7)}月</b><span class="yr">${+mon.slice(0, 4)}</span>' in js
    assert ".push-pane .lg-mon .sums { margin-left: auto; display: flex; gap: 12px; }" in css
    # 日组: 头收·支恒两值 (零也报), 跨月垫月卡 (月档整层一个月不垫);
    # 日组模板单源在 render.js dayGroupHtml (主页流水同一副), 本层注入
    # 自己的行渲染函数 (批量/排序形态走 rowSet)
    assert "if (st.mode !== \"month\" && mon !== prevMon) {" in js \
        and "return dayGroupHtml(u.date, u.items, e => rowSet([e], false));" in js
    render = _static("bookkeeping-render.js")
    assert "${+m}/${+d} 周${wd}" in render \
        and "收${lgAmt(dayIn)} 支${lgAmt(dayOut)}" in render
    # 分组机器: 平铺行流无组头; 逐月键 = YYYY-MM; 大类取 / 前段; 小类全名;
    # 多标签笔在各标签各记一次, 无标签入「无标签」; 月组按时间新→旧, 其余按
    # |净额| 降序; 组内排序金额↓ ↔ 时间↓
    assert 'if (st.grp === "flat") {' in js \
        and "const sortItems = items => st.sort === \"amount\"" in js \
        and "Math.abs(b.amount) - Math.abs(a.amount)" in js \
        and 'add(e.date.slice(0, 7), e);' in js \
        and 'add(String(e.category || "其他").split("/")[0], e);' in js \
        and 'add(String(e.category || "其他"), e);' in js \
        and 'add("无标签", e);' in js \
        and 'groups.sort((a, b) => b.key.localeCompare(a.key));' in js \
        and "Math.abs(b.inc - b.exp) - Math.abs(a.inc - a.exp)" in js
    # 单向窗口: 顶上不来 (上补机器退役 — 主页侧的退役钉在 waterfall_feed)
    assert "if (drawn >= units.length) return;" in js \
        and "const end = Math.min(drawn + LG_CHUNK, units.length);" in js \
        and 'listEl.insertAdjacentHTML("beforeend", html.join(""));' in js \
        and "target.getBoundingClientRect().bottom + 900" in js \
        and '{ root: target, rootMargin: "900px" }' in js \
        and "drawn = 0;" in js and 'listEl.innerHTML = "";' in js \
        and 'q(".lg-empty").hidden = list.length > 0;' in js \
        and "到底了 · 最早记到" in js
    # 平铺态整列一张卡 (分批续在同一卡里无缝), 有组态各组一张
    assert 'listEl.classList.toggle("flat-list", st.grp === "flat");' in js \
        and ".push-pane .lg-list.flat-list" in css and ".push-pane .lg-grp {" in css
    # 分组面板 = 报表动作面板同一副 (六选一)
    assert 'openActSheet(pane, "分组统计方式", LG_GRP,' in js \
        and 'st.sort = st.sort === "time" ? "amount" : "time";' in js


def test_ledger_batch_live_and_own_bar():
    """批量管理: 节标变 [全选|批量管理|完成] + 行首复选框 (批量行 .db-row 不带
    .entry — 滑删/点改不绑), 全选翻已画出的行 (见即所选), 底栏变红删除(N) (没
    选 disabled), 删除走确认面板 + 回收站 + 落盘同步; bk-render 活刷新 (层拆了
    自己清登记); 层自带底栏 [日历|记一笔] — 日历钮推 bill-cal 挂 data-from=
    ledger (不吃主栏垫底), 记一笔钮开记一笔层。"""
    js = _static("bookkeeping-ledger.js")
    css = _static("css/bookkeeping-panes.css")
    # 批量行: flatRowHtml 换 .db-row + 复选框 (选中态图标就地翻, 不整层重铺)
    assert "flatRowHtml(e, withDate, true).replace('<div class=\"sw-body\">'," in js \
        and 'class="db-chk${picked.has(e.id) ? " on" : ""}" aria-label="选择"' in js \
        and "const chk = e.target.closest(\"button.db-chk\");" in js \
        and "chk.innerHTML = on ? RP_CHK : RP_CHK_OFF;" in js
    # 全选 = 翻已画出的行 (见即所选), 完成退出批量
    db_done = ('if (e.target.closest("button.db-done")) '
               '{ batch = false; picked.clear(); refresh(true); return; }')
    assert "const rows = [...listEl.querySelectorAll(\".db-row\")];" in js \
        and "rows.every(r => picked.has(r.dataset.id));" in js \
        and db_done in js \
        and "batch = true; picked.clear(); refresh(true);" in js
    # 底栏批量态: 红删除(N), 没选 disabled
    del_bar = ('`<button type="button" class="db-del" ${picked.size ? "" : "disabled"}>'
               '删除(${picked.size})</button>`')
    assert del_bar in js
    # 删除: 确认面板 → 回收站 (deleted) + 落盘 + render (本层跟着 bk-render 重铺)
    assert "confirmSheet(pane, `删除这 ${picked.size} 笔账目？`)" in js \
        and "it.deleted = true; it.updatedAt = new Date().toISOString(); dirty.add(id);" in js \
        and "render(); scheduleSync();" in js
    # bk-render 活刷新: 开着的层跟着重铺 (明细保滚位), 层拆了自己清登记
    assert 'document.addEventListener("bk-render"' in js \
        and "for (const live of [liveLedger, liveBillCal])" in js \
        and "if (!live.pane.isConnected) { live.cleanup(); continue; }" in js \
        and "liveLedger = {" in js and "cleanup: () => { liveLedger = null; }" in js
    # 底栏: [日历|记一笔] (几何贴 #tab-bar 让 own-bar 接手导航语义)
    assert 'data-act="cal">' in js and 'data-act="add">' in js \
        and 'if (btn.dataset.act === "cal") {' in js \
        and 'const bcPane = pushView("bill-cal");' in js \
        and 'bcPane.dataset.from = "ledger";' in js \
        and "openSheet(null);" in js
    lg_bar = css.split(".push-pane .lg-bar {")[1].split("}")[0]
    assert "position: absolute; left: 0; right: 0; bottom: 0; z-index: 3;" in lg_bar \
        and "padding: 5px 8px calc(env(safe-area-inset-bottom) + 5px);" in lg_bar
    assert ".push-pane .lg-bar button.add { color: var(--accent); }" in css
    assert ".push-pane .lg-bar .db-del" in css
    # 从自带底栏的层 (明细/搜索) 进的账单日历: 主栏正让位给那层的底栏,
    # 再垫 --tab-h 就空一截 (选择器放宽 [data-from] — 搜索层也能进)
    assert '.push-pane[data-view="bill-cal"][data-from] .pane-scroll {' in css
    # 归口与让位 (push.js 侧, 导航重排批): 明细层归报表 tab (报表「明细」
    # 方块的下钻层 — 首页的账单列表并进首页本体不再推层); 账单日历/搜索归
    # 首页 tab 的层级层 (右划/Esc 收), renderView 分发到 ledger.js 的两个
    # 渲染函数; own-bar 看栈里有没有自带底栏的层 (明细/类别账单/当日账单/
    # 选择页/搜索), 主 tab 栏整栏让位
    push = _static("bookkeeping-push.js")
    assert 'const OWN_BAR = { ledger: 1, "cat-bill": 1, "day-bill": 1, pick: 1,' in push \
        and 'bar.classList.toggle("own-bar", pushStack.some(it => OWN_BAR[it.view]));' in push \
        and 'recycle: "stats", ledger: "stats",' in push \
        and '"bill-cal": "home", search: "home" };' in push \
        and 'view === "ledger") renderLedgerView(target)' in push \
        and 'view === "bill-cal") renderBillCalView(target)' in push
    assert "#tab-bar.own-bar { display: none; }" in _static("css/bookkeeping-page.css")
