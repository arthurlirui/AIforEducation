# 图像信息读取 (image.info)

## 何时使用
用户问"这张图多大 / 什么格式 / 尺寸是多少"等元信息查询时。

## 用法
- 必填 `image`：输入图片工件 id。

## 注意
- 输出 JSON 写入 `out/info.json`（width/height/mode/format）。
