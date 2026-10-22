"""图表画师 (报表页 SVG 三件: 折线/柱状 trendSvg + 环饼 pieSvg + 流向箱
flowBoxSvg): 1.15.0 的圆环引标 (dn-* 引标 + STATS_RING_COLORS) 退役, 2.0 挖财
调性 — 橘主色板 RP_COLORS + 收支结余三语义色, 折线带面积淡填与白芯点, 饼 =
环带白隙, 流向 = 双箱缎带。游标 (点按落最近点) 也在 trendSvg 的几何上走。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_chart_painters():
    """三画师: 色板橘主打; 折线/柱状共一副几何 (零线 + 淡刻度带轴标 + x 轴 4
    刻度 + 游标组), 柱负值淡出; 饼 = 环带 + 环心合计 (空数据灰轨); 流向箱 =
    多头带 + 总额带 + 缎带, 带高地板 + 顶 6 类 + 其他收尾。"""
    js = _static("bookkeeping-stats.js")
    css = _static("css/bookkeeping-panes.css")
    # 色板: 橘主打 + 挖财系辅色; 收/支/结余语义色
    kind_pin = ('const RP_KIND_COLOR = '
                '{ expense: "#DE4A3F", income: "#32B572", balance: "#7699D7" };')
    assert 'const RP_COLORS = ["#FF7A40", "#FFB25E", "#F6C445", "#5B8FF9", "#5AD8A6",' in js \
        and kind_pin in js
    # 折线/柱状: 一副几何两副皮 (W=340 基准, 游标 xs() 同基准复算); 九轮
    # 纵轴轴标取整 (RP_AXL, ≥1万 换 x.x万) + 左轴留白随轴标字宽走 (trendPL,
    # 修结余负值长串跑出画框) — 游标与画师同一副复算
    assert "function trendSvg(buckets, kind, type, opts = {})" in js \
        and "const W = 340, H = opts.h || 200, PT = opts.pt || 30, PB = 20, PR = 12;" in js \
        and "const PL = trendPL(buckets, kind, H, PT);" in js \
        and "const RP_AXL = v => Math.abs(v) >= 1e4" in js \
        and "return Math.max(34, ...lbls.map(v => RP_AXL(v).length * 5.6 + 8));" in js
    assert 'if (type === "bar") {' in js \
        and "const bw = Math.max(3, Math.min(22, iw / buckets.length * 0.52));" in js \
        and 'fill="${color}"${v < 0 ? \' opacity=".45"\' : ""}' in js
    assert 'stroke-width="2.4"' in js and 'opacity=".08"' in js and 'r="2.6"' in js
    # 轴: 零线 + 两条淡刻度 (带轴标 class=ax, 取整显示), x 轴 4 刻度去重
    assert 'stroke="#ECECEC" stroke-width="1"' in js \
        and 'class="ax">${RP_AXL(v)}</text>' in js \
        and "Math.floor((buckets.length - 1) / 3)" in js
    # 游标组: 竖线虚线 + 圆点, 点按前隐 (opacity 0)
    assert '<g class="rp-scrub" opacity="0">' in js \
        and 'stroke-dasharray="3 3"' in js and '<circle r="4"' in js
    # 饼: 环带 (RO/RI 定带宽), 白描边隔段, 空数据灰轨, 环心合计两行
    assert "function pieSvg(rows, kind, total)" in js \
        and "const C = 120, RO = 100, RI = 66;" in js \
        and 'stroke="#ECECEC" stroke-width="${RO - RI}"' in js \
        and 'stroke="#fff" stroke-width="2"/>' in js \
        and 'class="pc-l">${lb}</text>' in js and 'class="pc-v">${lgAmt(total)}</text>' in js \
        and 'const lb = kind === "income" ? "总收入" : kind === "balance" ? "总结余" : "总支出";' in js
    # 流向箱: 顶 6 类 + 其他收尾, 带高地板 (18/9 双地板), 缎带 28% 淡填
    assert "function flowBoxSvg(rows, total, dir, headLabel)" in js \
        and "const parts = all.slice(0, 6);" in js \
        and 'parts.push({ name: "其他", amt: rest.reduce((s, r) => s + r.amt, 0) });' in js \
        and "const vh = parts.map(r => Math.max(18, (r.amt / total) * colH));" in js \
        and "Math.max(9, vh[i] * k)" in js and 'opacity=".28"' in js \
        and 'fill="#CACACC"' in js
    # 飘带两端各贴自己那侧色块的贴线边 (导航重排批修): in = 类别带右缘 (4+BW)
    # → 总额带左缘 (W-4-BW); out 镜像 — 之前 out 没镜像, 飘带两头各插进色带
    # 22px, 曲线与两边色块错位 (用户报「曲线和两边的色块, 都错位了」)
    assert 'const x1 = dir === "in" ? 4 + BW : W - 4 - BW,' \
           ' x2 = dir === "in" ? W - 4 - BW : 4 + BW;' in js
    # 双侧带标签 (fb-n 名 + fb-v 值), 空态文案
    assert 'class="fb-n">${esc(b.name)}</text>' in js \
        and 'class="fb-v">${lgAmt(b.amt)}</text>' in js \
        and '<div class="rp-fbox-empty">暂无数据</div>' in js
    # CSS: 轴标/环心/箱标字号色 + 浮标卡
    for pin in (".ax", ".pc-l", ".pc-v", ".fb-n", ".fb-v", ".rp-fbox",
                ".rp-fbox-t", ".rp-fbox-empty", ".rp-tip", ".rp-tip i", ".rp-tip b"):
        assert pin in css, f"css 缺 {pin}"
    # 防回魂: 圆环引标 (dn-*) 与旧环色板退役
    for gone in ("dn-arc", "dn-lead", "dn-lbl", "STATS_RING_COLORS", "donut"):
        assert gone not in js, f"旧环机器 {gone} 回魂了"
    assert ".dn-" not in css


def test_scrub_binding():
    """游标绑定: 容器点按 → 换算 340 基准 x → 最近桶 (best/bd 最近搜索), 竖线
    x1/x2 + 圆点 cx/cy 落点, 浮标两行 (日期 + 带号数值) 且左右不出图表宽。"""
    js = _static("bookkeeping-stats.js")
    assert "function bindScrub(container, buckets, kind)" in js
    assert "const fx = ((ev.clientX - r.left) / r.width) * 340;" in js \
        and "let best = 0, bd = 1e9;" in js \
        and "if (d < bd) { bd = d; best = i; }" in js
    assert 'line.setAttribute("x1", xs(best)); line.setAttribute("x2", xs(best));' in js \
        and 'dot.setAttribute("cx", xs(best));' in js and 'dot.setAttribute("cy", y);' in js
    scrub_op = 'scrub.setAttribute("opacity", "1");'
    tip_pin = ('tip.innerHTML = `<i>${esc(b.full)}</i>'
               '<b>${v < 0 ? "-" : ""}${lgAmt(Math.abs(v))}</b>`;')
    assert scrub_op in js and "tip.hidden = false;" in js and tip_pin in js
    assert "Math.max(0, Math.min(px - tip.offsetWidth / 2, r.width - tip.offsetWidth))" in js
