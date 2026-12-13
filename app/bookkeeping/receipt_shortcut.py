"""生成用户的「双击记账」快捷指令文件 (.shortcut, 二进制 plist, 1.18.0)。

模板是离线产物 (python-shortcuts 库在构建机上生成后入库): 库不进运行
依赖 —— 模板是数据不是代码。端点按下载者的令牌 + 实际访问地址现替换
占位串后原样下发, 装完即用零配置。

生成时的两个坑 (留档): 库的变量插值正则只认 ASCII, 变量名全用 ASCII
(IMG/RESP/…); Python 3.13 移除了 plistlib.Data, 库的图标步要猴补丁。
未签名 .shortcut 导入时 iOS 会弹「不受信任的快捷指令」确认 (iOS 13~
17 走设置开关, 18 起导入时直接弹) —— 家庭自用, 一次确认完事。
"""
from plistlib import PlistFormat, dumps, loads
from pathlib import Path

_TEMPLATE_PATH = Path(__file__).resolve().parent / "receipt_shortcut.template.shortcut"
_PLACEHOLDER_URL = "https://placeholder.example"
_PLACEHOLDER_TOKEN = "PLACEHOLDER_TOKEN"


def build_shortcut(token: str, receipt_url: str) -> bytes:
    """烤出一份快捷指令: receipt_url 是收图端点全地址
    (https://域名:8500/bookkeeping/api/receipt)。模板里收图/确认两个
    文本动作共用同一前缀 (占位域名), 按前缀一并替换 —— 附件里的变量
    ({{RID}} 已是替换字符) 不受影响。"""
    if not receipt_url.endswith("/bookkeeping/api/receipt"):
        raise ValueError("receipt_url 应是收图端点全地址")
    base = receipt_url.removesuffix("/bookkeeping/api/receipt")
    data = loads(_TEMPLATE_PATH.read_bytes())
    _replace(data, _PLACEHOLDER_TOKEN, token)
    _replace(data, _PLACEHOLDER_URL, base)
    return dumps(data, fmt=PlistFormat.FMT_BINARY)


def _replace(obj: object, old: str, new: str) -> None:
    """递归替换 plist 树里所有字面字符串 (占位符 → 实值)。"""
    if isinstance(obj, str):
        return                     # str 不可原地换, 由容器层重写
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str) and old in value:
                obj[key] = value.replace(old, new)
            else:
                _replace(value, old, new)
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            if isinstance(value, str) and old in value:
                obj[i] = value.replace(old, new)
            else:
                _replace(value, old, new)
