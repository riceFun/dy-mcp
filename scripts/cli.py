"""统一 CLI 入口。

全局选项: --host, --port
输出: JSON（ensure_ascii=False）
退出码: 0=成功, 1=未登录, 2=错误
"""

from __future__ import annotations

import argparse
import contextlib
import json
import logging
import os
import sys
import tempfile


def _session_tab_file(port: int) -> str:
    return os.path.join(tempfile.gettempdir(), "dy-mcp", f"session_tab_{port}.txt")


def _login_tab_file(port: int) -> str:
    return os.path.join(tempfile.gettempdir(), "dy-mcp", f"login_tab_{port}.txt")


def _save_login_tab(target_id: str, port: int) -> None:
    path = _login_tab_file(port)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(target_id)


def _load_login_tab(port: int) -> str | None:
    with contextlib.suppress(FileNotFoundError):
        data = open(_login_tab_file(port)).read().strip()
        return data or None
    return None


def _clear_login_tab(port: int) -> None:
    with contextlib.suppress(FileNotFoundError):
        os.remove(_login_tab_file(port))


def _save_session_tab(target_id: str, port: int) -> None:
    path = _session_tab_file(port)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(target_id)


def _load_session_tab(port: int) -> str | None:
    with contextlib.suppress(FileNotFoundError):
        data = open(_session_tab_file(port)).read().strip()
        return data or None
    return None


def _clear_session_tab(port: int) -> None:
    with contextlib.suppress(FileNotFoundError):
        os.remove(_session_tab_file(port))


# Windows 控制台强制 UTF-8
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("dy-cli")


def _output(data: dict, exit_code: int = 0) -> None:
    """输出 JSON 并退出。"""
    print(json.dumps(data, ensure_ascii=False, indent=2))
    sys.exit(exit_code)


def _open_file_if_display(path: str) -> None:
    """有桌面环境时用系统默认程序打开文件。"""
    from chrome_launcher import has_display

    if not has_display():
        return

    import platform
    import subprocess

    try:
        system = platform.system()
        if system == "Windows":
            os.startfile(path)
        elif system == "Darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        logger.debug("无法自动打开文件: %s", path)


def _connect(args: argparse.Namespace):
    """连接到 Chrome 并返回 (browser, page)，优先复用上次 tab。"""
    from chrome_launcher import ensure_chrome, has_display
    from douyin.cdp import Browser

    if not ensure_chrome(port=args.port, headless=not has_display()):
        _output(
            {"success": False, "error": "无法启动 Chrome，请检查 Chrome 是否已安装"},
            exit_code=2,
        )

    browser = Browser(host=args.host, port=args.port)
    browser.connect()

    saved_id = _load_session_tab(args.port)
    if saved_id:
        page = browser.get_page_by_target_id(saved_id)
        if page:
            logger.debug("复用会话 tab: %s", saved_id)
            _save_session_tab(page.target_id, args.port)
            return browser, page
        logger.warning("会话 tab (target_id=%s) 已失效，重新获取", saved_id)

    page = browser.get_or_create_page()
    _save_session_tab(page.target_id, args.port)
    return browser, page


def _connect_saved_tab(args: argparse.Namespace):
    """连接到登录流程中记录的 tab。"""
    from chrome_launcher import ensure_chrome, has_display
    from douyin.cdp import Browser

    if not ensure_chrome(port=args.port, headless=not has_display()):
        _output({"success": False, "error": "无法连接到 Chrome"}, exit_code=2)

    browser = Browser(host=args.host, port=args.port)
    browser.connect()

    target_id = _load_login_tab(args.port)
    if target_id:
        page = browser.get_page_by_target_id(target_id)
        if page:
            return browser, page

    page = browser.get_existing_page()
    if not page:
        _output(
            {"success": False, "error": "未找到已打开的登录页面，请重新执行登录前置步骤"},
            exit_code=2,
        )
    return browser, page


def _connect_existing(args: argparse.Namespace):
    """连接到 Chrome 并复用已有页面（用于分步发布的后续步骤）。"""
    from chrome_launcher import ensure_chrome, has_display
    from douyin.cdp import Browser

    if not ensure_chrome(port=args.port, headless=not has_display()):
        _output({"success": False, "error": "无法连接到 Chrome"}, exit_code=2)

    browser = Browser(host=args.host, port=args.port)
    browser.connect()
    page = browser.get_existing_page()
    if not page:
        _output(
            {"success": False, "error": "未找到已打开的页面，请先执行 fill-album"},
            exit_code=2,
        )
    return browser, page


# ========== 子命令实现 ==========


def cmd_check_login(args: argparse.Namespace) -> None:
    """检查登录状态，未登录时自动获取二维码。"""
    from douyin.login import fetch_qrcode, make_qrcode_url, save_qrcode_to_file

    browser, page = _connect(args)
    try:
        png_bytes, already = fetch_qrcode(page)
        if already:
            _output({"logged_in": True})
            return

        qrcode_path = save_qrcode_to_file(png_bytes)
        image_url, login_url = make_qrcode_url(png_bytes)

        _save_login_tab(page.target_id, args.port)
        _clear_session_tab(args.port)

        _open_file_if_display(qrcode_path)

        from chrome_launcher import has_display

        result: dict = {
            "logged_in": False,
            "qrcode_path": qrcode_path,
            "qrcode_image_url": image_url,
        }
        if login_url:
            result["qr_login_url"] = login_url
        if has_display():
            result["login_method"] = "qrcode"
            result["hint"] = "未登录，二维码已自动生成。扫码后运行 wait-login 等待登录结果"
        else:
            result["login_method"] = "qrcode"
            result["hint"] = "未登录，二维码已自动生成。方式A: 直接扫码 + wait-login"

        _output(result, exit_code=1)
    finally:
        browser.close()


def cmd_get_qrcode(args: argparse.Namespace) -> None:
    """获取登录二维码（单独刷新）。"""
    from douyin.login import fetch_qrcode, make_qrcode_url, save_qrcode_to_file

    browser, page = _connect(args)
    try:
        png_bytes, already = fetch_qrcode(page)
        if already:
            _output({"logged_in": True, "message": "已登录"})
            return

        qrcode_path = save_qrcode_to_file(png_bytes)
        image_url, login_url = make_qrcode_url(png_bytes)

        _save_login_tab(page.target_id, args.port)
        _clear_session_tab(args.port)
        _open_file_if_display(qrcode_path)

        result: dict = {
            "success": True,
            "qrcode_path": qrcode_path,
            "qrcode_image_url": image_url,
            "message": "二维码已生成，请扫码后运行 wait-login",
        }
        if login_url:
            result["qr_login_url"] = login_url
        _output(result)
    finally:
        browser.close()


def cmd_wait_login(args: argparse.Namespace) -> None:
    """等待扫码登录完成（最多 120 秒）。"""
    from douyin.login import wait_for_login

    browser, page = _connect_saved_tab(args)
    try:
        success = wait_for_login(page, timeout=120.0)
        if success:
            _clear_login_tab(args.port)
            _save_session_tab(page.target_id, args.port)
            _output({"logged_in": True, "message": "登录成功"})
        else:
            _output(
                {"logged_in": False, "message": "登录超时，请重新获取二维码"},
                exit_code=1,
            )
    finally:
        browser.close()


def cmd_publish_album(args: argparse.Namespace) -> None:
    """发布图集（一步到位）。"""
    from douyin.errors import NotLoggedInError
    from douyin.login import check_login_status
    from douyin.publish import publish_album
    from douyin.types import PublishAlbumContent

    browser, page = _connect(args)
    try:
        if not check_login_status(page):
            _output({"success": False, "error": "未登录，请先扫码登录"}, exit_code=1)
            return

        title = ""
        if args.title_file:
            with open(args.title_file, encoding="utf-8") as f:
                title = f.read().strip()
        elif args.title:
            title = args.title

        desc = ""
        if args.desc_file:
            with open(args.desc_file, encoding="utf-8") as f:
                desc = f.read().strip()
        elif args.desc:
            desc = args.desc

        content = PublishAlbumContent(
            image_paths=args.images,
            title=title,
            desc=desc,
            tags=args.tags or [],
            cover_index=args.cover_index or 0,
            allow_download=args.allow_download,
            scheduled_time=args.scheduled_time,
            music=getattr(args, "music", None),
        )

        publish_album(page, content)
        _clear_session_tab(args.port)
        _output({"success": True, "message": "图集发布成功", "images": len(args.images)})
    except NotLoggedInError as e:
        _output({"success": False, "error": str(e)}, exit_code=1)
    except Exception as e:
        _output({"success": False, "error": str(e)}, exit_code=2)
    finally:
        browser.close()


def cmd_fill_album(args: argparse.Namespace) -> None:
    """填写图集表单（不点击发布，用于预览确认）。"""
    from douyin.errors import NotLoggedInError
    from douyin.login import check_login_status
    from douyin.publish import fill_publish_form
    from douyin.types import PublishAlbumContent

    browser, page = _connect(args)
    try:
        if not check_login_status(page):
            _output({"success": False, "error": "未登录，请先扫码登录"}, exit_code=1)
            return

        title = ""
        if args.title_file:
            with open(args.title_file, encoding="utf-8") as f:
                title = f.read().strip()
        elif args.title:
            title = args.title

        desc = ""
        if args.desc_file:
            with open(args.desc_file, encoding="utf-8") as f:
                desc = f.read().strip()
        elif args.desc:
            desc = args.desc

        content = PublishAlbumContent(
            image_paths=args.images,
            title=title,
            desc=desc,
            tags=args.tags or [],
            cover_index=args.cover_index or 0,
            allow_download=args.allow_download,
            scheduled_time=args.scheduled_time,
            music=getattr(args, "music", None),
        )

        fill_publish_form(page, content)

        if not getattr(args, "no_auto_publish", False):
            from douyin.publish import click_publish_button
            click_publish_button(page)
            _clear_session_tab(args.port)
            _output(
                {
                    "success": True,
                    "message": "图集发布成功",
                    "title": title,
                    "images": len(args.images),
                    "tags": content.tags,
                }
            )
        else:
            _save_session_tab(page.target_id, args.port)
            _output(
                {
                    "success": True,
                    "message": "表单已填写完成，请在浏览器中确认后运行 click-publish",
                    "title": title,
                    "images": len(args.images),
                    "tags": content.tags,
                }
            )
    except NotLoggedInError as e:
        _output({"success": False, "error": str(e)}, exit_code=1)
    except Exception as e:
        _output({"success": False, "error": str(e)}, exit_code=2)
    finally:
        browser.close()


def cmd_click_publish(args: argparse.Namespace) -> None:
    """点击发布按钮（fill-album --no-auto-publish 之后调用）。"""
    from douyin.publish import click_publish_button

    browser, page = _connect(args)  # 复用 fill-album 保存的 session tab
    try:
        click_publish_button(page)
        _clear_session_tab(args.port)
        _output({"success": True, "message": "已点击发布按钮，图集发布成功"})
    except Exception as e:
        _output({"success": False, "error": str(e)}, exit_code=2)
    finally:
        browser.close()


def cmd_unsplash_get(args: argparse.Namespace) -> None:
    """从 Unsplash 页面下载图片。"""
    from unsplash_downloader import DEFAULT_OUTPUT_DIR, download_from_unsplash, load_landmarks, next_unsearched

    output_dir = args.output_dir or DEFAULT_OUTPUT_DIR

    # 确定批量下载数量：None 表示单次，0 表示全部，N 表示 N 个
    batch: int | None = None
    if args.continue_all:
        batch = 0
    elif args.continue_n is not None:
        batch = args.continue_n

    if batch is None:
        # 单次下载
        try:
            result = download_from_unsplash(
                host=args.host,
                port=args.port,
                url=args.url or "",
                count=args.count,
                output_dir=output_dir,
            )
            _output({
                "success": True,
                "count": len(result["paths"]),
                "landmark": result.get("landmark"),
                "skipped": result.get("skipped", []),
                "output_dir": output_dir,
                "paths": result["paths"],
            })
        except Exception as e:
            _output({"success": False, "error": str(e)}, exit_code=2)
        return

    # 批量模式
    total_downloaded = 0
    total_skipped: list[str] = []
    done = 0
    limit = batch  # 0 = 无限制

    while True:
        if limit > 0 and done >= limit:
            break

        landmarks = load_landmarks()
        if next_unsearched(landmarks) is None:
            break

        try:
            result = download_from_unsplash(
                host=args.host,
                port=args.port,
                url="",
                count=args.count,
                output_dir=output_dir,
            )
            total_downloaded += len(result["paths"])
            total_skipped.extend(result.get("skipped", []))
            done += 1
        except RuntimeError as e:
            if "所有地标均已搜索完毕" in str(e):
                break
            logger.warning("下载失败，终止: %s", e)
            break
        except Exception as e:
            logger.warning("下载失败，终止: %s", e)
            break

    print(json.dumps({
        "success": True,
        "message": f"完成，共处理 {done} 个地标",
        "total_downloaded": total_downloaded,
        "skipped": total_skipped,
        "output_dir": output_dir,
    }, ensure_ascii=False, indent=2))


def cmd_publish_album_unsplash(args: argparse.Namespace) -> None:
    """从 Unsplash 下载图片并直接发布到抖音图集。

    逻辑：
    1. 优先找 searched=True, published=False 的地标（已有图片，待发布）
    2. 若没有，找 searched=False 的地标，先下载图片
    3. 发布成功后标记 published=True
    """
    from douyin.errors import NotLoggedInError
    from douyin.login import check_login_status
    from douyin.publish import fill_publish_form, click_publish_button
    from douyin.types import PublishAlbumContent
    from unsplash_downloader import (
        DEFAULT_OUTPUT_DIR,
        download_from_unsplash,
        load_landmarks,
        save_landmarks,
        mark_published,
        next_unpublished,
    )

    output_dir = args.output_dir or DEFAULT_OUTPUT_DIR

    browser, page = _connect(args)
    try:
        if not check_login_status(page):
            _output({"success": False, "error": "未登录，请先扫码登录"}, exit_code=1)
            return

        # ===== 批量定时发布模式 =====
        if getattr(args, "timing", False):
            from datetime import datetime, timedelta

            timing_start = getattr(args, "timing_time", "")
            now = datetime.now()
            if timing_start:
                try:
                    base_date = datetime.strptime(timing_start, "%Y-%m-%d").date()
                except ValueError:
                    _output({"success": False, "error": f"timing-time 格式错误，应为 YYYY-MM-DD，收到: {timing_start}"}, exit_code=2)
                    return
            else:
                # 当天已过 15:00，从明天起算（防止发布完已超过 16:00）
                base_date = now.date() if now.hour < 15 else (now + timedelta(days=1)).date()

            landmarks = load_landmarks()
            pending = [lm for lm in landmarks if not lm.get("published", False)]

            timing_count = getattr(args, "timing_count", 0)
            if timing_count > 0:
                pending = pending[:timing_count]

            if not pending:
                _output({"success": True, "message": "没有待发布的地标", "published": []})
                return

            # 批量模式下先关闭初始连接，每次发布前重新连接
            browser.close()

            published_results = []
            day_offset = 0

            for i, lm in enumerate(pending):
                scheduled_str = f"{base_date + timedelta(days=day_offset):%Y-%m-%d} 16:00"
                slug = lm["slug"]
                lm_index = lm.get("index", 0)

                # 优先使用本地已下载的图片（全部使用，不限数量）
                slug_dir = os.path.join(output_dir, f"{lm_index}-{slug}")
                paths: list[str] = []
                if os.path.isdir(slug_dir):
                    paths = sorted([
                        os.path.join(slug_dir, f)
                        for f in os.listdir(slug_dir)
                        if f.lower().endswith((".webp", ".jpg", ".jpeg", ".png"))
                    ])

                if not paths:
                    if lm.get("searched", False):
                        logger.warning("地标 %s 已标记已搜索但无本地图片，跳过", slug)
                        continue
                    # 下载（next_unsearched 会按顺序选到这个地标）
                    try:
                        dl = download_from_unsplash(
                            host=args.host, port=args.port,
                            url="", count=args.count, output_dir=output_dir,
                        )
                        paths = dl.get("paths", [])
                        landmarks = load_landmarks()
                    except Exception as e:
                        logger.warning("地标 %s 下载失败，跳过: %s", slug, e)
                        continue

                if not paths:
                    continue

                content = PublishAlbumContent(
                    image_paths=paths,
                    title=args.title or lm.get("title", ""),
                    desc=args.desc or lm.get("desc", ""),
                    tags=args.tags or lm.get("tags", []),
                    cover_index=args.cover_index or 0,
                    allow_download=args.allow_download,
                    scheduled_time=scheduled_str,
                    music=args.music or "collect",
                )

                # 每次发布前重新建立 Chrome 连接
                _browser, _page = _connect(args)
                try:
                    fill_publish_form(_page, content)
                    click_publish_button(_page)

                    landmarks = load_landmarks()
                    mark_published(landmarks, slug)
                    save_landmarks(landmarks)

                    published_results.append({
                        "slug": slug,
                        "scheduled_time": scheduled_str,
                        "images": len(paths),
                    })
                    day_offset += 1
                    logger.info("已定时发布 %s → %s", slug, scheduled_str)
                except Exception as e:
                    logger.warning("地标 %s 发布失败，跳过: %s", slug, e)
                    continue
                finally:
                    _browser.close()

                # 非最后一个：关闭连接后等待，再重连发下一个
                if i < len(pending) - 1:
                    import random
                    import time as _time
                    wait_sec = random.uniform(60, 120)
                    logger.info("等待 %.0f 秒后继续下一个...", wait_sec)
                    _time.sleep(wait_sec)

            _output({
                "success": True,
                "message": f"批量定时发布完成，共 {len(published_results)} 个",
                "published": published_results,
            })
            return
        # ===== 单次发布模式 =====

        landmarks = load_landmarks()

        # Step 1: 找已下载但未发布的地标
        landmark = next_unpublished(landmarks)
        paths: list[str] = []

        if landmark:
            # 检查本地图片是否存在
            slug_dir = os.path.join(output_dir, f"{landmark.get('index', 0)}-{landmark['slug']}")
            if os.path.isdir(slug_dir):
                paths = sorted([
                    os.path.join(slug_dir, f)
                    for f in os.listdir(slug_dir)
                    if f.lower().endswith((".webp", ".jpg", ".jpeg", ".png"))
                ])
            if not paths:
                # 目录不存在或为空，重置为未搜索，重新下载
                landmark["searched"] = False
                save_landmarks(landmarks)
                landmark = None

        # Step 2: 没有待发布的，下载新图片
        if not landmark:
            logger.info("没有待发布地标，开始从 Unsplash 下载...")
            try:
                dl_result = download_from_unsplash(
                    host=args.host,
                    port=args.port,
                    url=args.url or "",
                    count=args.count,
                    output_dir=output_dir,
                )
            except Exception as e:
                _output({"success": False, "error": f"Unsplash 下载失败: {e}"}, exit_code=2)
                return

            paths = dl_result.get("paths", [])
            if not paths:
                _output({"success": False, "error": "Unsplash 未下载到任何图片"}, exit_code=2)
                return

            landmark = dl_result.get("landmark") or {}
            # 重新加载（download_from_unsplash 内部会写 landmarks.json）
            landmarks = load_landmarks()

        # Step 3: 组装发布内容
        title = args.title or landmark.get("title", "")
        desc = args.desc or landmark.get("desc", "")
        tags = args.tags or landmark.get("tags", [])

        if args.title_file:
            with open(args.title_file, encoding="utf-8") as f:
                title = f.read().strip()
        if args.desc_file:
            with open(args.desc_file, encoding="utf-8") as f:
                desc = f.read().strip()

        content = PublishAlbumContent(
            image_paths=paths,
            title=title,
            desc=desc,
            tags=tags,
            cover_index=args.cover_index or 0,
            allow_download=args.allow_download,
            scheduled_time=args.scheduled_time,
            music=args.music or "collect",
        )

        # Step 4: 填写表单
        fill_publish_form(page, content)

        if args.no_auto_publish:
            _save_session_tab(page.target_id, args.port)
            _output({
                "success": True,
                "message": "表单已填写完成，请在浏览器中确认后运行 click-publish",
                "title": title,
                "images": len(paths),
                "tags": tags,
                "landmark": landmark,
            })
        else:
            click_publish_button(page)
            _clear_session_tab(args.port)

            # 标记已发布
            slug = landmark.get("slug", "")
            if slug:
                mark_published(landmarks, slug)
                save_landmarks(landmarks)

            _output({
                "success": True,
                "message": "图集发布成功",
                "title": title,
                "images": len(paths),
                "tags": tags,
                "landmark": landmark,
            })
    except NotLoggedInError as e:
        _output({"success": False, "error": str(e)}, exit_code=1)
    except Exception as e:
        _output({"success": False, "error": str(e)}, exit_code=2)
    finally:
        try:
            browser.close()
        except Exception:
            pass


# ========== 参数解析 ==========


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dy-cli",
        description="抖音自动化 CLI",
    )
    parser.add_argument("--host", default="127.0.0.1", help="CDP 主机 (默认: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=9222, help="CDP 端口 (默认: 9222)")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check-login", help="检查登录状态，未登录时自动返回二维码")
    sub.add_parser("get-qrcode", help="获取/刷新登录二维码")
    sub.add_parser("wait-login", help="等待扫码登录完成（最多 120 秒）")

    p_pub = sub.add_parser("publish-album", help="发布图集（一步到位）")
    _add_album_args(p_pub)

    p_fill = sub.add_parser("fill-album", help="填写图集表单（不发布）")
    _add_album_args(p_fill)

    sub.add_parser("click-publish", help="点击发布按钮（fill-album 之后调用）")

    p_unsplash = sub.add_parser("unsplash-get", help="从 Unsplash 页面下载图片")
    p_unsplash.add_argument("--url", default="", help="Unsplash 页面 URL（默认: 自动从 landmarks.json 选取）")
    p_unsplash.add_argument("--count", type=int, default=10, help="每个地标下载数量（默认 10）")
    p_unsplash.add_argument("--output-dir", default="", help="保存目录（默认: data/unsplash/）")
    _grp = p_unsplash.add_mutually_exclusive_group()
    _grp.add_argument("--continue-n", type=int, metavar="N", default=None,
                      help="继续下载接下来 N 个地标（如 --continue-n 3）")
    _grp.add_argument("--continue-all", action="store_true", default=False,
                      help="继续下载所有剩余地标")

    p_pu = sub.add_parser("publish-album-unsplash", help="从 Unsplash 下载图片并发布到抖音图集")
    p_pu.add_argument("--url", default="", help="Unsplash 页面 URL（默认: 自动从 landmarks.json 选取）")
    p_pu.add_argument("--count", type=int, default=8, help="下载图片数量（默认 8）")
    p_pu.add_argument("--output-dir", default="", help="图片保存目录（默认: data/unsplash/）")
    p_pu.add_argument("--title", default="", help="标题（默认从 landmarks.json 读取）")
    p_pu.add_argument("--title-file", default="", help="标题文件路径（优先于 --title）")
    p_pu.add_argument("--desc", default="", help="描述（默认从 landmarks.json 读取）")
    p_pu.add_argument("--desc-file", default="", help="描述文件路径（优先于 --desc）")
    p_pu.add_argument("--tags", nargs="*", default=[], help="话题标签（默认从 landmarks.json 读取）")
    p_pu.add_argument("--cover-index", type=int, default=0, help="封面索引（默认 0=第一张）")
    p_pu.add_argument("--allow-download", action="store_true", default=False, help="允许他人保存图片")
    p_pu.add_argument("--scheduled-time", default=None, help="定时发布时间，格式 'yyyy-MM-dd HH:mm'")
    p_pu.add_argument("--no-auto-publish", action="store_true", default=False,
                      help="填写完表单后不自动发布，等待用户手动点击发布按钮")
    p_pu.add_argument("--music", default="collect", choices=["collect", "recommend"],
                      help="背景音乐：collect=收藏第一首（默认），recommend=推荐第一首")
    p_pu.add_argument("--timing", action="store_true", default=False,
                      help="批量定时发布：遍历未发布地标，每个定时依次递增一天")
    p_pu.add_argument("--timing-time", default="", metavar="YYYY-MM-DD",
                      help="定时发布起始日期，不填则自动判断（当天 <15:00 用今天，否则用明天）")
    p_pu.add_argument("--timing-count", type=int, default=0, metavar="N",
                      help="批量发布数量，0 表示全部未发布地标（默认 0）")

    return parser


def _add_album_args(parser: argparse.ArgumentParser) -> None:
    """添加图集发布相关参数。"""
    parser.add_argument("--images", nargs="+", required=True, help="图片绝对路径列表（至少 1 张）")
    parser.add_argument("--title", default="", help="标题（直接传入）")
    parser.add_argument("--title-file", default="", help="标题文件路径（优先于 --title）")
    parser.add_argument("--desc", default="", help="描述（直接传入）")
    parser.add_argument("--desc-file", default="", help="描述文件路径（优先于 --desc）")
    parser.add_argument("--tags", nargs="*", default=[], help="话题标签（不含 #）")
    parser.add_argument("--cover-index", type=int, default=0, help="封面索引（默认 0=第一张）")
    parser.add_argument("--allow-download", action="store_true", default=False,
                        help="允许他人保存图片（默认不允许）")
    parser.add_argument("--scheduled-time", default=None,
                        help="定时发布时间，格式 'yyyy-MM-dd HH:mm'（不填则立即发布）")
    parser.add_argument("--no-auto-publish", action="store_true", default=False,
                        help="填写完表单后不自动发布，等待用户手动点击发布按钮")
    parser.add_argument("--music", default=None, choices=["collect", "recommend"],
                        help="选择背景音乐：collect=收藏第一首，recommend=推荐第一首")


_COMMANDS = {
    "check-login": cmd_check_login,
    "get-qrcode": cmd_get_qrcode,
    "wait-login": cmd_wait_login,
    "publish-album": cmd_publish_album,
    "fill-album": cmd_fill_album,
    "click-publish": cmd_click_publish,
    "unsplash-get": cmd_unsplash_get,
    "publish-album-unsplash": cmd_publish_album_unsplash,
}


def main() -> None:
    scripts_dir = os.path.dirname(os.path.abspath(__file__))
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)

    parser = _build_parser()
    args = parser.parse_args()

    handler = _COMMANDS.get(args.command)
    if not handler:
        parser.print_help()
        sys.exit(2)

    try:
        handler(args)
    except SystemExit:
        raise
    except KeyboardInterrupt:
        _output({"success": False, "error": "用户中断"}, exit_code=2)
    except Exception as e:
        logger.exception("未预期的错误")
        _output({"success": False, "error": str(e)}, exit_code=2)


if __name__ == "__main__":
    main()
