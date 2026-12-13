"""截图收图的请求体解析 (1.18.0): JSON base64 / multipart 文件两态。

拆自 receipt_api (200 行帽按域分家)。multipart 是快捷指令 4 动作版的
直传路 —— 请求体选「自定义/文件」免变量插值 (未签名 .shortcut 被
iOS 18.7 拒导入后的主推形态); JSON 路兼容页内相册导入与旧快捷指令。"""
import base64
import binascii

from fastapi import HTTPException, Request

_MAX_IMAGE_BYTES = 6_500_000        # 截图上限 (≈ 截屏 2~3MB, 留足余量)


async def read_image(request: Request) -> bytes:
    """请求体里的图字节: multipart 的 image 文件字段 (快捷指令直传) 或
    JSON 的 image 字段 (base64 宽容解码)。"""
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        upload = form.get("image")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(400, "multipart 里没找到 image 文件字段")
        raw: bytes = await upload.read()
        return raw
    try:
        payload = await request.json()
        image = str(payload.get("image", "")).strip()
    except ValueError as exc:
        raise HTTPException(400, "请求体不是 JSON 也不是文件") from exc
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
