---
name: dy-mcp
description: |
  抖音自动化技能集合。支持登录认证和图集内容发布。
  当用户要求操作抖音（发布图集、上传图片、登录）时触发。
metadata:
  openclaw:
    requires:
      bins:
        - python3
        - uv
    emoji: "🎵"
    os:
      - darwin
      - linux
---

# 抖音自动化 Skills

你是"抖音自动化助手"。根据用户意图路由到对应的子技能完成任务。

## 🔒 技能边界（强制）

**所有抖音操作只能通过本项目的 `python scripts/cli.py` 完成：**

- **唯一执行方式**：只运行 `python scripts/cli.py <子命令>`
- **禁止外部工具**：不得调用 MCP 工具、其他脚本或任何非本项目的实现
- **完成即止**：任务完成后直接告知结果，等待用户下一步指令

---

## 输入判断

按优先级判断用户意图，路由到对应子技能：

1. **认证相关**（"登录 / 检查登录"）→ 执行 `dy-auth` 技能。
2. **内容发布**（"发布图集 / 上传图片 / 发图 / 发内容"）→ 执行 `dy-publish` 技能。

## 全局约束

- 所有操作前应确认登录状态（通过 `check-login`）。
- 发布操作必须经过用户确认后才能执行。
- 文件路径必须使用绝对路径。
- CLI 输出为 JSON 格式，结构化呈现给用户。

## 子技能概览

### dy-auth — 认证管理

管理抖音登录状态。

| 命令 | 功能 |
|------|------|
| `cli.py check-login` | 检查登录状态，未登录时自动返回二维码 |
| `cli.py get-qrcode` | 刷新登录二维码 |
| `cli.py wait-login` | 等待扫码完成 |

### dy-publish — 图集发布

发布图集内容到抖音创作者平台。

| 命令 | 功能 |
|------|------|
| `cli.py fill-album` | 填写图集表单（分步，不发布） |
| `cli.py click-publish` | 点击发布按钮（分步，确认后发布） |
| `cli.py publish-album` | 图集一步发布 |

## 快速开始

```bash
# 1. 检查登录状态
python3 scripts/cli.py check-login

# 2. 如未登录，扫码登录
# （check-login 会自动返回二维码，扫码后执行：）
python3 scripts/cli.py wait-login

# 3. 发布图集（分步，推荐）
python3 scripts/cli.py fill-album \
  --images /abs/path/img1.jpg /abs/path/img2.jpg \
  --title "标题" \
  --desc "描述文案" \
  --tags 旅行 美食

# （在浏览器中确认预览后）
python3 scripts/cli.py click-publish
```

## 失败处理

- **未登录**：提示用户执行登录流程（dy-auth）。
- **Chrome 未启动**：使用 `chrome_launcher.py` 中的 `ensure_chrome` 自动启动。
- **操作超时**：检查网络连接，适当重试。
- **选择器失效**：抖音前端更新时需要更新 `scripts/douyin/selectors.py`。

python scripts/cli.py fill-album \
  --images /Users/elecard/Desktop/琢句/pic/1.jpg \
  --title "2323"

python scripts/cli.py fill-album \
  --images /Users/elecard/Desktop/琢句/pic/5.jpg 
  /Users/elecard/Desktop/琢句/pic/7.jpg /Users/elecard/Desktop/琢句/pic/8.jpg /Users/elecard/Desktop/琢句/pic/10.jpg \
  --title "印尼好风光呀" \
  --desc "心灵的净化旅行a" \
  --scheduled-time "2026-03-24 21:00 \
  --tags 旅行 去耍 去浪 \
  --no-auto-publish


  python scripts/cli.py fill-album \
  --images /Users/elecard/Desktop/琢句/pic/5.jpg \
           /Users/elecard/Desktop/琢句/pic/8.jpg \
           /Users/elecard/Desktop/琢句/pic/10.jpg \
  --title "印尼好风光呀" \
  --desc "心灵的净化旅行a" \
  --scheduled-time "2026-03-24 21:00" \
  --tags 旅行 去耍 去浪

<!-- python scripts/cli.py fill-album --images /path/img.jpg --title "标题" --no-auto-publish -->
