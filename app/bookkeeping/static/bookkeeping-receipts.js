// bookkeeping-receipts — 截图记账: iOS 双击背面 → 快捷指令截图 → POST
// /api/receipt (令牌鉴权) → AI 识别 → 表单流 (?rc= 弹预填表单, 保存后
// fileReceiptAfterSync 先上行落地再收档)。「截图记账」推入层: 令牌/复制
// 网址 + 草稿列表 + 相册导入。首页待记卡已退役 (1.18.7 用户令「当时没
// 记就忽略」)。
// 账单↔截图关联 (1.18.7): saveEntry 带 receiptId, 编辑层显缩略图
// (openReceiptZoom 放大对照)。"use strict";
/* global esc, logFront, openSheet, pushStack, syncNow, syncFailed, dirty */
/* exported fileReceiptAfterSync, noteReceiptSaved, openReceiptFromUrl,
            openReceiptZoom, rcState, refreshReceipts, renderReceiptsView */

const rcState = { rows: [], sheetReceiptId: null };   // 草稿列表 + 正在记的那张
let rcToastTimer = 0;                                // 小提示的自收定时器
// 放大层版本戳取自家 <script> 的 ?v= (1.18.12 前手抄 v14 没跟升号漂成
// 假戳, 用户误判旧缓存 — 戳与地址从此同一来源, 升号自动真)
const RC_JS_VER = ((document.currentScript ? document.currentScript.src : "")
  .match(/[?&]v=(\d+)/) || [])[1] || "?";

/** 拉待记列表 + 刷首页卡 (boot 进页一拍 + 记好/导入之后)。 */
async function refreshReceipts() {
  try {
    const r = await fetch("/bookkeeping/api/receipts");
    if (r.status === 401) return;               // 登录墙的归中间件管, 这里不折腾
    rcState.rows = r.ok ? await r.json() : [];
  } catch (_e) { rcState.rows = []; }           // 断网: 页内列表空 (回网再刷)
}

// 首页待记卡退役 (1.18.7 用户令「x 张截图待记去掉, 当时没记就忽略」):
// 没记的草稿不提醒 —— 默默躺在「截图记账」页的列表里, 想找回再看。
// rcState.rows 照拉 (页内列表用), 只是不再往首页插卡。

/** 截图记账层: 令牌卡 (快捷指令怎么配 + 换新) + 草稿列表 + 相册导入。 */
async function renderReceiptsView(target) {
  target.innerHTML = `
    <div class="rc-head">
      <h2>截图记账</h2>
      <p>iPhone 上新建一条快捷指令, 四个动作 (下面的网址一点就复制, 含
      令牌、回纯文本表单网址):</p>
      <ol class="rc-steps">
        <li><b>截取屏幕截图</b></li>
        <li><b>Base64 编码</b>:输入选上游的「截取的屏幕截图」</li>
        <li><b>获取 URL 内容</b>:网址粘贴复制来的那条;方法 POST;展开
        「显示更多」→ 请求体选 <code>JSON</code> → 添加字段:名称
        <code>image</code>,值选上游的「Base64 编码的文本」</li>
        <li><b>显示 Web 视图</b>(Safari 类动作, 没有就用「打开 URL」):
        网址选上游「获取 URL 内容的结果」—— 表单在快捷指令自己的界面里
        弹出, 填完点「完成」即收, 不留 Safari 标签</li>
      </ol>
      <div class="rc-token-row">
        <code id="rc-url">…</code>
        <button type="button" class="rc-copy" id="rc-copy-url">复制网址</button>
      </div>
      <p class="rc-install-note">配完绑到 设置→辅助功能→触控→轻点背面→
      轻点两下。付完款双击背面: 记一笔表单当场弹出, 金额/备注/类别全都
      填好了, 过目调整后点保存才入账。</p>
      <div class="rc-token-row">
        <code id="rc-token">…</code>
        <button type="button" class="rc-copy" id="rc-copy">复制令牌</button>
        <button type="button" class="rc-reset" id="rc-reset">换新</button>
      </div>
    </div>
    <div class="card rc-list-card">
      <div class="rc-list-title">待记草稿</div>
      <div id="rc-list"></div>
      <button type="button" class="rc-import" id="rc-import">从相册导入</button>
      <input type="file" id="rc-file" accept="image/png,image/jpeg" hidden>
    </div>`;
  const tokenEl = target.querySelector("#rc-token");
  fetch("/bookkeeping/api/receipt-token")
    .then(r => r.ok ? r.json() : null)
    .then(body => {
      if (!body || !tokenEl.isConnected) return;
      tokenEl.textContent = body.token;
      // 网址带令牌 (动作 2 整条粘贴, 免再配请求头)
      target.querySelector("#rc-url").textContent =
        `${location.origin}/bookkeeping/api/receipt?token=${body.token}&fmt=text`;
    })
    .catch(() => { /* 断网: 令牌行着占位 */ });
  target.querySelector("#rc-copy-url").addEventListener("click", () =>
    copyText(target.querySelector("#rc-url").textContent));
  target.querySelector("#rc-copy").addEventListener("click", () =>
    copyText(tokenEl.textContent));
  target.querySelector("#rc-reset").addEventListener("click", async () => {
    const r = await fetch("/bookkeeping/api/receipt-token/reset", { method: "POST" });
    if (r.ok) tokenEl.textContent = (await r.json()).token;
  });
  target.querySelector("#rc-import").addEventListener("click", () =>
    target.querySelector("#rc-file").click());
  target.querySelector("#rc-file").addEventListener("change", (event) => {
    const file = event.target.files && event.target.files[0];
    if (file) importReceiptFile(file);
    event.target.value = "";   // 同一张图连选两次也认
  });
  await refreshReceipts();
  renderReceiptList(target);
}

/** 草稿列表: 点行 = 记一笔 (预填); 点缩略图 = 放大对照。 */
function renderReceiptList(scope) {
  const list = scope.querySelector("#rc-list");
  if (!list) return;
  if (!rcState.rows.length) {
    list.innerHTML = '<div class="rc-empty">没有待记的截图</div>';
    return;
  }
  list.innerHTML = "";
  for (const row of rcState.rows) {
    const when = new Date(row.created_at);
    const item = document.createElement("div");
    item.className = "rc-row";
    item.innerHTML = `
      <img class="rc-thumb" alt="截图" data-img="${esc(row.image_url)}">
      <div class="rc-mid">
        <b class="rc-amt">${row.amount ? `¥${Number(row.amount).toFixed(2)}` : "金额待填"}</b>
        <span class="rc-who">${esc(row.goods || row.merchant || "待填")} ·
          ${when.getMonth() + 1}/${when.getDate()} ${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}</span>
      </div>
      <button type="button" class="rc-bin" aria-label="删除草稿">删</button>
      <span class="chev">›</span>`;
    loadReceiptBlob(row.image_url, item.querySelector(".rc-thumb"));
    item.querySelector(".rc-thumb").addEventListener("click", (e) => {
      e.stopPropagation();
      showReceiptImage(row);
    });
    bindRowDelete(item.querySelector(".rc-bin"), row);
    item.addEventListener("click", () => openReceiptSheet(row));
    list.appendChild(item);
  }
}

/** 行删除 (1.18.0 用户点名「待记草稿支持删除」): 两击确认 —— 第一击
    点亮「确认删」, 3 秒内再击才真删 (行+图一起走, 无弹层不挡手)。 */
function bindRowDelete(btn, row) {
  let armed = false, timer = 0;
  btn.addEventListener("click", async (e) => {
    e.stopPropagation();           // 别顺手开记一笔
    if (!armed) {
      armed = true;
      btn.classList.add("on");
      btn.textContent = "确认删";
      timer = setTimeout(() => {    // 走神 3 秒自动解除
        armed = false;
        btn.classList.remove("on");
        btn.textContent = "删";
      }, 3000);
      return;
    }
    clearTimeout(timer);
    try {
      const r = await fetch(`/bookkeeping/api/receipts/${row.id}`,
                            { method: "DELETE" });
      if (r.ok) {
        rcToast("草稿已删");
        await refreshReceipts();
        const top = pushStack[pushStack.length - 1];
        if (top && top.view === "receipts") renderReceiptList(top.pane);
      } else {
        rcToast("没删成, 再试一下");
      }
    } catch (_e) {
      rcToast("没删成, 断网了?");
    }
  });
}

/** 草稿 → 记一笔: 预填金额/备注(买的东西)/类别/日期时刻, 保存后收档。 */
function openReceiptSheet(row) {
  rcState.sheetReceiptId = row.id;
  const when = new Date(row.created_at);
  const date = `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, "0")}-${String(when.getDate()).padStart(2, "0")}`;
  const time = `${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}`;
  openSheet({
    id: null,                                  // 新账 (id 由 saveEntry 生成)
    kind: row.kind || "expense",
    amount: row.amount || "",                  // 0 (没认出) = 空着等手填
    category: row.category || "", tags: [],
    // 备注口径 (1.18.3 用户点名「备注是买的东西」): 商品优先, 店铺兜底
    note: row.goods || row.merchant || "", date, time,
  });
}

/** ?rc= 表单入口 (1.18.3 定稿「弹出表单, 填好之后再提交」): 快捷指令
    末步「打开 URL」带着识别结果落到这里 —— 记一笔当场弹开, 全预填,
    过目调整后保存才入账; URL 用完即清 (刷新不重弹)。 */
function openReceiptFromUrl() {
  const q = new URLSearchParams(location.search);
  if (!q.get("rc")) return;
  const row = {
    id: Number(q.get("rc")),
    amount: Number(q.get("amt")) || 0,
    goods: q.get("note") || "",
    merchant: q.get("merch") || "",
    category: q.get("cat") || "",
    kind: q.get("kind") === "income" ? "income" : "expense",
    created_at: q.get("d") && q.get("t")
      ? `${q.get("d")}T${q.get("t")}:00` : new Date().toISOString(),
  };
  history.replaceState(null, "", "/bookkeeping/");   // 用完清 URL
  openReceiptSheet(row);
}

/** saveEntry 落账后的收档链 (amount-pad 调, 1.18.17): 草稿账先立即上行
    (不等 1.2 秒聚批), 服务器收到才收档 —— 保存后秒关 Web 视图会把延迟
    上行吞掉 (2026-12-21 实案: 收档成功账没上, 待记列表也不再显示,
    两头空)。上行没落地草稿留待记, 网一恢复重记不丢。 */
async function fileReceiptAfterSync(entry) {
  await syncNow();
  for (let i = 0; i < 10 && dirty.has(entry.id); i++) {
    // 撞上正跑的一轮 (syncNow 被吞): 等它落地再补 —— 上行成功必清脏
    await new Promise(resolve => setTimeout(resolve, 600));
    await syncNow();
  }
  if (!syncFailed && !dirty.has(entry.id)) {
    noteReceiptSaved(entry);   // 账已上服务器: 收档 + 提交值带回 (学习闭环)
  }
}

/** 收档 + 提交值带回 (1.18.4 学习闭环: 与 AI 原始识别对照, 同商户学修正)。 */
function noteReceiptSaved(entry) {
  const id = rcState.sheetReceiptId;
  if (!id) return;
  rcState.sheetReceiptId = null;
  const body = entry ? JSON.stringify({
    amount: String(entry.amount), note: entry.note || "",
    category: entry.category || "", kind: entry.kind || "",
    date: entry.date || "", time: entry.time || "",
  }) : "{}";
  fetch(`/bookkeeping/api/receipts/${id}/done`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body,
  })
    .then(() => refreshReceipts())
    .then(() => {                              // 层还开着就现铺新列表
      const top = pushStack[pushStack.length - 1];
      if (top && top.view === "receipts") renderReceiptList(top.pane);
    })
    .catch(() => { /* 收档失败: 下次刷新再来, 不挡账 */ });
}

/** 相册导入兜底: 页内选图 → base64 → 同一收图接口 (有会话, 不用令牌)。 */
async function importReceiptFile(file) {
  const data = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
  const r = await fetch("/bookkeeping/api/receipt", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ image: data.split(",")[1] || "" }),
  });
  if (r.ok) {
    const body = await r.json();
    await refreshReceipts();
    const top = pushStack[pushStack.length - 1];
    if (top && top.view === "receipts") renderReceiptList(top.pane);
    rcToast(body.duplicate ? "这张图之前收过了" : "已收, 打开列表确认");
  } else {
    rcToast("没传上 (图太大或格式不对)");
  }
}

/** 编辑层缩略图的放大口 (1.18.7 账单里看截图): 按草稿号现挂图。 */
function openReceiptZoom(receiptId) {
  showReceiptImage({ image_url: `/bookkeeping/api/receipts/${receiptId}/image` });
}

/** 取原图 (1.18.10): fetch 显式带 cookie → blob 本地地址。iOS 的 PWA
    (standalone) 里 <img> 标签请求可能不带登录 cookie (Safari 正常,
    PWA 壳丢) —— 图全裂。JS fetch 的 credentials 可控, 绕开这坑。 */
function loadReceiptBlob(url, img) {
  fetch(url, { credentials: "include" })
    .then(r => r.ok ? r.blob()
      // 404 体里带人话成因 (服务端自报): 原样带给 catch 直显
      : r.text().then(body => Promise.reject(
          Object.assign(new Error(`HTTP ${r.status}`), { body }))))
    .then(blob => {
      img.src = URL.createObjectURL(blob);
      logFront("img-ok", url.slice(-30));
    })
    .catch(err => {
      let why = err && err.message ? err.message : "断网";
      try {                                    // {"detail":"截图文件不在了"}
        const say = JSON.parse(err.body || "{}").detail;
        if (say) why += ` · ${say}`;
      } catch (_e) { /* 体不是 JSON: 只报状态码 */ }
      img.alt = `图没取到 (${why})`;
      img.classList.add("img-failed");
      logFront("img-fail", `${why} ${url.slice(-30)}`);
    });
}

/** 放大看原图 (点缩略图/相机钮): 全屏浮层, 点任意处收; 按住往下拖
 * 跟手 (12-14 用户令「截图按住往下滑退出」) — 浮层随拖变淡, 松手过
 * 阈值收层, 不足弹回。 */
function showReceiptImage(row) {
  let layer = document.getElementById("rc-zoom");
  if (!layer) {
    layer = document.createElement("div");
    layer.id = "rc-zoom";
    bindZoomDismiss(layer);
    document.body.appendChild(layer);
  }
  layer.innerHTML = `<img alt="截图放大"><span class="rc-zoom-ver">v${RC_JS_VER}</span>`;
  loadReceiptBlob(row.image_url, layer.querySelector("img"));
}

/** 浮层手势 (绑一次): 轻点收; 按住下滑跟手, 松手过 110px 收、不足弹回
 * (transform/opacity 的 CSS transition 接管); 滑完的收尾点击当场吃掉
 * (行滑动同款), 不顺着误触关层。 */
function bindZoomDismiss(layer) {
  const img = () => layer.querySelector("img");
  let y0 = null, moved = false;
  layer.addEventListener("click", () => {
    if (!moved) layer.remove();
    moved = false;                 // 滑动过 (弹回了): 这记收尾点击只清旗
  });
  layer.addEventListener("touchstart", e => {
    y0 = e.touches[0].clientY; moved = false;
    const i = img(); if (i) i.style.transition = "none";   // 跟手段不动画
  }, { passive: true });
  layer.addEventListener("touchmove", e => {
    if (y0 === null) return;
    const dy = e.touches[0].clientY - y0;
    if (Math.abs(dy) > 10) moved = true;
    if (!moved) return;
    e.preventDefault();            // 跟手了就不许页面跟着滚
    const i = img(); if (!i) return;
    const down = Math.max(0, dy);  // 上滑只回一点, 不倒着飞
    i.style.transform = `translateY(${down}px)`;
    layer.style.opacity = String(Math.max(.25, 1 - down / 400));
  }, { passive: false });
  layer.addEventListener("touchend", e => {
    if (y0 === null) return;
    const dy = e.changedTouches[0].clientY - y0;
    y0 = null;
    const i = img();
    if (!moved || !i) return;
    if (dy > 110) { layer.remove(); return; }   // 过阈值: 收
    i.style.transition = "";                    // 弹回交还 CSS 动画
    i.style.transform = "";
    layer.style.opacity = "";
  });
}

/** 小提示 (不打断, 1.8s 自收)。 */
function rcToast(text) {
  let tip = document.getElementById("rc-toast");
  if (!tip) {
    tip = document.createElement("div");
    tip.id = "rc-toast";
    document.body.appendChild(tip);
  }
  tip.textContent = text;
  tip.classList.add("on");
  clearTimeout(rcToastTimer);
  rcToastTimer = setTimeout(() => tip.classList.remove("on"), 1800);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    rcToast("已复制");
  } catch (_e) { rcToast("复制没成 (长按手动复制)"); }
}
