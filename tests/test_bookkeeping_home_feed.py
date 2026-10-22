"""连续流水批 (2026-10-22, 用户令「10月继续往下翻就应该是9月的明细, 顶栏
也要跟着变」): 账单流水是连续的 — 月界不打断, 从最新月一路铺到老。按月渐进
(生产库七千多笔全量直铺太重): 近底再铺一个月 (预拉带 900 与滚动监听同一趟
rAF), 只追加不回收; 跳远处先把月桶铺到 (ensureDepthTo)。顶栏月跟随滚动:
钉住态下钉线下露头的第一组定月 (组新→老排, bottom 单调升 — 二分), 滚回顶
冻结; 自家跳转带 800ms 豁免窗 (jumpGate), 展开态下只有用户拖 items 才收层。
数据半边 = buildFeed 顺着组一遍算月度小计与月桶 (feedMonths/feedByMon)。
点日跳组 + 月头进账单日历 + 行机器 (bindEntryList 住 boot) 的接线钉也住这
(跟跳组机器一伙)。"""
from pathlib import Path

_BASE = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"


def _static(name):
    return (_BASE / name).read_text(encoding="utf-8")


def test_home_feed_continuous_buckets():
    """数据半边: buildFeed 顺着日组一遍把月度小计 (feedMonths) 与月桶
    (feedByMon — 月 → 组列表) 都算出来; feedMons 是渐进铺的档位刻度
    (有数据的月, 新→老)。日组带 data-date (月跟随按组断月)。"""
    render = _static("bookkeeping-render.js")
    assert "let feedByMon = new Map();" in render \
        and "let feedMons = [];" in render \
        and "feedMons = [...feedMonths.keys()];" in render
    assert "const t = feedMonths.get(mon) || { expense: 0, income: 0 };" in render \
        and "let bucket = feedByMon.get(mon);" in render \
        and "if (!bucket) feedByMon.set(mon, bucket = []);" in render \
        and "bucket.push([date, items]);" in render
    assert '<div class="day-group" data-date="${date}">' in render


def test_home_feed_progressive_depth():
    """渐进铺: feedDepth = 已铺月桶数 (新→老数); renderHomeList 全量重铺保住
    深度不缩; deepenFeed 近底加深 — 最后一组露在视口底 +900px 内就再铺一个
    月 (只追加不回收, 不设哨兵观察器); ensureDepthTo 跳远处先把所在月桶
    (含) 铺齐。"""
    render = _static("bookkeeping-render.js")
    assert "let feedDepth = 0;" in render \
        and "function monGroupsHtml(mon) {" in render \
        and '(feedByMon.get(mon) || []).map(g => dayGroupHtml(...g)).join("");' in render
    relist = '$("#hf-list").innerHTML = feedMons.slice(0, feedDepth).map(monGroupsHtml).join("");'
    assert relist in render \
        and '$("#hf-empty").hidden = !!feedGroups.length;' in render
    near_bot = "if (!last || last.getBoundingClientRect().bottom >= innerHeight + 900) break;"
    assert "function deepenFeed() {" in render and near_bot in render \
        and 'list.insertAdjacentHTML("beforeend", monGroupsHtml(feedMons[feedDepth]));' in render
    assert "function ensureDepthTo(gi) {" in render \
        and "const mi = feedMons.indexOf(feedGroups[gi][0].slice(0, 7));" in render \
        and "while (feedDepth <= mi && feedDepth < feedMons.length) {" in render
    # 渐进跟着滚动走 (滚动监听同一趟 rAF 里加深), 不设哨兵观察器
    assert "IntersectionObserver" not in render


def test_home_feed_month_tracking():
    """顶栏月跟随滚动 (用户令「顶栏也要跟着变」): 钉住态下钉线下露头的
    第一组定月 — 组新→老排, bottom 单调升, 二分找第一个过线的; 月变了才
    重铺 (applyHomeMon), 滚回顶冻结 (只在钉住态跑)。自家跳转 (含展开层上
    切月) 带 800ms 豁免窗 — 展开态下只有用户拖 items 才收层。"""
    render = _static("bookkeeping-render.js")
    assert "function trackMon() {" in render \
        and 'const kids = $("#hf-list").children;' in render \
        and "const barB = peek.offsetTop + peek.offsetHeight;" in render \
        and "const mid = (lo + hi) >> 1;" in render \
        and "if (kids[mid].getBoundingClientRect().bottom > barB) hi = mid;" in render \
        and "else lo = mid + 1;" in render \
        and "const mon = kids[lo].dataset.date.slice(0, 7);" in render \
        and "if (mon !== homeMonth()) applyHomeMon(mon);" in render
    assert "let jumpGate = 0;" in render \
        and "jumpGate = Date.now() + 800;" in render \
        and "const mine = Date.now() < jumpGate;" in render \
        and "if (on && !mine) trackMon();" in render \
        and "if (calOpen && !mine) closeCal();" in render
    # 跳转复用点日判定: 找第一组不晚于所点的, 没账落最近的更早一组
    assert "function feedIndexFor(date) {" in render \
        and "let gi = feedGroups.findIndex(g => g[0] <= date);" in render


def test_home_feed_day_click_jump():
    """点日 = 流水跳到那天 (用户令「点击日历就下面列表要跟着跳转」): 找第一组
    不晚于所点的, 没账落最近的更早一组, 点在整月所有账前面落最早一组; 跳之前
    先把月桶铺到 (远月可能还没渐进到)。月头点开账单日历推入层 (想要 ‹ › 翻月/
    大日历走它 — 桌面端的切月路); 展开层那份点日/点月头带收层 (bindCalCard
    双份绑定)。行机器 = bindEntryList 绑 #hf-list (左滑删/点行直开编辑,
    住 boot — 装车序最后一位)。"""
    render = _static("bookkeeping-render.js")
    boot = _static("bookkeeping-boot.js")
    assert 'card.querySelector(".cal-title").addEventListener("click", () => {' in render \
        and 'pushView("bill-cal");' in render
    day_click = ('if (btn) {\n      if (dock) closeCal();\n'
                 '      jumpHomeDate(btn.dataset.date);\n    }')
    assert 'const btn = e.target.closest(".cal-day[data-date]");' in render \
        and day_click in render
    assert "function jumpHomeDate(date) {" in render \
        and "return gi < 0 ? feedGroups.length - 1 : gi;" in render \
        and "ensureDepthTo(gi);" in render \
        and 'el.scrollIntoView({ behavior: "smooth", block: "start" });' in render
    assert "openSheet(null, btn.dataset.date)" not in render   # 点日不再开记一笔
    assert 'bindEntryList($("#hf-list"));' in boot \
        and "bindEntryList(" not in render \
        and "IntersectionObserver" not in boot    # 懒加载哨兵退役
