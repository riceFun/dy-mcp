# douyin-mcp

抖音图集自动化发布 Skills，基于 Python CDP（Chrome DevTools Protocol）浏览器自动化引擎。
支持 Claude Code 和兼容 SKILL.md 格式的 AI Agent 平台（如 OpenClaw）。

## 功能

| 技能 | 功能 |
|------|------|
| **dy-auth** | 扫码登录、登录状态检查、多账号管理 |
| **dy-publish** | 图集发布（多图 + 标题 + 描述 + 话题标签 + 封面选择） |

## 快速开始

### 安装依赖

```bash
uv sync
```

### 使用方式

**作为 Claude Code / OpenClaw Skill**（推荐）：将项目目录添加到 AI Agent 的 Skills 路径，然后直接用自然语言对话：

> "帮我在抖音发布这些图片：/Users/me/photos/img1.jpg，标题是「旅行日记」"

**作为 CLI 工具**：

```bash
# 检查登录状态（未登录时自动返回二维码）
python scripts/cli.py check-login

# 等待扫码完成
python scripts/cli.py wait-login

# 发布图集（分步，推荐）
python scripts/cli.py fill-album \
  --images /abs/path/img1.jpg /abs/path/img2.jpg \
  --title "我的旅行日记" \
  --desc "今天去了一个很美的地方" \
  --tags 旅行 风景

# 在浏览器中确认预览后
python scripts/cli.py click-publish

# 或者一步发布
python scripts/cli.py publish-album \
  --images /abs/path/img1.jpg \
  --title "标题"
```

## CLI 子命令

| 命令 | 说明 |
|------|------|
| `check-login` | 检查登录状态，未登录时返回二维码 |
| `get-qrcode` | 刷新获取新二维码 |
| `wait-login` | 等待扫码登录完成（最多 120 秒） |
| `publish-album` | 图集一步发布 |
| `fill-album` | 填写图集表单（不发布） |
| `click-publish` | 点击发布按钮 |
| `add-account --name` | 添加命名账号 |
| `list-accounts` | 列出所有账号 |
| `remove-account --name` | 删除账号 |
| `set-default --name` | 设置默认账号 |

全局选项：`--host`、`--port`（默认 9222）、`--account`

## 项目结构

```
dy-mcp/
├── scripts/
│   ├── douyin/
│   │   ├── cdp.py          # CDP WebSocket 客户端
│   │   ├── stealth.py      # 反检测（UA、WebGL、webdriver 等）
│   │   ├── selectors.py    # 抖音 CSS 选择器（需随抖音更新维护）
│   │   ├── login.py        # 扫码登录流程
│   │   ├── publish.py      # 图集发布流程
│   │   ├── types.py        # 数据类型定义
│   │   ├── errors.py       # 异常体系
│   │   ├── urls.py         # URL 常量
│   │   ├── cookies.py      # Cookie 持久化
│   │   └── human.py        # 随机延迟/人类行为模拟
│   ├── cli.py              # 统一 CLI 入口（10 个子命令）
│   ├── chrome_launcher.py  # Chrome 进程管理
│   └── account_manager.py  # 多账号管理
├── skills/
│   ├── dy-auth/SKILL.md    # 认证技能定义
│   └── dy-publish/SKILL.md # 发布技能定义
├── SKILL.md                # 主技能入口（AI 路由）
├── CLAUDE.md               # 开发规范
└── pyproject.toml
```

## 技术架构

```
用户自然语言 → AI Agent → SKILL.md 路由 → Python CLI → CDP 引擎 → Chrome → 抖音创作者平台
```

- **CDP 自动化**：通过 Chrome DevTools Protocol WebSocket 控制真实 Chrome 浏览器
- **反检测**：Stealth JS 注入 + UA 覆盖 + 随机延迟，规避自动化检测
- **分步发布**：fill → 预览 → confirm，确保用户掌控发布内容
- **多账号隔离**：每个账号独立 Chrome Profile 和调试端口（9222/9223+）
- **JSON 输出**：所有 CLI 命令输出标准 JSON，退出码 0=成功 / 1=未登录 / 2=错误

## 注意事项

- **选择器维护**：抖音前端频繁更新，`scripts/douyin/selectors.py` 中的 CSS 选择器可能失效，需要手动调试更新。
- **必须使用绝对路径**：图片文件路径必须为绝对路径。
- **首次使用**：需要先扫码登录，Cookie 会被持久化到 `~/.dy-mcp/` 目录。

## 开发

```bash
uv sync                    # 安装依赖
uv run ruff check .        # Lint 检查
uv run ruff format .       # 代码格式化
```
