// bookkeeping-receipts — 截图记账 (1.17.0): iOS 双击背面 → 快捷指令截图
// → POST /api/receipt (令牌鉴权) → 本地 OCR 解析 → 草稿待确认。
// 三件: ① 首页待记卡 (有待记才亮, 点开截图记账层); ② 「截图记账」推入层
// (令牌卡 + 草稿列表 + 从相册导入兜底); ③ 记一笔预填 —— 点草稿行直开
// 记一笔 (金额/商户/日期时刻已预填, 原图可放大对照), 保存走正常建账路
// (amount-pad 的 saveEntry 落账后调 noteReceiptSaved 收档这张草稿)。
// 从相册导入: 出门令牌过期/网络失败时, 图还在相册 —— 页内选图走同一
// 个收图接口 (有会话 cookie, 令牌只给快捷指令用)。
"use strict";
/* global $, esc, openSheet, pushView, pushStack */
/* exported noteReceiptSaved, rcState, refreshReceipts, renderReceiptsView */

const rcState = { rows: [], sheetReceiptId: null };   // 草稿列表 + 正在记的那张
let rcToastTimer = 0;                                // 小提示的自收定时器

/** 拉待记列表 + 刷首页卡 (boot 进页一拍 + 记好/导入之后)。 */
async function refreshReceipts() {
  try {
    const r = await fetch("/bookkeeping/api/receipts");
    if (r.status === 401) return;               // 登录墙的归中间件管, 这里不折腾
    rcState.rows = r.ok ? await r.json() : [];
  } catch (_e) { rcState.rows = []; }           // 断网: 卡不亮 (回网再刷)
  renderHomeReceiptCard();
}

/** 首页待记卡: 有草稿才出现 (日历卡与流水之间), 点开截图记账层。 */
function renderHomeReceiptCard() {
  let card = document.getElementById("rc-card");
  if (!rcState.rows.length) {
    if (card) card.hidden = true;
    return;
  }
  if (!card) {
    card = document.createElement("button");
    card.type = "button";
    card.id = "rc-card";
    card.innerHTML = `<i class="rc-cam" aria-hidden="true"></i>
      <span class="rc-lbl"></span><span class="chev">›</span>`;
    card.addEventListener("click", () => pushView("receipts"));
    $("#hm-stats").after(card);
  }
  card.hidden = false;
  const n = rcState.rows.length;
  card.querySelector(".rc-lbl").textContent = `${n} 张支付截图待记`;
}

/** 截图记账层: 令牌卡 (快捷指令怎么配 + 换新) + 草稿列表 + 相册导入。 */
async function renderReceiptsView(target) {
  target.innerHTML = `
    <div class="rc-head">
      <h2>截图记账</h2>
      <p>iPhone 上新建一条快捷指令, 四个动作 (下面的网址一点就复制, 含你的
      令牌):</p>
      <ol class="rc-steps">
        <li><b>截取屏幕截图</b></li>
        <li><b>获取 URL 内容</b>:网址粘贴复制来的那条;方法 POST;展开
        「显示更多」→ 请求体「自定义」→ 加一个字段:名称 <code>image</code>,
        类型选「文件」, 值选上游的「截取的屏幕截图」</li>
        <li><b>获取词典值</b>:取上游「获取 URL 内容的结果」里的
        <code>notify</code></li>
        <li><b>显示通知</b>:内容选上游的「词典值」</li>
      </ol>
      <div class="rc-token-row">
        <code id="rc-url">…</code>
        <button type="button" class="rc-copy" id="rc-copy-url">复制网址</button>
      </div>
      <p class="rc-install-note">配完绑到 设置→辅助功能→触控→轻点背面→
      轻点两下。付完款双击背面: 类别认出来直接入账 (通知报金额), 没认出
      通知会说「打开账本点一下」。</p>
      <div class="rc-token-row">
        <code id="rc-token">…</code>
        <button type="button" class="rc-copy" id="rc-copy">复制令牌</button>
        <button type="button" class="rc-reset" id="rc-reset">换新</button>
      </div>
      <a class="rc-install" href="/bookkeeping/api/receipt-shortcut"
         download>试试直接下载快捷指令文件 (iOS 18 起多半被系统拒收, 拒了就照上面四步配)</a>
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
        `${location.origin}/bookkeeping/api/receipt?token=${body.token}`;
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
      <img class="rc-thumb" alt="截图" src="${esc(row.image_url)}">
      <div class="rc-mid">
        <b class="rc-amt">${row.amount ? `¥${Number(row.amount).toFixed(2)}` : "金额待填"}</b>
        <span class="rc-who">${esc(row.merchant || "商户待填")} ·
          ${when.getMonth() + 1}/${when.getDate()} ${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}</span>
      </div>
      <button type="button" class="rc-bin" aria-label="删除草稿">删</button>
      <span class="chev">›</span>`;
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

/** 草稿 → 记一笔: 预填金额/备注(商户)/日期时刻, 保存后收档。 */
function openReceiptSheet(row) {
  rcState.sheetReceiptId = row.id;
  const when = new Date(row.created_at);
  const date = `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, "0")}-${String(when.getDate()).padStart(2, "0")}`;
  const time = `${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}`;
  openSheet({
    id: null,                                  // 新账 (id 由 saveEntry 生成)
    kind: "expense", amount: row.amount || "",  // 0 (没认出) = 空着等手填
    category: "", tags: [],
    note: row.merchant, date, time,            // 商户进备注, 日期时刻跟截图
  });
}

/** saveEntry 落账后的收档钩 (amount-pad 调): 这笔记自草稿 → 收档 + 刷新。 */
function noteReceiptSaved() {
  const id = rcState.sheetReceiptId;
  if (!id) return;
  rcState.sheetReceiptId = null;
  fetch(`/bookkeeping/api/receipts/${id}/done`, { method: "POST" })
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

/** 放大看原图 (点缩略图): 全屏浮层, 点任意处收。 */
function showReceiptImage(row) {
  let layer = document.getElementById("rc-zoom");
  if (!layer) {
    layer = document.createElement("div");
    layer.id = "rc-zoom";
    layer.addEventListener("click", () => layer.remove());
    document.body.appendChild(layer);
  }
  layer.innerHTML = `<img alt="截图放大" src="${esc(row.image_url)}">`;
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
