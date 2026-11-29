# 图像去噪 (cv.denoise)

## 何时使用
用户想把一张图片"去噪 / 降噪 / 平滑"，或提到中值滤波、高斯滤波时。

## 用法
- 必填参数 `image`：输入图片的工件 id。
- `method`：`median`（椒盐噪声首选）或 `gaussian`（高斯噪声首选），默认 median。
- `size`：滤波强度 1–15，越大越模糊，默认 3。

## 注意
- 输出为 PNG，写入 `out/result.png`。
- 用户没说方法时默认 median；提到"高斯"就用 gaussian。
