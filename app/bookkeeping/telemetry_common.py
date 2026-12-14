"""遥测回传的公共落盘件 (1.8.145 拆出): 滚动 jsonl 追加。

viewport-doctor (1.8.10) 与 playback-doctor (1.8.145) 同一副配方: 一行
一事件、超 2MB 滚一份 (.jsonl.1) —— 抄两遍被 pylint 的重复码告警咬住,
抽成一处。"""
import json
from pathlib import Path
from typing import Any

LOG_LIMIT = 2 * 1024 * 1024     # 超 2MB 滚一份 (.jsonl.1), 别无限长


def append_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """把一批事件行追加进 jsonl, 超限先滚动 (路径的父目录顺手建好)。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > LOG_LIMIT:
        path.replace(path.with_suffix(".jsonl.1"))
    with path.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
