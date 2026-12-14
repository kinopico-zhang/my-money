"""1.11.0/1.11.1 同步条改 transient 的钉子: ①无常驻 — 条子定在顶上盖内容,
平时收在顶沿外; ②主页下拉到头 (橡皮筋) = 手动同步口, 只认主页本体的起手;
③「已同步」后的时间改客户端本地的钟 (游标 lastSync 照旧服务器钟, 两码事);
④1.11.1 亮条只归下拉 — 进页/联网恢复/定时器全静默, 问题态 (离线/没连上)
降为 hush 弱化样式钉住, 问题解除自己收 (不闪「已同步」)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name):
    return (_BASE / name).read_text(encoding="utf-8")


def test_sync_strip_transient_css():
    """条子改 fixed 盖内容 (不占文档流): 平时 translateY(-101%) 收在顶沿外
    (101% 连底边线一起带走), .show 滑下; z 68 压推入层 (65) 让位记一笔弹层
    (70); 2.0 导航重排批起顶衬归钉顶顶栏 (常驻白底) + main 自垫顶 — 蓝封面
    退役, 浅底 + 系统黑带成「深色状态栏条」观感 (报表/我的页同一副); 条子
    2.0 换自足深色 toast 脸 (页面亮色后压暗蒙层仍是最稳的对比路); hush
    弱化档: 小一号再打六折 (1.11.1 问题态专用)。"""
    css = _static("css/bookkeeping-page.css")
    assert "position: fixed; top: 0; left: 0; right: 0; z-index: 68;" in css
    assert "transform: translateY(-101%);" in css
    assert ".sync-strip.show { transform: translateY(0); }" in css
    assert ".sync-strip.hush { font-size: 10.5px; opacity: .62; }" in css
    # 顶衬路 (导航重排批): 顶栏常驻白底钉顶, main 自垫顶让位 (封面退役)
    main = css.split("main {")[1].split("}")[0]
    assert "padding: calc(var(--top-clear) + 46px) 16px" in main
    assert ".cover {" not in css and "--cover-1" not in css   # 蓝封面拆净别回魂


def test_sync_strip_quiet_unless_pulled():
    """亮条窗口只有下拉一个入口 (1.11.1): syncNow(true, …) 全库只此一唤
    (手势里), 进页/联网恢复都走无参静默; 静默重试起手不 render (钉住的
    「没连上」不闪), 结果落定才在 finally 画; 问题态 hush 弱化钉住; 成功后
    syncedAt 落客户端钟并持久化 (游标照旧服务器钟); 退场闸到点先摘 .show
    再重判。1.18.15 服务器为准: 打开/回前台/下拉整本对账 (游标清零拿
    全本 + 清鬼), 例行轮 (联网/定时/记完一笔) 照旧增量。"""
    js = _static("bookkeeping-sync.js")
    assert js.count("syncNow(true, true)") == 1  # 唯一亮条入口: 下拉手势 (整本)
    assert "async function syncNow(show, full) {" in js
    assert "let syncShown = false;" in js and "let stripHideTimer = null;" in js
    assert 'let syncedAt = Number(loadLS("bk-synced-at", "0")) || 0;' in js
    assert "syncedAt = Date.now();" in js and 'saveLS("bk-synced-at"' in js
    assert "lastSync = data.server_now;" in js      # 游标照旧服务器钟 (两码事)
    assert 'strip.classList.remove("show");' in js  # 退场闸摘的是 .show
    assert "if (syncShown) renderSyncStrip();" in js  # 静默起手不亮「同步中…」
    assert 'if (pin && !loud) strip.classList.add("hush");' in js  # 问题态弱化
    # 整本对账机器 (1.18.15): fullDue 排队 (并发吞/断网吞不丢, 失败补),
    # 整本轮清鬼 (全本里没有的本地行 = 服务器不认)
    assert "let fullDue = false;" in js
    assert "const goFull = fullDue;" in js and "if (goFull) lastSync = null;" in js
    assert "if (goFull) {   // 整本轮清鬼 (服务器为准): 全本里没有的本地行逐出" in js
    assert "fullDue = goFull;" in js and "if (fullDue) syncNow();" in js
    assert "if (!document.hidden) syncNow(false, true);" in js  # 回前台整本
    merge = _static("bookkeeping-merge.js")
    assert "function dropGhostEntries(" in merge
    assert "syncNow(false, true);" in _static("bookkeeping-boot.js")  # 启动整本
    assert 'addEventListener("online", () => syncNow());' in js  # 联网恢复静默
    html = _static("bookkeeping.html")
    assert "bookkeeping-sync.js?v=11" in html and "bookkeeping-boot.js?v=19" in html \
        and "css/bookkeeping-page.css?v=76" in html


def test_pull_to_sync_gesture():
    """下拉手势: 只认主页本体 (main) 的起手 + 起手那刻已在顶 (scrollY <= 0 —
    页面中途滚到顶的接力不算); 拖动中过 70 即触发 (拉丝的同时条子滑下报
    「同步中…」), 一触只发一次; passive 监听 (不拦系统橡皮筋)。层/弹层/
    弹框里的起手 closest 不中, 天然不参与 (日历胶囊批次 3 退役, 起手只剩
    main — 主页批次 3 后就封面/快捷行/日历卡三段, 全在 main 里)。"""
    js = _static("bookkeeping-sync.js")
    assert "let pullY = null;" in js and "let pullFired = false;" in js
    assert 'e.target.closest("main") && window.scrollY <= 0' in js
    assert "e.touches[0].clientY - pullY > 70) { pullFired = true; syncNow(true, true); }" in js
    assert "{ passive: true });" in js
