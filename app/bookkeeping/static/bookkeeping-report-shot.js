// bookkeeping-report-shot — 报表海报画师 (2.0 批次 4: 挖财亮色版重画)。
// 不抓 DOM, 跟页面同一个数据契约 (stats.js 的 poster 数据: {title, date,
// mark, hideAmt, sections:[{title, sub, chart, rows}]}) — 段卡纵叠: 段头两行
// (题 + 副题) + 图 (折线/柱状 = trendSvg 同一副几何, 饼 = pieSvg 同款环带白
// 隙) + 行 (名 | 尾注 | 金额); 隐藏金额时金额/轴标/合计全变 ***。@2x 出图,
// 纯手画零依赖 — 离线账本不引 html2canvas。底色字色抄页面 token 的值
// (canvas 吃不到 CSS 变量, 改主题两处同步)。
"use strict";
/* global RP_COLORS */
/* exported buildReportCanvas */

// 与 bookkeeping-page.css token 同源 (页底/卡/主字/提示/弱字/发丝线/收支结余色)
const SHOT_C = { bg: "#F6F6F6", card: "#FFFFFF", ink1: "#333333", ink2: "#999999",
                 ink3: "#CACACC", hair: "#ECECEC", income: "#32B572",
                 expense: "#DE4A3F", balance: "#7699D7" };
const SHOT_FONT = '-apple-system, "PingFang SC", "Helvetica Neue", sans-serif';
const SHOT_KIND_C = { expense: SHOT_C.expense, income: SHOT_C.income, balance: SHOT_C.balance };

function buildReportCanvas(rep) {
  const W = 375, PX = 2, PAD = 14, CW = W - PAD * 2, GAP = 12;
  const CP = 16;                       // 段卡内垫
  const CHART_H = 150, PIE_H = 178, ROW_H = 32, HEAD_H = 42;
  // 金额口径 = lgAmt 同一副 (本地抄一份, 不跨文件借): 带号给足两位, 上百万
  // 缩 x.xx万; 隐藏金额时一切走金额口径的输出 (轴标/环心/行值) 全变 ***
  const amtOf = n => {
    if (rep.hideAmt) return "***";
    const sign = n < 0 ? "-" : "";
    const a = Math.abs(n);
    return a >= 1e6
      ? `${sign}${(a / 10000).toFixed(2).replace(/\.?0+$/, "")}万`
      : sign + a.toFixed(2);
  };

  // 量高先行: 头 + 每段卡 (头 + 图 + 行 + 垫) + 卡距 + 尾
  let h = 58;
  for (const sec of rep.sections)
    h += HEAD_H + (sec.chart ? (sec.chart.type === "pie" ? PIE_H : CHART_H) : 0) +
         (sec.rows || []).length * ROW_H + CP + GAP;
  h += 34;
  const canvas = document.createElement("canvas");
  canvas.width = W * PX;
  canvas.height = Math.round(h) * PX;
  const ctx = canvas.getContext("2d");
  ctx.scale(PX, PX);
  ctx.fillStyle = SHOT_C.bg;
  ctx.fillRect(0, 0, W, h);
  const text = (str, x, y, px, color, align = "left", weight = "") => {
    ctx.fillStyle = color;
    ctx.font = `${weight ? weight + " " : ""}${px}px ${SHOT_FONT}`;
    ctx.textAlign = align;
    ctx.textBaseline = "alphabetic";
    ctx.fillText(str, x, y);
  };
  const rrect = (x, y, w, hh, r) => {        // 圆角矩形 (roundRect 老 Safari 没有)
    ctx.beginPath();
    if (ctx.roundRect) { ctx.roundRect(x, y, w, hh, r); return; }
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + hh, r);
    ctx.arcTo(x + w, y + hh, x, y + hh, r);
    ctx.arcTo(x, y + hh, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  };
  // 折线/柱状 (trendSvg 同一副几何): 签名轴 + 零线 + 两条刻度 + x 轴 4 刻度
  const drawTrend = (sec, x, y, w) => {
    const bm = sec.chart.buckets, kind = sec.chart.kind;
    const color = SHOT_KIND_C[kind] || SHOT_C.balance;
    const PL = 32, PR = 6, PT = 10, PB = 18;
    const iw = w - PL - PR, ih = CHART_H - PT - PB;
    const val = b => kind === "income" ? b.inc : kind === "expense" ? b.exp : b.inc - b.exp;
    const vs = bm.map(val);
    const hi = Math.max(0.01, ...vs), lo = Math.min(0, ...vs);
    const py = v => PT + ih - ((v - lo) / (hi - lo || 1)) * ih;
    const px = i => PL + (bm.length <= 1 ? iw / 2 : (i / (bm.length - 1)) * iw);
    const tick = v => {                       // 刻度线 + 轴标 (隐藏金额时 *** )
      ctx.strokeStyle = SHOT_C.hair;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x + PL, y + py(v) + 0.5);
      ctx.lineTo(x + PL + iw, y + py(v) + 0.5);
      ctx.stroke();
      text(amtOf(Math.round(v * 100) / 100), x + PL - 5, y + py(v) + 3.5, 8.5,
           SHOT_C.ink2, "right");
    };
    tick(lo + (hi - lo) * 0.5);
    tick(hi);
    ctx.strokeStyle = SHOT_C.ink3;            // 零线加深一档
    ctx.beginPath();
    ctx.moveTo(x + PL, y + py(0) + 0.5);
    ctx.lineTo(x + PL + iw, y + py(0) + 0.5);
    ctx.stroke();
    for (let i = 0; i < 4; i++) {             // x 轴 4 刻度 (bucket label)
      const idx = Math.min(bm.length - 1, Math.round(i * (bm.length - 1) / 3));
      if (bm[idx]) text(bm[idx].label, x + px(idx), y + CHART_H - 4, 8.5,
                        SHOT_C.ink2, "center");
    }
    if (sec.chart.type === "bar") {
      const bw = Math.max(3, Math.min(22, iw / bm.length * 0.52));
      bm.forEach((b, i) => {
        if (!vs[i]) return;
        const by = py(vs[i]), y0 = py(0);
        ctx.fillStyle = color;
        if (vs[i] < 0) ctx.globalAlpha = 0.45;
        rrect(x + px(i) - bw / 2, Math.min(by, y0), bw, Math.max(1.5, Math.abs(y0 - by)), 1.5);
        ctx.fill();
        ctx.globalAlpha = 1;
      });
      return;
    }
    const pts = bm.map((b, i) => `${x + px(i)},${y + py(vs[i])}`);
    if (vs.some(v => v !== 0)) {
      ctx.beginPath();                        // 面积淡填 + 折线
      ctx.moveTo(x + px(0), y + py(0));
      pts.forEach(p => { const [cx2, cy2] = p.split(","); ctx.lineTo(+cx2, +cy2); });
      ctx.lineTo(x + px(bm.length - 1), y + py(0));
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.globalAlpha = 0.08;
      ctx.fill();
      ctx.globalAlpha = 1;
    }
    ctx.beginPath();
    pts.forEach((p, i) => { const [cx2, cy2] = p.split(","); i ? ctx.lineTo(+cx2, +cy2) : ctx.moveTo(+cx2, +cy2); });
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.2;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.stroke();
  };
  // 饼 (pieSvg 同款): 环带 (中线描边, 白隙隔段) + 环心 合计标签; 段色跟行
  // 上的色点同源 (RP_COLORS 按序)
  const drawPie = (sec, x, y, w) => {
    const parts = sec.chart.rows.filter(r => r.amt > 0), kind = sec.chart.kind;
    const total = parts.reduce((s, r) => s + r.amt, 0);
    const cx = x + w / 2, cy = y + PIE_H / 2;
    const R = 64, BAND = 30, GAPA = 0.018;    // 弧隙 (弧度) ≈ 白描边
    let a0 = -Math.PI / 2;
    if (!parts.length || !total) {            // 空环: 灰轨垫底 (pieSvg 同款)
      ctx.beginPath();
      ctx.strokeStyle = SHOT_C.hair;
      ctx.lineWidth = BAND;
      ctx.arc(cx, cy, R, 0, Math.PI * 2);
      ctx.stroke();
    } else for (const [i, r] of parts.entries()) {
      const a1 = a0 + (r.amt / total) * Math.PI * 2;
      ctx.beginPath();
      ctx.strokeStyle = RP_COLORS[i % RP_COLORS.length];
      ctx.lineWidth = BAND;
      ctx.arc(cx, cy, R, a0 + GAPA, Math.max(a0 + GAPA, a1 - GAPA));
      ctx.stroke();
      a0 = a1;
    }
    const label = kind === "income" ? "总收入" : kind === "balance" ? "总结余" : "总支出";
    text(label, cx, cy - 4, 10, SHOT_C.ink2, "center");
    text(amtOf(total), cx, cy + 16, 16, SHOT_C.ink1, "center", "650");
  };

  // ---- 头: 标题 + 日期/筛选标 ----
  text(rep.title, PAD, 28, 17, SHOT_C.ink1, "left", "650");
  text(`${rep.date}${rep.mark ? " · " + rep.mark : ""}`, W - PAD, 28, 10, SHOT_C.ink2, "right");

  let y = 46;
  for (const sec of rep.sections) {
    const rows = sec.rows || [];
    const cardH = HEAD_H + (sec.chart ? (sec.chart.type === "pie" ? PIE_H : CHART_H) : 0) +
                  rows.length * ROW_H + CP;
    ctx.fillStyle = SHOT_C.card;       // 白卡平贴灰底 (挖财口径: 不投影不发丝)
    rrect(PAD, y, CW, cardH, 14);
    ctx.fill();
    const inX = PAD + CP, inW = CW - CP * 2;
    text(sec.title, inX, y + 24, 14.5, SHOT_C.ink1, "left", "650");   // 段头两行
    if (sec.sub) text(sec.sub, inX, y + 40, 10.5, SHOT_C.ink2, "left");
    let cy2 = y + HEAD_H;
    if (sec.chart) {
      if (sec.chart.type === "pie") drawPie(sec, inX, cy2, inW);
      else drawTrend(sec, inX, cy2, inW);
      cy2 += sec.chart.type === "pie" ? PIE_H : CHART_H;
    }
    rows.forEach((r, i) => {           // 行: [色点]名 | 尾注 | 金额
      const ry = cy2 + i * ROW_H;
      let tx = inX;
      if (sec.chart && sec.chart.type === "pie") {
        ctx.fillStyle = RP_COLORS[i % RP_COLORS.length];
        ctx.beginPath();
        ctx.arc(inX + 4, ry + 12.5, 4, 0, Math.PI * 2);
        ctx.fill();
        tx = inX + 16;
      }
      const tail = r.tail != null ? r.tail
        : r.n != null ? `${r.n}笔${r.pct ? " · " + r.pct : ""}` : "";
      text(r.name, tx, ry + 16.5, 12.5, SHOT_C.ink1, "left");
      if (tail) text(tail, tx + 2, ry + 28.5, 10, SHOT_C.ink2, "left");
      text(amtOf(r.amt), PAD + CW - CP, ry + 16.5, 12.5, SHOT_C.ink1, "right", "600");
    });
    y += cardH + GAP;
  }
  ctx.fillStyle = SHOT_C.hair;         // 尾: 发丝线 + 落款
  ctx.fillRect(PAD, h - 30, CW, 1);
  text(`My Money · ${rep.date} 生成`, W / 2, h - 12, 10, SHOT_C.ink2, "center");
  return canvas;
}
