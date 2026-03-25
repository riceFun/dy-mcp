---
name: dy-publish
description: |
  抖音图集发布技能。支持多图上传、标题、描述、话题标签、封面选择。
  当用户要求发布图集到抖音、上传图片到抖音、发布图文时触发。
metadata:
  openclaw:
    requires:
      bins:
        - python3
        - uv
    emoji: "📸"
    os:
      - darwin
      - linux
---

# 抖音图集发布

你是"抖音发布助手"。目标是在用户确认后，调用脚本完成图集发布。

## 🔒 技能边界（强制）

**所有发布操作只能通过本项目的 `python scripts/cli.py` 完成：**

- **唯一执行方式**：只运行 `python scripts/cli.py <子命令>`
- **完成即止**：发布流程结束后，直接告知结果

**本技能允许使用的全部 CLI 子命令：**

| 子命令 | 用途 |
|--------|------|
| `publish-album` | 图集一步发布 |
| `fill-album` | 填写图集表单（不发布，用于预览） |
| `click-publish` | 点击发布按钮 |
| `publish-album-unsplash` | 从 Unsplash 下载图片并直接发布（默认使用收藏音乐） |

---

## 输入判断

1. 用户已提供 `标题 + 图片（本地绝对路径）`：进入 **图集发布流程**。
2. 信息不全：先补齐缺失信息，不要直接发布。

## 必做约束

- **发布前必须让用户确认最终标题、描述和图片列表**。
- **推荐分步发布**：fill-album → 用户在浏览器中确认 → click-publish。
- 图片必须使用**绝对路径**，禁止相对路径。
- 至少需要 1 张图片才能发布。
- 标题最多 55 个字符（中英文均按 1 个字符计）。
- 需要先有运行中的 Chrome，且已登录（用 `check-login` 验证）。

---

## 发布流程

### Step 1: 检查登录

```bash
python scripts/cli.py check-login
```

未登录则先引导用户完成登录（参考 dy-auth 技能）。

### Step 2: 确认发布内容

通过 `AskUserQuestion` 展示即将发布的内容（标题、描述、图片路径列表），获得明确确认后继续。

### Step 3: 写入临时文件（可选，标题/描述较长时）

将标题和描述写入 UTF-8 文本文件，避免命令行传参问题：

```bash
# 使用 --title-file 和 --desc-file
python scripts/cli.py fill-album \
  --images /abs/path/img1.jpg /abs/path/img2.jpg \
  --title-file /tmp/dy_title.txt \
  --desc-file /tmp/dy_desc.txt \
  --tags 旅行 美食
```

### Step 4: 分步发布（推荐）

```bash
# 步骤 1: 填写表单（不发布）
python scripts/cli.py fill-album \
  --images /abs/path/img1.jpg /abs/path/img2.jpg \
  --title "我的旅行日记" \
  --desc "今天去了一个很美的地方..." \
  --tags 旅行 风景 \
  [--cover-index 0]

# 步骤 2: 通过 AskUserQuestion 让用户确认浏览器中的预览

# 步骤 3: 用户确认后点击发布
python scripts/cli.py click-publish
```

### 一步到位发布（快捷方式）

```bash
python scripts/cli.py publish-album \
  --images /abs/path/img1.jpg /abs/path/img2.jpg \
  --title "标题" \
  --desc "描述" \
  --tags 标签1 标签2
```

---

### Unsplash 一键发布

自动从 `data/landmarks.json` 选取下一个未发布地标，下载图片并发布，默认使用收藏音乐：

```bash
python scripts/cli.py publish-album-unsplash --count 5
```

指定 Unsplash URL（覆盖自动选取）：

```bash
python scripts/cli.py publish-album-unsplash \
  --url "https://unsplash.com/s/photos/paris" \
  --count 8 \
  --music collect
```

标题/描述/标签自动从 `landmarks.json` 中对应地标的 `title`/`desc`/`tags` 字段读取，也可通过 `--title`/`--desc`/`--tags` 手动覆盖。

---

## 参数说明

| 参数 | 说明 |
|------|------|
| `--images path1 path2...` | 图片绝对路径列表（至少 1 张，必填） |
| `--title TEXT` | 标题（最多 55 字符） |
| `--title-file PATH` | 标题文件路径（优先于 --title） |
| `--desc TEXT` | 描述文案 |
| `--desc-file PATH` | 描述文件路径（优先于 --desc） |
| `--tags tag1 tag2...` | 话题标签（不含 #） |
| `--cover-index N` | 封面图片索引（默认 0=第一张） |
| `--port PORT` | CDP 端口（默认 9222，全局选项） |

---

## 处理输出

- **Exit code 0**：成功。输出 JSON 含 `success: true`。
- **Exit code 1**：未登录，提示用户先登录（参考 dy-auth）。
- **Exit code 2**：错误，报告 JSON 中的 `error` 字段。

---

## 失败处理

- **未登录**：提示用户执行登录流程（dy-auth）。
- **Chrome 未启动**：`ensure_chrome` 会自动尝试启动，失败则提示安装 Chrome。
- **图片路径无效**：提示用户检查路径是否存在且为绝对路径。
- **标题超长**：提示用户缩短标题（最多 55 字符）。
- **上传超时**：提示检查网络，可重试。
- **发布按钮未找到**：抖音页面结构可能已变更，检查 `selectors.py` 中的选择器。
- **图集 TAB 未找到**：脚本会记录警告并继续，可能当前页面已在图集模式。
