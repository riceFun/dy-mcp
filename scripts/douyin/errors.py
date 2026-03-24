"""抖音自动化异常体系。"""


class DouyinError(Exception):
    """抖音自动化基础异常。"""


class NotLoggedInError(DouyinError):
    """未登录。"""

    def __init__(self) -> None:
        super().__init__("未登录，请先扫码登录")


class UploadTimeoutError(DouyinError):
    """上传超时。"""


class PublishError(DouyinError):
    """发布失败。"""


class TitleTooLongError(PublishError):
    """标题超过长度限制。"""

    def __init__(self, current: str, maximum: str) -> None:
        self.current = current
        self.maximum = maximum
        super().__init__(f"当前输入长度为{current}，最大长度为{maximum}")


class CDPError(DouyinError):
    """CDP 通信异常。"""


class ElementNotFoundError(DouyinError):
    """页面元素未找到。"""

    def __init__(self, selector: str) -> None:
        self.selector = selector
        super().__init__(f"未找到元素: {selector}")
