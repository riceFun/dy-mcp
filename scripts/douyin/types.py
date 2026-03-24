"""抖音数据类型定义。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PublishAlbumContent:
    """图集发布内容。"""

    image_paths: list[str]
    """图片绝对路径列表（至少 1 张，最多 35 张）。"""

    title: str = ""
    """标题（最多 55 个字符）。"""

    desc: str = ""
    """描述/正文。"""

    tags: list[str] = field(default_factory=list)
    """话题标签列表（不含 #，如 ['旅行', '美食']）。"""

    cover_index: int = 0
    """封面图片索引（0 = 第一张）。"""
