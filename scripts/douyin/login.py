"""登录管理：扫码登录、登录状态检查。"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time

from .cdp import Page
from .selectors import LOGIN_PAGE_MARK, LOGIN_STATUS, QRCODE_IMG
from .urls import LOGIN_URL

logger = logging.getLogger(__name__)

_QR_DIR = os.path.join(tempfile.gettempdir(), "dy-mcp")
_QR_FILE = os.path.join(_QR_DIR, "login_qrcode.png")


def check_login_status(page: Page) -> bool:
    """检查抖音创作者平台登录状态。

    Returns:
        True 已登录，False 未登录。
    """
    current_url = page.evaluate("location.href") or ""
    if "creator.douyin.com" not in current_url:
        page.navigate(LOGIN_URL)
        page.wait_for_load()

    # 等待页面稳定
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        if page.has_element(LOGIN_STATUS):
            return True
        if page.has_element(LOGIN_PAGE_MARK):
            return False
        time.sleep(0.3)

    # 通过 URL 判断（登录后通常跳转到 /creator-micro/home 或包含 content）
    current_url = page.evaluate("location.href") or ""
    return "login" not in current_url and "creator.douyin.com" in current_url


def fetch_qrcode(page: Page) -> tuple[bytes, bool]:
    """获取登录二维码。

    Returns:
        (png_bytes, already_logged_in)
        - 已登录: (b"", True)
        - 未登录: (png_bytes, False)
    """
    current_url = page.evaluate("location.href") or ""
    if "creator.douyin.com" not in current_url:
        page.navigate(LOGIN_URL)
        page.wait_for_load()

    # 检查是否已登录
    if page.has_element(LOGIN_STATUS):
        return b"", True

    # 等待二维码出现
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        if page.has_element(QRCODE_IMG):
            break
        time.sleep(0.5)

    if not page.has_element(QRCODE_IMG):
        # 尝试截取整个页面登录区域的二维码
        logger.warning("二维码 img 元素未找到，尝试截图整个登录区域")
        png_bytes = page.screenshot_element(LOGIN_PAGE_MARK, padding=20)
        if png_bytes:
            return png_bytes, False
        raise RuntimeError("未找到登录二维码，请确认抖音创作者平台已打开登录页面")

    # 从 img src 读取（data URL 或普通 URL）
    src = page.evaluate(
        f"document.querySelector({json.dumps(QRCODE_IMG)})?.src || ''"
    )

    if src and "base64," in src:
        import base64
        b64_str = src.split("base64,", 1)[1]
        return base64.b64decode(b64_str), False

    # 非 base64：截图二维码元素
    png_bytes = page.screenshot_element(QRCODE_IMG, padding=10)
    if not png_bytes:
        raise RuntimeError("二维码截图失败")
    return png_bytes, False


def _decode_qr_content(png_bytes: bytes) -> str | None:
    """通过 api.qrserver.com 解码二维码内容。"""
    import http.client

    boundary = "----DyQrBoundary"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="qr.png"\r\n'
        f"Content-Type: image/png\r\n\r\n"
    ).encode() + png_bytes + f"\r\n--{boundary}--\r\n".encode()

    try:
        conn = http.client.HTTPSConnection("api.qrserver.com", timeout=5)
        conn.request(
            "POST",
            "/v1/read-qr-code/",
            body=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        resp = conn.getresponse()
        if resp.status != 200:
            return None
        result = __import__("json").loads(resp.read().decode())
        data = result[0]["symbol"][0].get("data")
        return data if data else None
    except Exception:
        logger.debug("二维码解码失败")
        return None


def make_qrcode_url(png_bytes: bytes) -> tuple[str, str | None]:
    """生成二维码展示 URL。

    Returns:
        (image_url, qr_content_url)
    """
    import base64
    import urllib.parse

    qr_content = _decode_qr_content(png_bytes)
    if qr_content:
        image_url = (
            "https://api.qrserver.com/v1/create-qr-code/?size=300x300&data="
            + urllib.parse.quote(qr_content, safe="")
        )
        return image_url, qr_content

    b64 = base64.b64encode(png_bytes).decode()
    return "data:image/png;base64," + b64, None


def save_qrcode_to_file(png_bytes: bytes) -> str:
    """将二维码 PNG 字节保存到临时文件，返回文件路径。"""
    os.makedirs(_QR_DIR, exist_ok=True)
    with open(_QR_FILE, "wb") as f:
        f.write(png_bytes)
    logger.info("二维码已保存: %s", _QR_FILE)
    return _QR_FILE


def wait_for_login(page: Page, timeout: float = 120.0) -> bool:
    """等待扫码登录完成。

    Returns:
        True 登录成功，False 超时。
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if page.has_element(LOGIN_STATUS):
            logger.info("登录成功")
            return True
        # 也可以通过 URL 变化判断
        current_url = page.evaluate("location.href") or ""
        if "creator.douyin.com" in current_url and "login" not in current_url:
            logger.info("登录成功（URL 跳转检测）")
            return True
        time.sleep(0.5)
    return False
