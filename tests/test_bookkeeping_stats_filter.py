"""高级筛选面板 (报表/明细层共用): 1.15.0 的三段筛选树 (ft-* 树 + 排除集
excl) 退役, 2.0 挖财同构 — 底部弹层 [类别|标签] 行 (点进选择页多选) + 来源
chips (手工录入/周期账) + [重置|确定], 确定才落盘; 筛选逻辑 = 匹配集 (非排除
集), 来源默认两项全开且至少留一。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_filter_sheet_and_pick_page():
    """面板: 行值 = N个/全部, 点行开选择页改草稿 (回来重铺行), 来源至少留一,
    重置回全开, 确定才落盘 bk-filter-v1; 选择页 = 单列多选 + [全选|重置|确定],
    RP_PICK 契约 (get/set 回调交回调用方)。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    assert "function openFilterSheet(pane, rows, onChange)" in js
    # 草稿从落盘起 (取消不带走半改的草稿)
    draft_pin = ('const draft = { cats: new Set(bkFilterLoad().cats), '
                 'tags: new Set(bkFilterLoad().tags),')
    assert draft_pin in js and "src: new Set(bkFilterLoad().src) };" in js
    # 行: 类别/标签 (rows 参数裁行 — 类别趋势页不带类别行), 行值 = N个/全部
    assert 'class="rp-frow" data-row="cats"><span>类别</span>' in js \
        and 'class="rp-frow" data-row="tags"><span>标签</span>' in js \
        and 'const rowLabel = (set, all) => set.size ? `${set.size}个` : all;' in js \
        and "if (rows.cats)" in js and "if (rows.tags)" in js
    # 来源 chips: 手工录入/周期账, 全摘 = 没账可看 → 至少留一
    assert '<button type="button" data-s="manual">手工录入</button>' in js \
        and '<button type="button" data-s="cyc">周期账</button>' in js \
        and "if (!draft.src.size) draft.src.add(s);" in js
    # 重置 = 全清 + 来源回两项全开
    assert 'draft.src = new Set(["manual", "cyc"]);' in js
    # 确定才落盘; 取消/蒙层/x 只收
    assert "if (apply) { bkFilterSave(draft); onChange(); }" in js
    # 面板开着的选择页契约: 草稿改在页里, 回来重铺行 (RP_FLT 记着那张面板)
    pick_pin = ('window.RP_PICK = { single: false, kind, '
                'title: kind === "cats" ? "选择类别" : "选择标签",')
    assert "let RP_FLT = null;" in js and "RP_FLT = { sheet, rebuild: build };" in js \
        and pick_pin in js \
        and "set: v => { draft[kind] = v; build(); }" in js
    # 选择页: 单列行 + 底栏 [全选|重置|确定] (单选态无底栏), 确定回交 + 清全局
    mp_pin = 'const mp = window.RP_PICK || { single: true, kind: "cats", title: "选择类别" };'
    all_pin = '<div class="pk-foot"><button type="button" class="ghost" data-a="all">全选</button>'
    assert "function renderPickView(target)" in js and mp_pin in js \
        and all_pin in js and "window.RP_PICK = null;" in js
    # 落盘契约: bk-filter-v1, 来源空档回两项全开
    assert 'const f = loadLS("bk-filter-v1", null);' in js \
        and 'saveLS("bk-filter-v1", { cats: [...f.cats], tags: [...f.tags],' in js
    # 筛选匹配: 类别含小类 (前缀 /), 标签交集, 来源按 id 冒号判周期
    assert "function repFilterMatch(e, f)" in js \
        and '(e.category || "").startsWith(c + "/")' in js \
        and 'if (f.tags.size && !(e.tags || []).some(t => f.tags.has(t))) return false;' in js \
        and 'const isCyc = typeof e.id === "string" && e.id.includes(":");' in js
    # 钮角标: 活筛选项数 (类别/标签/来源各记 1), 无筛选项隐藏
    assert "function repFltBadge(btn)" in js \
        and "b.hidden = !repHasFilter(f);" in js \
        and '(f.src.has("manual") && f.src.has("cyc") ? 0 : 1)' in js
    # CSS: 面板行/来源 chips/选择页脚
    for pin in (".rp-frows", ".rp-frow", ".rp-frow b", ".rp-fsrc", ".rp-fchips",
                ".rp-fchips button.on", ".pk-foot"):
        assert pin in css, f"css 缺 {pin}"
    # 防回魂: 旧筛选树 (排除集/树形面板) 退役
    for gone in ("ft-chk", "ft-row", "ft-tree", "FT_DASH", "sel.excl", "excl =",
                 "openFilterTree", "flt-seg", "flt-pager"):
        assert gone not in js, f"旧筛选机器 {gone} 回魂了"
