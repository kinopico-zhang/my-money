"""记一笔 2.0 挖财层: 全屏滑升 + 深色键盘版式与行为链 —
test_bookkeeping_page_and_categories 顶 200 行硬上限的拆新文件。
键盘: 数字区 3 列 + 运算列 ÷×−＋ 立数字区右侧 (用户令「加减乘除要放在数字
键盘的右边」— 一轮收进上方细条/三轮立过左列, 四轮挪右; 挖财键盘没有运算
键, 计算器功能不丢) + 最右列 ⌫/再记/保存 (保存双高橘); 再记 = 存盘+金额
清零+层保持开着 (挖财实测 — 连记同一天/同类别不用回头), 保存 = 存盘+收层。"""
from pathlib import Path

_STATIC = Path(__file__).parent.parent / "app" / "bookkeeping" / "static"
_HTML = (_STATIC / "bookkeeping.html").read_text(encoding="utf-8")
_PAD_CSS = (_STATIC / "css" / "bookkeeping-amount-pad.css").read_text(encoding="utf-8")
_SHEET_CSS = (_STATIC / "css" / "bookkeeping-entry-sheet.css").read_text(encoding="utf-8")
_SHEET_JS = (_STATIC / "bookkeeping-entry-sheet.js").read_text(encoding="utf-8")
_PAD_JS = (_STATIC / "bookkeeping-amount-pad.js").read_text(encoding="utf-8")
_RC_JS = (_STATIC / "bookkeeping-receipts.js").read_text(encoding="utf-8")


def test_amount_pad_wacai_layout():
    """键盘版式 (2.0): 运算列 (÷×−＋ 沉一档立数字区右侧, 每行一枚) +
    数字 3 列 (十六轮翻小数字在上: 1-2-3 / 4-5-6 / 7-8-9; 十七轮底行
    0 单宽 + . 左移 + 末格等号) + 最右列 ⌫/再记/保存 — 保存双高橘
    (挖财 jz_theme_red); 深蓝灰键面压白字, 键缝底更深一档衬 1px 缝。
    原上方细条 (calc-strip) 三轮退役, 三轮左列四轮挪右。"""
    assert "calc-strip" not in _HTML and ".calc-strip" not in _PAD_CSS
    for k in ("back", "done", "7", "8", "9", "/", "4", "5",
              "6", "*", "1", "2", "3", "-", "0", ".", "+", "="):
        assert f'data-k="{k}"' in _HTML, f"键盘缺键 {k}"
    # 十六轮 (用户令「小数字在上大数字在下」): 数字行翻电话拨号盘序 —
    # 1-2-3 顶行 / 4-5-6 / 7-8-9 / 0. 底行; 运算列 ÷×−＋ 行序不动
    assert _HTML.index('data-k="1"') < _HTML.index('data-k="4"') \
        < _HTML.index('data-k="7"') < _HTML.index('data-k="0"')
    top_row = ('data-k="1">1</button><button type="button" class="k" data-k="2">2</button>'
               '<button type="button" class="k" data-k="3">3</button>'
               '<button type="button" class="k op" data-k="/">÷</button>')
    assert top_row in _HTML      # 顶行 = 1 2 3 ÷ (旧行序 7 8 9 防回魂)
    # 十七轮 (用户令「0 变小, 小数点左逸, 小数点的地方改成等号」): 0 退役
    # 双宽 (zero 类/跨列规则拆净), 底行 = 0 . = ＋ — 等号落数字区末格
    bot_row = ('<button type="button" class="k" data-k="0">0</button>'
               '<button type="button" class="k" data-k=".">.</button>'
               '<button type="button" class="k eq" data-k="=">=</button>')
    assert bot_row in _HTML
    assert 'class="k zero"' not in _HTML and "grid-column: span 2;" not in _PAD_CSS
    assert ".amt-pad .k.eq {" in _PAD_CSS \
        and "background: var(--steel-2);" in _PAD_CSS   # 等号与运算列同族沉一档
    # 十七轮 (用户令「不用时时显示等于几…点击等号再计算」): 实时预览牌退役,
    # 等号按下才把表达式收拢成结果落回金额栏; 算完落定 fresh (数字键重打,
    # 运算键接力 — 计算器惯例); 算不出抖金额栏
    assert 'btn.dataset.k === "="' in _PAD_JS \
        and 'input.value = String(Math.round(value * 100) / 100);' in _PAD_JS \
        and 'input.dataset.fresh = "1";' in _PAD_JS
    assert "amt-eq" not in _HTML and "amt-eq" not in _SHEET_CSS \
        and '$("#amt-eq")' not in _PAD_JS
    # 十六轮: 金额栏长串恒露尾 — amtTail 单源收口 (键按下/⌫/长按清空/再记
    # 清零/开层带旧账, 所有写入点都路过这里滚到最右)
    assert 'input.scrollLeft = input.scrollWidth;' in _PAD_JS
    assert 'data-k="again"' in _HTML           # 再记回来 (2.0 挖财右列: 存盘+清零+层保持)
    assert 'data-k="clear"' not in _HTML       # 清空改长按 ⌫ (键位清单随三轮从 page_and_categories 迁来)
    for op, label in (("/", "÷"), ("*", "×"), ("-", "−"), ("+", "＋")):
        assert f'<button type="button" class="k op" data-k="{op}">{label}</button>' in _HTML
    assert '<div class="pad-keys">' in _HTML
    assert "grid-template-columns: repeat(5, 1fr); gap: 1px;" in _PAD_CSS   # 3数字+运算+右功能
    assert ".amt-pad .k.op { grid-column: 4;" in _PAD_CSS    # 运算列钉第四列 (数字区右侧), 行自动随行序
    assert ".amt-pad .k.util { grid-column: 5; grid-row: 1;" in _PAD_CSS    # ⌫ 右列头
    assert ".amt-pad .k.again { grid-column: 5; grid-row: 2;" in _PAD_CSS   # 再记右列中
    assert ".amt-pad .k.done { grid-column: 5; grid-row: 3 / span 2; height: auto;" in _PAD_CSS
    #    ↑ 保存右列尾, 双高 (贴着 0/. 两行); 三键同吃右列 = 挖财键盘同款
    assert "background: var(--accent); color: var(--accent-ink);" in _PAD_CSS \
        and "background: var(--steel-3);" in _PAD_CSS     # 保存橘 / ⌫再记沉档
    assert "background: var(--steel-2); color: rgba(255,255,255,.8);" in _PAD_CSS
        # ↑ 运算列沉一档 (细条时代的矮键 32px/15px 随细条退役, 全高键 20px)


def test_entry_sheet_fullscreen_geometry():
    """记一笔 = 全屏层 (2.0): 底部滑升盖满屏 / 关 = 滑降 (推入层同款曲线);
    白底一路铺到 y=0 — iOS 顶带成「深色状态栏」观感 (亮色绕带总策略), 内容
    (把手) 钉在 --top-clear 之下; 底部浮层的圆角顶盖/软影/高度上限退役。
    类别格同批 6×4 常显 (2.0 四轮: 不滚, 就在页面上显示)。"""
    blk = _SHEET_CSS.split("#sheet {")[1].split("}")[0]    # #sheet 规则块本体
    assert "position: fixed; top: 0; bottom: 0; left: 0; right: 0;" in blk
    assert "transform: translateY(102%);" in blk \
        and "transition: transform .3s cubic-bezier(.32,.72,.35,1);" in blk
    assert "border-radius" not in blk and "box-shadow" not in blk \
        and "max-height" not in blk
    assert "padding: calc(var(--top-clear) + 4px) 0 2px;" in _SHEET_CSS
    #    ↑ 把手顶衬钉在带下 (全屏层自己填带, 内容不进带); 下滑关闭的把手
    tiles = _SHEET_CSS.split(".cat-tiles {")[1].split("}")[0]   # 类别格规则块本体
    assert "grid-template-columns: repeat(6, 1fr); gap: 6px 4px;" in tiles
    # 紧凑批 (2.0, 用户令「排布紧凑, 不要上下滚动的元素」): 整层 flex 竖排
    # 不再整层滚; 四轮类别格 6×4 常显 (行高 1fr 摊满剩余高, 溢出阀退役),
    # 键盘 sticky 吸底退役 (flex 列末位天然坐底)
    assert "display: flex; flex-direction: column;" in _SHEET_CSS \
        and "grid-auto-rows: 1fr; flex: 1; min-height: 0;" in tiles \
        and "overflow-y" not in tiles
    # 四轮 6×4: 六列收窄 + 真机上下安全区再吃一截 — 图标跟列宽/行高自适应
    # (container 立在格上, 100cqw - 8 = 列宽剩边 / 100cqh - 18 = 行高减
    # 名字行 13 + 井名间距 5; 40 兜底给不认 cqh 的老浏览器), 名字行高钉死
    # 13 缩水算式才对得上账
    adapt = "width: min(40px, calc(100cqw - 8px), calc(100cqh - 18px));"
    assert "container-type: size;" in _SHEET_CSS and adapt in _SHEET_CSS \
        and ".cat-tiles .tn { font-size: 11px; line-height: 13px;" in _SHEET_CSS \
        and "flex: none; z-index: 5;" in _PAD_CSS \
        and "position: sticky" not in _PAD_CSS


def test_again_key_chain_and_day_prefill():
    """行为链 (挖财实测): 再记 = saveEntry 过闸才动 (金额无效抖一下层不动) →
    编辑态归零 (下一笔是新账, 删除钮藏回) → 金额清零 (fresh 标记同清) → 周期
    面板回零 (规则跟着刚存的那笔走了, 这笔要不要周期重新说); 类别/备注/标签/
    时刻留着 (连记顺手)。日历点日 = openSheet(null, 该日): 日期 = 改账原值 >
    点的那天 > 今天。Esc (键鼠路, BACK=收层的桌面对应): 选层/备注浮层先收才
    轮到整层; 与推入层 Esc 同挂 document — 即刻拦住兄弟监听 (stopPropagation
    拦不住同节点)。"""
    assert 'else if (btn.dataset.k === "again") {' in _PAD_JS \
        and "resetCyclePanel(null);" in _PAD_JS \
        and 'delete input.dataset.fresh;' in _PAD_JS \
        and '$("#sheet-del").hidden = true;' in _PAD_JS
    #    ↑ 再记四件事: 存闸 → 编辑态归零 → 金额清零重打 → 周期回零
    assert "function openSheet(entry, dayPrefill)" in _SHEET_JS \
        and "(entry && entry.date) || dayPrefill || todayStr()" in _SHEET_JS
    assert 'ev.key !== "Escape" || $("#sheet").hidden' in _SHEET_JS \
        and "ev.stopImmediatePropagation();" in _SHEET_JS
    pick_sel = '"#cat-pick.on .cp-x, #when-pick.on .cp-x, ' \
               '#tag-pick.on .cp-x, #cyc-pick.on .cp-x"'
    assert pick_sel in _SHEET_JS    # 顶上的选层先收 (各带 .cp-x)


def test_receipt_save_syncs_before_filing():
    """草稿账的保存链 (1.18.17, 2026-12-21 三笔实案): 表单流收档是立即
    fetch, 上行同步却排在 1.2 秒聚批后 —— 保存后秒关 Web 视图 (快捷指令
    的 Web 视图自动收起) 把上行吞掉: 草稿收了档、账没上服务器、待记列
    表也不再显示, 两头空。修法 = 记自草稿的保存不走聚批: fileReceiptAfterSync
    立即 syncNow, 脏名单清了 (上行落地) 才 noteReceiptSaved 收档; 没落地
    草稿留待记, 网恢复重记不丢。服务端收档闸 (无账行 400) 在 receipt_api
    测试那头盖。"""
    assert "fileReceiptAfterSync(entry);" in _PAD_JS \
        and "scheduleSync();" in _PAD_JS          # 普通账照旧聚批
    # 草稿分支替换了直调收档 (老代码: scheduleSync 后立刻 noteReceiptSaved)
    pad_tail = _PAD_JS[_PAD_JS.index("if (rcState.sheetReceiptId) {"):]
    assert "noteReceiptSaved" not in pad_tail
    assert "async function fileReceiptAfterSync" in _RC_JS \
        and "await syncNow();" in _RC_JS \
        and "dirty.has(entry.id)" in _RC_JS \
        and "noteReceiptSaved(entry);" in _RC_JS
    # 升号防中间态缓存 (车机/iOS immutable 缓存坑: 改内容必升 ?v=)
    assert "bookkeeping-receipts.js?v=20" in _HTML \
        and "bookkeeping-amount-pad.js?v=17" in _HTML

