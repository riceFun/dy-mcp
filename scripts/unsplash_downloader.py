"""Unsplash 图片下载器（CDP 浏览器自动化）。

用 Chrome 打开 Unsplash 搜索页，从渲染后的 DOM 提取图片 URL 并下载。
自动从 data/landmarks.json 中轮询未搜索过的地标，空结果自动跳过。
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

import requests

from douyin.human import sleep_random

logger = logging.getLogger(__name__)

DEFAULT_OUTPUT_DIR = str(Path(__file__).parent.parent / "data" / "unsplash")
UNSPLASH_SEARCH_BASE = "https://unsplash.com/s/photos"

# data/landmarks.json 路径（相对于项目根）
_LANDMARKS_FILE = str(Path(__file__).parent.parent / "data" / "landmarks.json")

# 空结果页特征
_EMPTY_STATE_SELECTOR = "div[class*='emptyStateContainer']"

# 提取免费图片 URL 的 JS（跳过 Unsplash+ 付费图片）
_EXTRACT_JS = """
(() => {
    const figures = document.querySelectorAll('figure[data-testid="asset-grid-masonry-figure"]');
    const result = [];
    for (const fig of figures) {
        const dl = fig.querySelector('a[data-testid="non-sponsored-photo-download-button"]');
        if (!dl || !dl.href) continue;
        result.push(dl.href);
    }
    return result;
})()
"""


# ========== landmarks.json 读写 ==========


def load_landmarks() -> list[dict]:
    with open(_LANDMARKS_FILE, encoding="utf-8") as f:
        return json.load(f)["landmarks"]


def save_landmarks(landmarks: list[dict]) -> None:
    with open(_LANDMARKS_FILE, "w", encoding="utf-8") as f:
        json.dump({"landmarks": landmarks}, f, ensure_ascii=False, indent=2)


def next_unsearched(landmarks: list[dict]) -> dict | None:
    """返回第一个未搜索过的地标，全部搜索完返回 None。"""
    for lm in landmarks:
        if not lm.get("searched", False):
            return lm
    return None


def next_unpublished(landmarks: list[dict]) -> dict | None:
    """返回第一个已下载图片但未发布的地标（searched=True, published=False）。"""
    for lm in landmarks:
        if lm.get("searched", False) and not lm.get("published", False):
            return lm
    return None


def mark_searched(landmarks: list[dict], slug: str) -> None:
    for lm in landmarks:
        if lm["slug"] == slug:
            lm["searched"] = True
            return


def mark_published(landmarks: list[dict], slug: str) -> None:
    """标记地标为已发布。"""
    for lm in landmarks:
        if lm["slug"] == slug:
            lm["published"] = True
            return


# ========== 页面操作 ==========


def _has_empty_state(page) -> bool:
    """检测 Unsplash 无结果页面。"""
    return page.has_element(_EMPTY_STATE_SELECTOR)


def _collect_image_urls(page, needed: int, max_scrolls: int = 20) -> list[str]:
    """滚动页面直到收集到足够数量的图片 URL。"""
    collected: list[str] = []
    seen: set[str] = set()

    for _ in range(max_scrolls):
        urls = page.evaluate(_EXTRACT_JS)
        if isinstance(urls, list):
            for u in urls:
                if u not in seen:
                    collected.append(u)
                    seen.add(u)

        if len(collected) >= needed:
            break

        page.scroll_to_bottom()
        sleep_random(1500, 2500)

    return collected[:needed]


def _download_one(url: str, output_dir: str, slug: str, index: int, lm_index: int) -> str:
    """下载单张图片，返回本地绝对路径。"""
    slug_dir = os.path.join(output_dir, f"{lm_index}-{slug}")
    os.makedirs(slug_dir, exist_ok=True)
    filepath = os.path.join(slug_dir, f"{index:03d}.jpg")  # 下载后转 webp

    resp = requests.get(
        url,
        timeout=60,
        stream=True,
        headers={
            "Referer": "https://unsplash.com/",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        },
    )
    resp.raise_for_status()

    with open(filepath, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)

    # 转换为 WebP
    from PIL import Image
    webp_path = filepath.replace(".jpg", ".webp")
    with Image.open(filepath) as img:
        img.save(webp_path, "WEBP", quality=85, method=6)
    os.remove(filepath)
    filepath = webp_path

    logger.info("已下载 [%d]: %s", index, filepath)
    return filepath


# ========== 主入口 ==========


def download_from_unsplash(
    host: str = "127.0.0.1",
    port: int = 9222,
    url: str = "",
    count: int = 5,
    output_dir: str = DEFAULT_OUTPUT_DIR,
) -> dict:
    """
    连接 Chrome，下载图片。

    - 若指定 url：直接从该 URL 下载。
    - 若未指定 url：从 landmarks.json 自动选取下一个未搜索地标。

    返回:
        {
            "paths": [...],
            "landmark": {"slug": ..., "display": ...} | None,
            "skipped": [...],   # 空结果跳过的地标列表
        }
    """
    from chrome_launcher import ensure_chrome, has_display
    from douyin.cdp import Browser

    if not ensure_chrome(port=port, headless=not has_display()):
        raise RuntimeError("无法启动 Chrome，请检查 Chrome 是否已安装")

    browser = Browser(host=host, port=port)
    browser.connect()

    os.makedirs(output_dir, exist_ok=True)

    skipped: list[str] = []
    target_landmark: dict | None = None

    if url:
        # 直接使用指定 URL
        page = browser.new_page(url)
        try:
            page.wait_for_load(timeout=30)
            sleep_random(2000, 3000)
            if _has_empty_state(page):
                raise RuntimeError(f"该页面没有搜索结果: {url}")
            image_urls = _collect_image_urls(page, count)
        finally:
            browser.close()
    else:
        # 从 landmarks.json 自动选取，空结果自动跳过
        landmarks = load_landmarks()
        image_urls = []

        while True:
            lm = next_unsearched(landmarks)
            if lm is None:
                save_landmarks(landmarks)
                raise RuntimeError("所有地标均已搜索完毕，请重置 landmarks.json 中的 searched 标识")

            search_url = f"{UNSPLASH_SEARCH_BASE}/{lm['slug']}"
            logger.info("搜索地标: %s → %s", lm["display"], search_url)

            page = browser.new_page(search_url)
            try:
                page.wait_for_load(timeout=30)
                sleep_random(2000, 3000)

                if _has_empty_state(page):
                    logger.info("无结果，跳过: %s", lm["display"])
                    skipped.append(lm["display"])
                    mark_searched(landmarks, lm["slug"])
                    save_landmarks(landmarks)
                    continue

                image_urls = _collect_image_urls(page, count)
                target_landmark = lm
                break
            finally:
                browser.close()
                browser = Browser(host=host, port=port)
                browser.connect()

        mark_searched(landmarks, target_landmark["slug"])
        save_landmarks(landmarks)
        browser.close()

    # 下载图片
    slug = (target_landmark["slug"] if target_landmark else "unsplash")
    lm_index = (target_landmark.get("index", 0) if target_landmark else 0)
    paths: list[str] = []
    for i, img_url in enumerate(image_urls):
        try:
            path = _download_one(img_url, output_dir, slug, i + 1, lm_index)
            paths.append(path)
        except Exception as e:
            logger.warning("第 %d 张下载失败: %s", i + 1, e)
        if i < len(image_urls) - 1:
            time.sleep(0.5)

    return {"paths": paths, "landmark": target_landmark, "skipped": skipped}
