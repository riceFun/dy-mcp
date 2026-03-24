"""统一 CLI 入口。

全局选项: --host, --port, --account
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


def _resolve_account(args: argparse.Namespace) -> str | None:
    """解析 --account 参数，更新 args.port，返回 user_data_dir。"""
    if not getattr(args, "account", ""):
        return None

    import account_manager

    name = args.account
    args.port = account_manager.get_account_port(name)
    return account_manager.get_profile_dir(name)


def _connect(args: argparse.Namespace):
    """连接到 Chrome 并返回 (browser, page)，优先复用上次 tab。"""
    from chrome_launcher import ensure_chrome, has_display
    from douyin.cdp import Browser

    user_data_dir = _resolve_account(args)

    if not ensure_chrome(port=args.port, headless=not has_display(), user_data_dir=user_data_dir):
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

    user_data_dir = _resolve_account(args)

    if not ensure_chrome(port=args.port, headless=not has_display(), user_data_dir=user_data_dir):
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

    user_data_dir = _resolve_account(args)

    if not ensure_chrome(port=args.port, headless=not has_display(), user_data_dir=user_data_dir):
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
        )

        fill_publish_form(page, content)
        _save_session_tab(page.target_id, args.port)
        _output(
            {
                "success": True,
                "message": "表单已填写完成，请在浏览器中确认预览后运行 click-publish",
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
    """点击发布按钮（fill-album 之后调用）。"""
    from douyin.publish import click_publish_button

    browser, page = _connect_existing(args)
    try:
        click_publish_button(page)
        _clear_session_tab(args.port)
        _output({"success": True, "message": "已点击发布按钮，图集发布成功"})
    except Exception as e:
        _output({"success": False, "error": str(e)}, exit_code=2)
    finally:
        browser.close()


def cmd_add_account(args: argparse.Namespace) -> None:
    """添加命名账号。"""
    import account_manager

    try:
        account_manager.add_account(args.name, args.description or "")
        port = account_manager.get_account_port(args.name)
        _output(
            {
                "success": True,
                "name": args.name,
                "port": port,
                "profile_dir": account_manager.get_profile_dir(args.name),
            }
        )
    except ValueError as e:
        _output({"success": False, "error": str(e)}, exit_code=2)


def cmd_list_accounts(args: argparse.Namespace) -> None:
    """列出所有账号。"""
    import account_manager

    accounts = account_manager.list_accounts()
    _output({"success": True, "count": len(accounts), "accounts": accounts})


def cmd_remove_account(args: argparse.Namespace) -> None:
    """删除账号。"""
    import account_manager

    try:
        account_manager.remove_account(args.name)
        _output({"success": True, "message": f"账号 '{args.name}' 已删除"})
    except ValueError as e:
        _output({"success": False, "error": str(e)}, exit_code=2)


def cmd_set_default(args: argparse.Namespace) -> None:
    """设置默认账号。"""
    import account_manager

    try:
        account_manager.set_default_account(args.name)
        _output({"success": True, "message": f"默认账号已设置为 '{args.name}'"})
    except ValueError as e:
        _output({"success": False, "error": str(e)}, exit_code=2)


# ========== 参数解析 ==========


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dy-cli",
        description="抖音自动化 CLI",
    )
    # 全局选项
    parser.add_argument("--host", default="127.0.0.1", help="CDP 主机 (默认: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=9222, help="CDP 端口 (默认: 9222)")
    parser.add_argument("--account", default="", help="指定账号名称")

    sub = parser.add_subparsers(dest="command", required=True)

    # check-login
    sub.add_parser("check-login", help="检查登录状态，未登录时自动返回二维码")

    # get-qrcode
    sub.add_parser("get-qrcode", help="获取/刷新登录二维码")

    # wait-login
    sub.add_parser("wait-login", help="等待扫码登录完成（最多 120 秒）")

    # publish-album（一步到位）
    p_pub = sub.add_parser("publish-album", help="发布图集（一步到位）")
    _add_album_args(p_pub)

    # fill-album（分步：填写）
    p_fill = sub.add_parser("fill-album", help="填写图集表单（不发布）")
    _add_album_args(p_fill)

    # click-publish（分步：发布）
    sub.add_parser("click-publish", help="点击发布按钮（fill-album 之后调用）")

    # add-account
    p_add = sub.add_parser("add-account", help="添加命名账号")
    p_add.add_argument("--name", required=True, help="账号名称")
    p_add.add_argument("--description", default="", help="账号描述（如平台昵称）")

    # list-accounts
    sub.add_parser("list-accounts", help="列出所有账号")

    # remove-account
    p_rm = sub.add_parser("remove-account", help="删除账号")
    p_rm.add_argument("--name", required=True, help="账号名称")

    # set-default
    p_sd = sub.add_parser("set-default", help="设置默认账号")
    p_sd.add_argument("--name", required=True, help="账号名称")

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


_COMMANDS = {
    "check-login": cmd_check_login,
    "get-qrcode": cmd_get_qrcode,
    "wait-login": cmd_wait_login,
    "publish-album": cmd_publish_album,
    "fill-album": cmd_fill_album,
    "click-publish": cmd_click_publish,
    "add-account": cmd_add_account,
    "list-accounts": cmd_list_accounts,
    "remove-account": cmd_remove_account,
    "set-default": cmd_set_default,
}


def main() -> None:
    # 将 scripts/ 目录加入 Python 路径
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
