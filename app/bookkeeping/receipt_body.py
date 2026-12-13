"""截图收图的请求体解析 (1.18.0): JSON base64 / multipart 文件两态。

拆自 receipt_api (200 行帽按域分家)。multipart 是快捷指令 4 动作版的
直传路 —— 请求体选「自定义/文件」免变量插值 (未签名 .shortcut 被
iOS 18.7 拒导入后的主推形态); JSON 路兼容页内相册导入与旧快捷指令。"""
import base64
import binascii

from fastapi import HTTPException, Request

_MAX_IMAGE_BYTES = 6_500_000        # 截图上限 (≈ 截屏 2~3MB, 留足余量)


async def read_image(request: Request) -> bytes:
    """请求体里的图字节, 三形态按宽容度收:

    multipart 文件字段 (任意字段名, image 优先); multipart 文本字段
    (用户把 Base64 编码的文本误放表单字段时也认 —— 400 自述形态后
    排障不再靠猜); JSON 的 image 字段 (base64 宽容解码)。错误信息带
    实际收到的形态 (字段名/是否有文件), 通知里直接可读。"""
    content_type = request.headers.get("content-type", "")
    if content_type.startswith(("multipart/form-data",
                                "application/x-www-form-urlencoded")):
        form = await request.form()
        names = list(form)
        for key in ("image", *names):
            field = form.get(key)
            if field is not None and hasattr(field, "read"):
                return await field.read()
        for key in names:               # 全是文本字段: 第一个值当 base64 试
            value = form.get(key)
            if isinstance(value, str) and value:
                image = value.strip()
                if image.startswith("data:"):
                    image = image.split(",", 1)[-1]
                try:
                    return base64.b64decode(image)
                except (binascii.Error, ValueError):
                    break
        raise HTTPException(400, f"表单里没有图 (收到字段: {names or '空'}, "
                                 "请求体应选 JSON: 字段 image 的值放 "
                                 "Base64 编码的文本)")
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(400, "请求体不是 JSON 也不是表单 (请求体应选 "
                                 "JSON: 字段 image 的值放 Base64 编码的文本)"
                             ) from exc
    if not isinstance(payload, dict) or "image" not in payload:
        keys = list(payload) if isinstance(payload, dict) else "非对象"
        raise HTTPException(400, f"JSON 里没有 image 字段 (收到: {keys})")
    image = str(payload["image"]).strip()
    if image.startswith("data:"):
        image = image.split(",", 1)[-1]    # data:image/png;base64,xxxx
    try:
        return base64.b64decode(image)     # validate=False: 容 MIME 折行
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(400, "图不是合法的 base64") from exc


def decode_bytes(raw: bytes) -> tuple[bytes, str]:
    """原始字节 → (字节, 扩展名): PNG/JPEG 魔数认, 别的拒收; 超限 413。"""
    if len(raw) > _MAX_IMAGE_BYTES:
        raise HTTPException(413, "图太大了 (上限约 6MB)")
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return raw, ".png"
    if raw.startswith(b"\xff\xd8"):
        return raw, ".jpg"
    raise HTTPException(400, "只收截图 (PNG/JPEG)")
