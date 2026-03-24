"""抖音图集发布。"""

from __future__ import annotations

import json
import logging
import os
import random
import time

from .cdp import Page
from .errors import PublishError, TitleTooLongError, UploadTimeoutError
from .human import sleep_random
from .selectors import (
    ALBUM_TAB,
    DESC_INPUT,
    FILE_INPUT,
    IMAGE_PREVIEW,
    PUBLISH_BUTTON,
    TAG_FIRST_ITEM,
    TAG_INPUT,
    TAG_SUGGESTION,
    TITLE_INPUT,
    UPLOAD_PROGRESS,
)
from .types import PublishAlbumContent
from .urls import PUBLISH_IMAGE_URL

logger = logging.getLogger(__name__)

# 抖音图集标题最大字符数
TITLE_MAX_LEN = 55


def publish_album(page: Page, content: PublishAlbumContent) -> None:
    """发布图集（填写表单 + 点击发布）。"""
    fill_publish_form(page, content)
    click_publish_button(page)


def fill_publish_form(page: Page, content: PublishAlbumContent) -> None:
    """填写图集发布表单，不点击发布按钮。

    Raises:
        PublishError: 填写失败。
        UploadTimeoutError: 上传超时。
        TitleTooLongError: 标题超长。
    """
    if not content.image_paths:
        raise PublishError("图片不能为空")

    valid_paths = [p for p in content.image_paths if os.path.isabs(p) and os.path.exists(p)]
    if not valid_paths:
        raise PublishError("没有有效的图片文件，请使用绝对路径")

    if content.title and len(content.title) > TITLE_MAX_LEN:
        raise TitleTooLongError(str(len(content.title)), str(TITLE_MAX_LEN))

    # 导航到发布页
    _navigate_to_publish_page(page)

    # 切换到图集 TAB
    _click_album_tab(page)
    sleep_random(1000, 1500)

    # 上传图片
    _upload_images(page, valid_paths)

    # 填写标题
    if content.title:
        _fill_title(page, content.title)

    # 填写描述
    if content.desc:
        _fill_desc(page, content.desc, content.tags)
    elif content.tags:
        _fill_tags_only(page, content.tags)

    logger.info(
        "图集表单填写完成: title=%s, images=%d, tags=%d",
        content.title,
        len(valid_paths),
        len(content.tags),
    )


def click_publish_button(page: Page) -> None:
    """点击发布按钮。"""
    # 尝试找到发布按钮
    clicked = page.evaluate(
        """
        (() => {
            // 策略1: 精确选择器
            const btn = document.querySelector('button[class*="publish"], div[class*="publish-btn"] button');
            if (btn && !btn.disabled) {
                btn.click();
                return 'clicked';
            }

            // 策略2: 文本匹配
            const allBtns = document.querySelectorAll('button');
            for (const b of allBtns) {
                const text = b.textContent.trim();
                if (text === '发布' || text === '立即发布' || text === '确认发布') {
                    if (!b.disabled) {
                        b.click();
                        return 'clicked_by_text';
                    }
                }
            }
            return 'not_found';
        })()
        """
    )

    if clicked == "not_found":
        # 最后尝试选择器
        if page.has_element(PUBLISH_BUTTON):
            page.click_element(PUBLISH_BUTTON)
        else:
            raise PublishError("未找到发布按钮")

    sleep_random(2000, 3000)
    logger.info("已点击发布按钮")


# ========== 页面导航 ==========


def _navigate_to_publish_page(page: Page) -> None:
    """导航到抖音图文发布页。"""
    page.navigate(PUBLISH_IMAGE_URL)
    page.wait_for_load(timeout=30)
    sleep_random(2000, 3000)
    page.wait_dom_stable()
    sleep_random(1000, 2000)


def _click_album_tab(page: Page) -> None:
    """切换到图集/图文 TAB。

    抖音发布页默认是视频上传，需要切换到图集模式。
    """
    # 尝试通过文本找到图集/图文 TAB
    clicked = page.evaluate(
        """
        (() => {
            const tabTexts = ['图集', '图文', '上传图片'];
            const allEls = document.querySelectorAll('li, div[class*="tab"], span[class*="tab"]');
            for (const el of allEls) {
                const text = el.textContent.trim();
                if (tabTexts.includes(text)) {
                    const rect = el.getBoundingClientRect();
                    if (rect.width > 0 && rect.height > 0) {
                        el.click();
                        return 'clicked:' + text;
                    }
                }
            }
            return 'not_found';
        })()
        """
    )

    if "not_found" in str(clicked):
        # 尝试通用选择器
        if page.has_element(ALBUM_TAB):
            # 找到第二个 tab（通常是图集）
            tab_count = page.get_elements_count(ALBUM_TAB)
            if tab_count >= 2:
                page.evaluate(
                    f"""
                    (() => {{
                        const tabs = document.querySelectorAll({json.dumps(ALBUM_TAB)});
                        if (tabs[1]) tabs[1].click();
                    }})()
                    """
                )
            else:
                page.click_element(ALBUM_TAB)
        else:
            logger.warning("未找到图集 TAB，当前页面可能已是图集模式或 TAB 结构已变更")
    else:
        logger.info("已切换到: %s", clicked)


# ========== 图片上传 ==========


def _upload_images(page: Page, image_paths: list[str]) -> None:
    """上传图片列表。"""
    # 等待文件输入框出现
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        if page.has_element(FILE_INPUT):
            break
        time.sleep(0.5)

    if not page.has_element(FILE_INPUT):
        raise PublishError("未找到文件上传输入框")

    logger.info("上传 %d 张图片...", len(image_paths))

    # 一次性上传所有图片（抖音支持多选）
    try:
        page.set_file_input(FILE_INPUT, image_paths)
    except Exception as e:
        raise PublishError(f"图片上传失败: {e}") from e

    # 等待上传完成
    _wait_for_upload_complete(page, len(image_paths))


def _wait_for_upload_complete(page: Page, expected_count: int, timeout: float = 120.0) -> None:
    """等待图片上传完成。"""
    start = time.monotonic()

    # 先等待进度条消失
    sleep_random(1000, 2000)
    page.wait_for_element_gone(UPLOAD_PROGRESS, timeout=60.0)

    # 再检查预览图数量
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        count = page.get_elements_count(IMAGE_PREVIEW)
        if count >= expected_count:
            logger.info("图片上传完成: %d 张", count)
            return
        elapsed = time.monotonic() - start
        logger.debug("等待上传: 已有 %d/%d 张 (%.0fs)", count, expected_count, elapsed)
        sleep_random(1000, 1500)

    count = page.get_elements_count(IMAGE_PREVIEW)
    if count == 0:
        raise UploadTimeoutError(f"图片上传超时（{timeout}s），未检测到任何预览图")
    logger.warning("上传超时，但已有 %d/%d 张，继续后续步骤", count, expected_count)


# ========== 表单填写 ==========


def _fill_title(page: Page, title: str) -> None:
    """填写标题。"""
    if not page.has_element(TITLE_INPUT):
        logger.warning("未找到标题输入框，跳过标题填写")
        return

    page.click_element(TITLE_INPUT)
    sleep_random(200, 400)
    page.input_text(TITLE_INPUT, title)
    sleep_random(300, 500)
    logger.info("标题已填写: %s", title)


def _fill_desc(page: Page, desc: str, tags: list[str]) -> None:
    """填写描述并追加标签。"""
    desc_selector = _find_desc_element(page)
    if not desc_selector:
        logger.warning("未找到描述输入框，跳过描述填写")
        return

    page.click_element(desc_selector)
    sleep_random(200, 400)

    # 判断是 contentEditable 还是普通 textarea
    is_editable = page.evaluate(
        f"document.querySelector({json.dumps(desc_selector)})?.contentEditable === 'true'"
    )

    if is_editable:
        page.input_content_editable(desc_selector, desc)
    else:
        page.input_text(desc_selector, desc)

    sleep_random(500, 800)

    # 追加标签
    if tags:
        _input_tags(page, desc_selector, tags)

    logger.info("描述已填写")


def _fill_tags_only(page: Page, tags: list[str]) -> None:
    """无描述时只填写标签（点击描述框后直接输入标签）。"""
    desc_selector = _find_desc_element(page)
    if not desc_selector:
        logger.warning("未找到描述/标签输入框，跳过标签填写")
        return

    page.click_element(desc_selector)
    sleep_random(300, 500)
    _input_tags(page, desc_selector, tags)


def _find_desc_element(page: Page) -> str | None:
    """查找描述输入框选择器。"""
    candidates = [
        "div[class*='desc-input']",
        "div[class*='caption']",
        "textarea[placeholder*='描述']",
        "textarea[placeholder*='添加描述']",
        "div[contenteditable='true']",
        "div[class*='editor'][contenteditable='true']",
    ]
    for sel in candidates:
        if page.has_element(sel):
            return sel
    return None


def _input_tags(page: Page, desc_selector: str, tags: list[str]) -> None:
    """在描述框末尾输入话题标签。"""
    sleep_random(500, 800)

    # 将光标移到末尾
    for _ in range(5):
        page.press_key("ArrowDown")
        time.sleep(0.02)

    for tag in tags:
        tag = tag.lstrip("#")
        _input_single_tag(page, tag)


def _input_single_tag(page: Page, tag: str) -> None:
    """输入单个话题标签。"""
    # 输入 #
    page.type_text("#", delay_ms=0)
    sleep_random(300, 500)

    # 逐字输入标签
    for char in tag:
        page.type_text(char, delay_ms=0)
        time.sleep(random.uniform(0.05, 0.12))

    # 等待联想出现并点击第一项
    deadline = time.monotonic() + 3.0
    clicked = False
    while time.monotonic() < deadline:
        time.sleep(0.4)
        if page.has_element(TAG_SUGGESTION):
            if page.has_element(TAG_FIRST_ITEM):
                page.click_element(TAG_FIRST_ITEM)
                logger.info("点击标签联想: #%s", tag)
                clicked = True
                break

    if not clicked:
        # 无联想时按空格或 Enter 确认
        page.type_text(" ", delay_ms=0)
        logger.info("标签联想未出现，直接输入空格: #%s", tag)

    sleep_random(500, 800)
