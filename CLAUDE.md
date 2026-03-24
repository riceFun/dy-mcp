# douyin-mcp

抖音自动化 Claude Code Skills，基于 Python CDP 浏览器自动化引擎。

## 开发命令

```bash
uv sync                    # 安装依赖
uv run ruff check .        # Lint 检查
uv run ruff format .       # 代码格式化
uv run pytest              # 运行测试
```

## 架构

双层结构：`scripts/` 是 Python CDP 自动化引擎，`skills/` 是 Claude Code Skills 定义（SKILL.md 格式）。

- `scripts/douyin/` — 核心自动化库（模块化，每个功能一个文件）
- `scripts/cli.py` — 统一 CLI 入口，10 个子命令，JSON 结构化输出

### 调用方式

```bash
python scripts/cli.py check-login
python scripts/cli.py get-qrcode
python scripts/cli.py fill-album --images /abs/path/a.jpg /abs/path/b.jpg --title "标题" --desc "描述"
python scripts/cli.py click-publish
```

## 代码规范

- 行长度上限 100 字符
- 完整 type hints，使用 `from __future__ import annotations`
- 异常继承 `DouyinError`（`douyin/errors.py`）
- CLI exit code：0=成功，1=未登录，2=错误
- 用户可见错误信息使用中文
- JSON 输出 `ensure_ascii=False`

### 安全约束

- 发布类操作必须有用户确认机制
- 文件路径必须使用绝对路径
- Chrome Profile 目录隔离账号 cookies

## CLI 子命令对照表

| CLI 子命令 | 分类 |
|--|--|
| `check-login` | 认证 |
| `get-qrcode` | 认证 |
| `wait-login` | 认证 |
| `publish-album` | 发布（一步到位） |
| `fill-album` | 分步发布（填写） |
| `click-publish` | 分步发布（点击发布） |
| `add-account` | 账号管理 |
| `list-accounts` | 账号管理 |
| `remove-account` | 账号管理 |
| `set-default` | 账号管理 |
