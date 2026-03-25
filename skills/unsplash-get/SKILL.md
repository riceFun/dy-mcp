---
name: unsplash-get
description: |
  从 Unsplash 下载高质量图片。通过 Chrome 浏览器打开 Unsplash 页面，
  自动滚动加载并批量下载免费图片到本地。
  当用户要求从 Unsplash 下载图片时触发。
metadata:
  openclaw:
    requires:
      bins:
        - python3
        - uv
    emoji: "📷"
    os:
      - darwin
      - linux
---

# Unsplash 图片下载

通过 CDP 浏览器自动化从 Unsplash 下载图片，无需 API Key。

## 命令

```bash
# 下载 nature 专题（默认）
python scripts/cli.py unsplash-get --count 10

# 指定其他专题/搜索页
python scripts/cli.py unsplash-get \
  --url "https://unsplash.com/t/travel" \
  --count 10 \
  --output-dir /Users/me/Downloads/travel
```

## 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--url` | Unsplash 页面 URL | `https://unsplash.com/t/nature` |
| `--count` | 下载数量 | `10` |
| `--output-dir` | 保存目录（绝对路径） | `data/unsplash/` |

## 输出

返回 JSON，包含 `paths` 字段（本地绝对路径列表），可直接传给 `fill-album --images`。

## 注意

- 自动跳过 Unsplash+ 付费图片
- 需要 Chrome 处于运行状态（会复用现有 Chrome 实例）
- 图片保存为 `{photo_id}_{序号}.jpg`
