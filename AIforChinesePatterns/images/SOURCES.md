# 图片来源与授权

| 文件 | 纹样 | 类别 | 寓意 | 来源 | 许可 |
|---|---|---|---|---|---|
| 002_宝相花纹.png | 宝相花纹 (Baoxiang Floral Pattern) | 植物花卉纹 | 庄严、富贵、圆满 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |
| 003_牡丹纹.png | 牡丹纹 (Peony Pattern) | 植物花卉纹 | 富贵、繁荣、华美 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |
| 005_莲瓣纹.png | 莲瓣纹 (Lotus Petal Pattern) | 植物花卉纹 | 清净、庄重、安宁 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |
| 006_卷草纹.png | 卷草纹 (Scroll Grass Pattern) | 植物花卉纹 | 生命力、延展、装饰韵律 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |
| 041_回纹.png | 回纹 (Key Fret Pattern) | 几何锦纹 | 循环往复、生生不息 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |
| 043_云雷纹.png | 云雷纹 (Cloud-Thunder Pattern) | 几何锦纹 | 神秘、礼制、祥瑞 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |
| 051_冰裂纹.png | 冰裂纹 (Crackle Ice Pattern) | 几何锦纹 | 雅致、清冷、自然变化 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |
| 092_团寿纹.png | 团寿纹 (Round Longevity Pattern) | 文字福寿与组合纹 | 圆满长寿、安康 | [Wenyang](https://github.com/dososo/chinese-traditional-patterns) | CC BY-NC 4.0 |

全部来自开源项目「中国传统纹样图鉴 Wenyàng」(100 张 1086×1448 高清卡片), 内容许可 CC BY-NC 4.0——本项目用于算法研究与论文 demo 属非商用范畴。

## 获取原图

原图 (8 张, 共约 20MB) 不入库。克隆 Wenyang 图鉴后按 manifest.json 的文件名复制到本目录, 并以其中的 sha256 字段校验:

```bash
git clone https://github.com/dososo/chinese-traditional-patterns /tmp/wenyang
# 按 manifest.json 逐条复制 002/003/005/006/041/043/051/092 八张
sha256sum images/*.png   # 对照 manifest.json
```
