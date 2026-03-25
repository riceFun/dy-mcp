"""抖音图集发布。"""

from __future__ import annotations

import logging
import json
import os
import random
import time

from .cdp import Page
from .errors import PublishError, TitleTooLongError, UploadTimeoutError
from .human import sleep_random
from .selectors import (
    ADD_MORE_BUTTON,
    DESC_INPUT,
    DRAFT_GIVE_UP,
    FILE_INPUT,
    IMAGE_PREVIEW,
    MUSIC_CARD,
    MUSIC_SELECT_TRIGGER,
    MUSIC_SIDESHEET,
    MUSIC_TAB_FAV,
    MUSIC_TAB_RECOMMEND,
    MUSIC_USE_BTN,
    PUBLISH_BUTTON,
    SAVE_PERM_DISALLOW_INPUT,
    SCHEDULE_DATE_INPUT,
    SCHEDULE_TIMED_INPUT,
    TAG_FIRST_ITEM,
    TAG_SUGGESTION,
    TAG_TOOLBAR_BUTTON,
    TITLE_INPUT,
    UPLOAD_AREA,
)
from .types import PublishAlbumContent
from .urls import POST_PAGE_URL_MARK, PUBLISH_IMAGE_URL

logger = logging.getLogger(__name__)

# 抖音图集标题最大字符数
TITLE_MAX_LEN = 20
# 描述 + 话题标签合计最大字符数（#tag 各算一个话题）
DESC_TAGS_MAX_LEN = 900
# 单次最多上传图片数
MAX_IMAGES = 35
# accept 属性明确的支持格式（不含 gif）
_ALLOWED_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def publish_album(page: Page, content: PublishAlbumContent) -> None:
    """发布图集（填写表单 + 点击发布）。"""
    fill_publish_form(page, content)
    click_publish_button(page)


def fill_publish_form(page: Page, content: PublishAlbumContent) -> None:
    """填写图集发布表单，不点击发布按钮。

    流程：
      1. 导航到上传页 → 上传图片
      2. 浏览器自动跳转到发布详情页（/content/post/image?...）
      3. 在详情页填写标题、描述、标签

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

    # 格式校验
    bad_fmt = [p for p in valid_paths if os.path.splitext(p)[1].lower() not in _ALLOWED_EXTS]
    if bad_fmt:
        raise PublishError(
            f"图片格式不支持（仅限 png/jpg/bmp/webp/tif）: {', '.join(bad_fmt)}"
        )

    # 大小校验（单张不超过 50MB）
    _MAX_SIZE = 50 * 1024 * 1024
    oversize = [p for p in valid_paths if os.path.getsize(p) > _MAX_SIZE]
    if oversize:
        raise PublishError(
            f"图片超过 50MB 限制: {', '.join(oversize)}"
        )

    # 数量校验
    if len(valid_paths) > MAX_IMAGES:
        raise PublishError(f"图片数量超出限制（最多 {MAX_IMAGES} 张，当前 {len(valid_paths)} 张）")

    if content.title and len(content.title) > TITLE_MAX_LEN:
        raise TitleTooLongError(str(len(content.title)), str(TITLE_MAX_LEN))

    # 描述 + 话题标签合计长度校验（空格/换行均计入）
    # 每个 tag 占：1(#) + len(tag) + 1(后置空格) = len+2
    # 若描述和 tag 同时存在，中间还有 1 个分隔空格
    tags_len = sum(len(t.lstrip("#")) + 2 for t in content.tags)
    sep = 1 if (content.desc and content.tags) else 0
    desc_tags_total = len(content.desc or "") + sep + tags_len
    if desc_tags_total > DESC_TAGS_MAX_LEN:
        raise PublishError(
            f"描述和话题标签合计字符数超出限制（最多 {DESC_TAGS_MAX_LEN} 字，当前 {desc_tags_total} 字）"
        )

    # Step 1：导航到上传页并上传图片（上传后浏览器自动跳转到详情页）
    _navigate_to_publish_page(page)
    sleep_random(1000, 1500)
    _upload_images(page, valid_paths)

    # Step 2：等待跳转到发布详情页
    _wait_for_post_page(page)

    # Step 3：在详情页填写表单
    if content.title:
        _fill_title(page, content.title)

    if content.desc:
        _fill_desc(page, content.desc, content.tags)
    elif content.tags:
        _fill_tags_only(page, content.tags)

    _set_save_permission(page, content.allow_download)
    _set_scheduled_time(page, content.scheduled_time)

    if content.music:
        _select_music(page, content.music)

    logger.info(
        "图集表单填写完成: title=%s, images=%d, tags=%d",
        content.title,
        len(valid_paths),
        len(content.tags),
    )


def click_publish_button(page: Page) -> None:
    """点击发布按钮。"""
    # 等待发布按钮出现（重连后页面可能还未就绪）
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        if page.has_element(PUBLISH_BUTTON):
            break
        time.sleep(0.5)

    clicked = page.evaluate(
        """
        (() => {
            // 策略1: 文本精确匹配"发布"（最可靠）
            const allBtns = document.querySelectorAll('button');
            for (const b of allBtns) {
                const text = b.textContent.trim();
                if (text === '发布' || text === '立即发布' || text === '确认发布') {
                    if (!b.disabled) {
                        b.click();
                        return 'clicked_by_text:' + text;
                    }
                }
            }

            // 策略2: class 含 primary- 且含 button-
            const btn = document.querySelector('button[class*="primary-"][class*="button-"]');
            if (btn && !btn.disabled) {
                btn.click();
                return 'clicked';
            }

            return 'not_found';
        })()
        """
    )

    if clicked == "not_found":
        if page.has_element(PUBLISH_BUTTON):
            page.click_element(PUBLISH_BUTTON)
        else:
            raise PublishError("未找到发布按钮")

    sleep_random(2000, 3000)
    logger.info("已点击发布按钮: %s", clicked)


# ========== 页面导航 ==========


def _navigate_to_publish_page(page: Page) -> None:
    """导航到抖音图文上传页，抑制 beforeunload 弹窗。"""
    # 抑制 beforeunload 弹窗：将 BeforeUnloadEvent.returnValue setter 变为 no-op
    # 这样页面设置 event.returnValue 时无效，Chrome 不会弹出"离开此网站？"对话框
    page.evaluate(
        """
        (() => {
            try {
                const desc = Object.getOwnPropertyDescriptor(
                    BeforeUnloadEvent.prototype, 'returnValue'
                );
                if (desc) {
                    Object.defineProperty(BeforeUnloadEvent.prototype, 'returnValue', {
                        ...desc,
                        set: function() {}
                    });
                }
            } catch (e) {}
            window.onbeforeunload = null;
        })()
        """
    )
    page.navigate(PUBLISH_IMAGE_URL)
    page.wait_for_load(timeout=30)
    sleep_random(2000, 3000)
    page.wait_dom_stable()
    # 如果上次有未发布的草稿，点击"放弃"以进入干净的上传页
    if page.has_element(DRAFT_GIVE_UP):
        page.click_element(DRAFT_GIVE_UP)
        logger.info("点击放弃上次草稿")
        sleep_random(800, 1200)
        page.wait_dom_stable()
    sleep_random(1000, 2000)


def _wait_for_post_page(page: Page, timeout: float = 60.0) -> None:
    """等待浏览器跳转到发布详情页（上传完成后自动跳转）。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        url = page.evaluate("location.href") or ""
        if POST_PAGE_URL_MARK in url:
            logger.info("已跳转到发布详情页: %s", url)
            # 等待详情页内容加载
            page.wait_for_load(timeout=15)
            sleep_random(1500, 2500)
            page.wait_dom_stable()
            return
        time.sleep(0.5)
    raise PublishError(f"等待发布详情页跳转超时（{timeout}s），请检查图片是否上传成功")


# ========== 图片上传 ==========


def _upload_images(page: Page, image_paths: list[str]) -> None:
    """上传图片列表。"""
    # 等待上传区域/file input 出现
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        if page.has_element(FILE_INPUT):
            break
        if page.has_element(UPLOAD_AREA):
            break
        time.sleep(0.5)

    if not page.has_element(FILE_INPUT):
        raise PublishError("未找到文件上传输入框，页面可能未完全加载或结构已变更")

    logger.info("上传 %d 张图片...", len(image_paths))
    try:
        page.set_file_input(FILE_INPUT, image_paths)
    except Exception as e:
        raise PublishError(f"图片上传失败: {e}") from e

    # 上传后等待页面跳转（由 _wait_for_post_page 处理），这里只做简单等待
    sleep_random(1000, 2000)


# ========== 表单填写 ==========


def _fill_title(page: Page, title: str) -> None:
    """填写标题（input[placeholder='添加作品标题']）。"""
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        if page.has_element(TITLE_INPUT):
            break
        time.sleep(0.5)

    if not page.has_element(TITLE_INPUT):
        logger.warning("未找到标题输入框，跳过标题填写")
        return

    page.click_element(TITLE_INPUT)
    sleep_random(200, 400)
    page.input_text(TITLE_INPUT, title)
    sleep_random(300, 500)
    logger.info("标题已填写: %s", title)


def _fill_desc(page: Page, desc: str, tags: list[str]) -> None:
    """填写描述（Slate.js contentEditable）并追加标签。"""
    if not page.has_element(DESC_INPUT):
        logger.warning("未找到描述输入框，跳过描述填写")
        return

    page.click_element(DESC_INPUT)
    sleep_random(300, 500)
    page.input_content_editable(DESC_INPUT, desc)
    sleep_random(500, 800)

    if tags:
        _input_tags(page, tags)

    logger.info("描述已填写")


def _fill_tags_only(page: Page, tags: list[str]) -> None:
    """无描述时只填写标签。"""
    if not page.has_element(DESC_INPUT):
        logger.warning("未找到描述/标签输入框，跳过标签填写")
        return

    page.click_element(DESC_INPUT)
    sleep_random(300, 500)
    _input_tags(page, tags)


def _input_tags(page: Page, tags: list[str]) -> None:
    """在描述框末尾输入话题标签。"""
    sleep_random(400, 600)
    # 用 JS 将光标定位到编辑器末尾（比按键更可靠）
    page.evaluate(
        f"""
        (() => {{
            const el = document.querySelector({json.dumps(DESC_INPUT)});
            if (!el) return;
            el.focus();
            const range = document.createRange();
            range.selectNodeContents(el);
            range.collapse(false);
            const sel = window.getSelection();
            sel.removeAllRanges();
            sel.addRange(range);
        }})()
        """
    )
    sleep_random(200, 300)

    for tag in tags:
        tag = tag.lstrip("#")
        _input_single_tag(page, tag)


def _input_single_tag(page: Page, tag: str) -> None:
    """输入单个话题标签并尝试选择联想第一项。"""
    # 优先点击 #添加话题 工具栏按钮触发联想（比直接打 # 更可靠）
    if page.has_element(TAG_TOOLBAR_BUTTON):
        page.click_element(TAG_TOOLBAR_BUTTON)
    else:
        page.type_text("#", delay_ms=0)
    sleep_random(300, 500)

    for char in tag:
        page.type_text(char, delay_ms=0)
        time.sleep(random.uniform(0.05, 0.12))

    # 等待联想列表，最多 3 秒
    deadline = time.monotonic() + 3.0
    clicked = False
    while time.monotonic() < deadline:
        time.sleep(0.4)
        if page.has_element(TAG_SUGGESTION) and page.has_element(TAG_FIRST_ITEM):
            page.click_element(TAG_FIRST_ITEM)
            logger.info("点击标签联想: #%s", tag)
            clicked = True
            break

    if not clicked:
        page.type_text(" ", delay_ms=0)
        logger.info("标签联想未出现，直接输入空格确认: #%s", tag)

    sleep_random(500, 800)


# ========== 发布设置 ==========


def _set_save_permission(page: Page, allow: bool) -> None:
    """设置保存权限（默认不允许）。"""
    if allow:
        return  # 默认已选"允许"，无需操作
    # 点击"不允许"label（JS 定位，避免 value='0' 跨区域歧义）
    clicked = page.evaluate(
        f"""
        (() => {{
            const input = document.querySelector({json.dumps(SAVE_PERM_DISALLOW_INPUT)});
            if (!input) return false;
            const label = input.closest('label');
            if (label) {{ label.click(); return true; }}
            return false;
        }})()
        """
    )
    if clicked:
        logger.info("保存权限: 不允许")
    else:
        logger.warning("未找到保存权限选项，跳过")


def _set_scheduled_time(page: Page, scheduled_time: str | None) -> None:
    """设置发布时间（None = 立即发布，字符串 = 定时发布，格式 yyyy-MM-dd HH:mm）。"""
    if not scheduled_time:
        return  # 默认立即发布

    # 点击"定时发布"label
    clicked = page.evaluate(
        f"""
        (() => {{
            const input = document.querySelector({json.dumps(SCHEDULE_TIMED_INPUT)});
            if (!input) return false;
            const label = input.closest('label');
            if (label) {{ label.click(); return true; }}
            return false;
        }})()
        """
    )
    if not clicked:
        logger.warning("未找到定时发布选项，跳过")
        return

    sleep_random(500, 800)

    # 等待日期输入框出现
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if page.has_element(SCHEDULE_DATE_INPUT):
            break
        time.sleep(0.3)

    if not page.has_element(SCHEDULE_DATE_INPUT):
        logger.warning("定时发布时间输入框未出现，跳过")
        return

    page.click_element(SCHEDULE_DATE_INPUT)
    sleep_random(200, 300)
    page.input_text(SCHEDULE_DATE_INPUT, scheduled_time)
    sleep_random(300, 500)
    page.press_key("Enter")
    # 等待 UI 更新（时间校验通过后发布按钮才可点击）
    sleep_random(2000, 3000)
    page.wait_dom_stable()
    logger.info("定时发布时间: %s", scheduled_time)


# ========== 音乐选择 ==========


def _select_music(page: Page, tab: str) -> None:
    """选择背景音乐。

    Args:
        tab: 'collect' = 收藏第一首，'recommend' = 推荐第一首。
    """
    # 点击"选择音乐"span 按钮
    if not page.has_element(MUSIC_SELECT_TRIGGER):
        logger.warning("未找到选择音乐按钮，跳过音乐选择")
        return

    page.click_element(MUSIC_SELECT_TRIGGER)
    sleep_random(800, 1200)

    # 等待侧边抽屉打开
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        if page.has_element(MUSIC_SIDESHEET):
            break
        time.sleep(0.3)

    if not page.has_element(MUSIC_SIDESHEET):
        logger.warning("音乐选择抽屉未打开，跳过音乐选择")
        return

    sleep_random(500, 800)

    # 切换到对应 tab
    tab_selector = MUSIC_TAB_FAV if tab == "collect" else MUSIC_TAB_RECOMMEND
    if page.has_element(tab_selector):
        page.click_element(tab_selector)
        sleep_random(800, 1200)
    else:
        logger.warning("未找到音乐 tab（%s），使用当前默认 tab", tab)

    # 等待音乐卡片加载
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        if page.has_element(MUSIC_CARD):
            break
        time.sleep(0.4)

    if not page.has_element(MUSIC_CARD):
        logger.warning("音乐列表未加载，跳过音乐选择")
        return

    # 先点击第一张卡片（触发 hover 状态），再等"使用"按钮出现
    page.click_element(MUSIC_CARD)
    sleep_random(400, 600)

    # 若点击后"使用"按钮还没出现，再补一次 mouseenter 事件
    if not page.has_element(MUSIC_USE_BTN):
        page.evaluate(
            f"""
            (() => {{
                const card = document.querySelector({json.dumps(MUSIC_CARD)});
                if (!card) return;
                ['mouseenter', 'mouseover', 'mousemove'].forEach(type =>
                    card.dispatchEvent(new MouseEvent(type, {{bubbles: true}}))
                );
            }})()
            """
        )
        sleep_random(400, 600)

    # 等待"使用"按钮出现
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        if page.has_element(MUSIC_USE_BTN):
            break
        time.sleep(0.3)

    if page.has_element(MUSIC_USE_BTN):
        page.click_element(MUSIC_USE_BTN)
        sleep_random(500, 800)
        logger.info("已选择音乐（tab=%s）", tab)
    else:
        logger.warning("未找到音乐使用按钮，跳过音乐选择")
