# 图像缩放 (cv.resize)

## 何时使用
用户想"缩放 / 改尺寸 / 调整大小 / 批量改分辨率"时。

## 用法
- 必填 `image`：输入图片工件 id。
- `width` / `height`：目标尺寸，至少给一个。
- `keep_aspect`：默认 true，只给一边时自动算另一边。

## 注意
- 输出 PNG 写入 `out/result.png`。
- " resize"（带空格）触发词用于匹配英文 "resize" 独立词，避免误伤 "presized" 类单词。
