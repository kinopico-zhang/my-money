"""粒度菜单 + 日历选日 (报表头「更多」第 4 槽): 1.15.0 的 gran-view 版面页 +
gran-menu 大浮层退役, 2.0 挖财同构 — 第 4 槽就地弹 [季|周|日] 小菜单, 选中后
第 4 槽标签改叫粒度名; 全部档的起/止日期钮开单月日历弹层选日。九轮后 openGranMenu 只剩 chips 第 4
槽一个调用口 (逐月流向页的品类维度胶囊随推入页退役, 类别趋势页品名胶囊走
选择页 RP_PICK)。段名文案 (选择器行/段头) 也在此钉。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_gran_menu_and_chips_fourth_slot():
    """更多槽 = 粒度菜单: 内容区浮出 [季|周|日] 小卡, 选中即切 gran 档 (mode=
    gran + 粒度 + shift 归零), 第 4 槽标签随亮态改叫粒度名; 再点钮 = 收菜单,
    点菜单外 = 收 (开菜单那一拍不误关 — away 监听延一拍挂)。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    assert 'const RP_GRAN = [["quarter", "季"], ["week", "周"], ["day", "日"]];' in js
    assert "function openGranMenu(pane, anchor, onPick, items, head)" in js
    # 菜单 = 头行 (默认「周期」) + 粒度钮列; 再点锚钮收菜单
    gran_items = ('(items || RP_GRAN).map(([g, n]) => '
                  '`<button type="button" data-g="${g}">${n}</button>`)')
    assert 'menu.className = "rp-gmenu";' in js \
        and 'menu.innerHTML = `<i>${head || "周期"}</i>` +' in js \
        and gran_items in js
    assert "if (old) { old.remove(); return; }" in js   # 再点 = 收起
    # away 指针监听延一拍挂 (开菜单那一下 pointerdown 不算外点), capture 拦浮层外
    away_pin = "setTimeout(() => document.addEventListener(\"pointerdown\", away, true), 0);"
    assert away_pin in js \
        and 'document.removeEventListener("pointerdown", away, true);' in js
    # 定位: 锚钮下拉出, 左缘不出 pane, 右缘留 130px 菜宽
    left_pin = ('menu.style.left = Math.max(8, Math.min(r.left - pr.left - 40, '
                'pr.width - 130)) + "px";')
    assert left_pin in js
    # chips 接线: 更多槽点按开菜单, 选中切档
    assert "function bindRepChips(pane, chipsEl, st, onChange)" in js \
        and 'if (b.dataset.mode === "gran") {' in js \
        and "openGranMenu(pane, b, g => {" in js \
        and 'st.mode = "gran"; st.gran = g; st.shift = 0; onChange();' in js
    # 第 4 槽标签: gran 档 = 粒度名 (季/周/日), 其余档 = 更多; 亮态 gran 档独占
    gran_slot = ('if (b.dataset.mode === "gran") '
                 'b.textContent = st.mode === "gran" ? granName : "更多";')
    assert "function repChipsSync(chipsEl, st)" in js \
        and 'const granName = (RP_GRAN.find(g => g[0] === st.gran) || ["", "更多"])[1];' in js \
        and gran_slot in js \
        and 'b.classList.toggle("on", st.mode === "gran" ? b.dataset.mode === "gran"' in js
    # 逐月流向页的品类维度胶囊九轮随推入页退役 (用户令「逐月流向的按钮去掉」,
    # renderFlowMonthView 整个拆净) — 自带菜单项的调用口不再有, 品名胶囊
    # (类别趋势页) 走选择页, 钉防回魂
    assert "openGranMenu(pane, e.currentTarget, g => {" not in js \
        and '[["top", "大类"], ["sub", "小类"]], "维度");' not in js
    # 菜单浮层: pane 内 absolute + 高层压内容
    assert ".push-pane .rp-gmenu {" in css and ".push-pane .rp-gmenu button" in css
    # 防回魂: 旧粒度版面页 (gran-view 整页 + 大浮层) 退役
    for gone in ("gran-view", "gran-btn", "boardCards", "gran-menu"):
        assert gone not in js, f"旧粒度机器 {gone} 回魂了"
    for gone in (".gran-view", ".gran-btn", ".gran-menu"):
        assert gone not in css, f"旧粒度版面 {gone} 回魂了"


def test_range_calendar_and_seg_labels():
    """全部档起/止日期钮 → 单月日历弹层 (‹ › 翻月 + 星期头 + 7 列网格 + 月前
    补空格 + 选中日橘底), [取消|确定] 确定才回值; 段名文案: 选择器行 (步进器
    中间) 与段头各自一副 — 年/月/日/周/季 各档措辞不同。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    assert "function openRangeCal(pane, opts, onPick)" in js
    # 弹层骨架: 翻月头 + 星期头 + 单月网格
    assert '<div class="month-nav rp-cal-nav">' in js \
        and '<span class="m-title rp-cal-title"></span>' in js \
        and '<div class="bc-week">${WEEK.map(w => `<span>${w}</span>`).join("")}</div>' in js \
        and '<div class="rp-cal-grid"></div>' in js
    # 月前补空格 (blank 占格), 选中日 on 态跟 pick 走 (翻月不清 pick)
    assert '<div class="rp-cal-day blank"></div>' in js \
        and 'class="rp-cal-day${date === pick ? " on" : ""}" data-date="${date}"' in js
    # 底栏 [取消|确定]: 确定才回值, 取消/蒙层/x 只收
    assert '<button type="button" class="ghost" data-a="x">取消</button>' in js \
        and '<button type="button" class="main" data-a="ok">确定</button>' in js \
        and 'if (b.dataset.a === "ok") onPick(pick);' in js
    # 翻月: rp-prev/rp-next ±1 月重铺
    assert 'mon = monthAdd(mon, b.classList.contains("rp-prev") ? -1 : 1); draw();' in js
    # 调用口: 全部档的起/止钮 (标题随端点换)
    assert 'openRangeCal(pane, { title: d.dataset.end === "from" ? "起始日期" : "结束日期",' in js
    # 段名两副: 选择器行 repSegLabel (短) / 段头 repSegText (长)
    assert "function repSegLabel(st)" in js and "function repSegText(st)" in js
    assert 'if (st.mode === "year") return `${new Date().getFullYear() - st.shift}年`;' in js
    assert 'if (st.gran === "day") return `${from.replaceAll("-", "/")}`;' in js \
        and 'if (st.gran === "week") return `${mdShort(from)}~${mdShort(to)}`;' in js
    assert 'const q = Math.floor(pdate(from).getMonth() / 3) + 1;' in js \
        and 'return `${pdate(from).getFullYear()}年第${q}季度`;' in js
    # 日历网格 CSS: 7 列等分, 选中日橘底
    grid = css.split(".push-pane .rp-cal-grid {")[1].split("}")[0]
    assert "repeat(7, 1fr)" in grid
    on = css.split(".push-pane .rp-cal-day.on {")[1].split("}")[0]
    assert "background: var(--accent);" in on
