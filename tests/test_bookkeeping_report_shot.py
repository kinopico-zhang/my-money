"""报表海报 (report-shot 画师 + stats 分享面板接线): 1.15.0 的暗色海报 +
预览图面板 (shot-btn/shot-sheet/shot-img/donutLayout) 退役, 2.0 挖财同构 —
亮色海报 (灰底白卡平贴, 不投影不发丝), 面板无预览只带 [隐藏金额 开关|取消|
保存图片|分享]。画师跟页面同一个数据契约, 纯手画零依赖, @2x 出图。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name: str) -> str:
    return (_BASE / name).read_text(encoding="utf-8")


def test_poster_painter_light():
    """画师: 亮色令牌与页面同源 (canvas 吃不到 CSS 变量, 值抄 page.css); 量高
    先行 (头 + 各段卡 + 尾) 再落笔; 段卡 = 段头两行 + 图 (折线/柱状/饼) + 行
    ([色点]名 | 尾注 | 金额); 隐藏金额时一切金额输出 (轴标/环心/行值) 全变
    ***; 老浏览器 roundRect 缺失走 arcTo 手画。"""
    shot = _static("bookkeeping-report-shot.js")
    assert "/* exported buildReportCanvas */" in shot \
        and "function buildReportCanvas(rep)" in shot
    # 亮色令牌: 页底/卡/主字/提示/弱字/发丝线/收支结余色 (与页面 token 同值)
    shot_c = ('const SHOT_C = { bg: "#F6F6F6", card: "#FFFFFF", '
              'ink1: "#333333", ink2: "#999999",')
    assert shot_c in shot \
        and 'ink3: "#CACACC", hair: "#ECECEC", income: "#32B572",' in shot \
        and 'expense: "#DE4A3F", balance: "#7699D7" };' in shot
    # 版面常数: 375 逻辑宽 @2x, 段卡内垫 16, 图高 150/饼高 178, 行高 32
    assert "const W = 375, PX = 2, PAD = 14, CW = W - PAD * 2, GAP = 12;" in shot \
        and "const CP = 16;" in shot \
        and "const CHART_H = 150, PIE_H = 178, ROW_H = 32, HEAD_H = 42;" in shot
    # 金额口径 = lgAmt 同一副: 隐藏金额先闸 (一切金额输出全 ***), 上百万缩 x.xx万
    wan_pin = '? `${sign}${(a / 10000).toFixed(2).replace(/\\.?0+$/, "")}万`'
    assert "if (rep.hideAmt) return \"***\";" in shot and wan_pin in shot
    # 量高先行: 头 58 + 每段卡 (段头 + 图高按饼/线分 + 行×32 + 垫) + 卡距 + 尾 34
    tall_pin = 'h += HEAD_H + (sec.chart ? (sec.chart.type === "pie" ? PIE_H : CHART_H) : 0) +'
    assert "let h = 58;" in shot and tall_pin in shot and "h += 34;" in shot
    # 段卡: 白卡平贴灰底 (挖财口径: 不投影不发丝), 段头两行
    assert "ctx.fillStyle = SHOT_C.card;" in shot and "box-shadow" not in shot \
        and 'text(sec.title, inX, y + 24, 14.5, SHOT_C.ink1, "left", "650");' in shot \
        and 'if (sec.sub) text(sec.sub, inX, y + 40, 10.5, SHOT_C.ink2, "left");' in shot
    # 折线/柱状: 零线加深一档, 刻度带轴标 (amtOf → 隐藏金额时 ***), x 轴 4 刻度
    assert "ctx.strokeStyle = SHOT_C.ink3;" in shot \
        and "text(amtOf(Math.round(v * 100) / 100), x + PL - 5, y + py(v) + 3.5, 8.5," in shot \
        and "for (let i = 0; i < 4; i++) {" in shot
    # 饼: 环带中线描边 + 弧隙白断, 空数据灰轨, 环心合计 (amtOf), 段色 = RP_COLORS
    assert "const R = 64, BAND = 30, GAPA = 0.018;" in shot \
        and "if (!parts.length || !total) {" in shot \
        and "ctx.strokeStyle = RP_COLORS[i % RP_COLORS.length];" in shot \
        and "text(amtOf(total), cx, cy + 16, 16, SHOT_C.ink1, \"center\", \"650\");" in shot \
        and 'const label = kind === "income" ? "总收入" : kind === "balance" ? "总结余" : "总支出";' in shot
    # 行: 饼段带色点; 尾注 = 显式 tail 优先, 否则 N笔 · 百分比
    assert "r.tail != null ? r.tail" in shot \
        and '${r.n}笔${r.pct ? " · " + r.pct : ""}` : "";' in shot
    # 头/尾: 标题 + 日期·筛选标; 尾 = 发丝线 + 落款
    mark_pin = ('text(`${rep.date}${rep.mark ? " · " + rep.mark : ""}`, '
                'W - PAD, 28, 10, SHOT_C.ink2, "right");')
    footer_pin = 'text(`My Money · ${rep.date} 生成`, W / 2, h - 12, 10, SHOT_C.ink2, "center");'
    assert "text(rep.title, PAD, 28, 17, SHOT_C.ink1, \"left\", \"650\");" in shot \
        and mark_pin in shot and footer_pin in shot
    # 圆角矩形: roundRect 老 Safari 没有走 arcTo 手画
    assert "if (ctx.roundRect) { ctx.roundRect(x, y, w, hh, r); return; }" in shot


def test_share_sheet_wiring():
    """面板接线: 段卡分享钮 → openShareSheet(pane, posterFn); 海报数据 =
    reportPoster(hideAmt) (mm 助手遮副题/尾注金额, 结余日行尾注收支拆分也遮,
    筛选活着时头部带「已筛选」标); 出图 → toBlob → File → canShare 分享, 不
    可分享落 a.download 保存; html 挂 v5 号。"""
    js = _static("bookkeeping-stats.js")
    html = (_BASE / "bookkeeping.html").read_text(encoding="utf-8")
    assert "function openShareSheet(pane, posterFn)" in js \
        and "openShareSheet(pane, hide => reportPoster(hide));" in js
    # 面板: [隐藏金额 开关|取消|保存图片|分享], 无预览 (挖财同款)
    assert '<div class="rp-share-tg"><span>隐藏金额</span>' in js \
        and 'role="switch" aria-checked="false" aria-label="隐藏金额"' in js \
        and 'data-a="save">保存图片' in js and 'data-a="share">分享' in js
    # 出图链: posterFn → buildReportCanvas → toBlob png → File 报表.png
    assert "const rep = posterFn(hideAmt);" in js \
        and "buildReportCanvas(rep).toBlob(res, \"image/png\")" in js \
        and 'new File([blob], "报表.png", { type: "image/png" })' in js
    # 分享优先 (canShare files), 落空走下载存图 (分享单里也有「存储图像」)
    assert "navigator.canShare({ files: [file] })" in js \
        and "a.download = `报表-${curMonth()}.png`;" in js
    # 海报契约: 副题/尾注金额遮蔽 (mm), 结余日行尾注带收支拆分也遮, 无段可画返 null
    assert "function reportPoster(hideAmt)" in js \
        and 'const mm = v => hideAmt ? "***" : lgAmt(v);' in js \
        and 'tail: r.tail.includes("收") ? "收 *** 支 ***" : r.tail' in js \
        and "if (!secs.length) return null;" in js
    # 图形态跟页面: 趋势段 line/bar 按各段存档, 维度段 = 饼
    assert 'chart: { type: st.chart[sec.k], buckets: bm, kind: sec.k }' in js \
        and 'chart: { type: "pie", rows, kind: sec.k }' in js
    # 筛选活着时头部带「已筛选」标
    assert 'mark: repHasFilter(bkFilterLoad()) ? "已筛选" : ""' in js
    # html 挂号 (report-shot v5 / stats v34)
    assert "bookkeeping-report-shot.js?v=5" in html
    assert "bookkeeping-stats.js?v=36" in html
    # 防回魂: 旧暗色海报 + 预览图面板退役
    for gone in ("donutLayout", "shot-btn", "shot-sheet", "shot-img"):
        assert gone not in js and gone not in _static("bookkeeping-report-shot.js"), \
            f"旧海报机器 {gone} 回魂了"
