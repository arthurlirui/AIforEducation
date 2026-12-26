# Artilus 品牌标志

**Artilus = Art + Nautilus**。以艺术启迪学习，以自然生长比喻逐步建构知识的过程。

推荐中文释义：**艺术启迪，自然生长**。
推荐英文标语：**Art inspires learning.**

## 当前界面油画版（2026-12-24 归档）

这一组独立使用 `artilus-oil-*` 命名，归档当前界面实际使用的油画鹦鹉螺及从同一张完整版中提取的手写字标。它不会覆盖下文保留的几何矢量研究版，也不替代旧文件名的引用。

### 文件、形态与用途

| 文件 | 实际格式与尺寸 | 用途与限制 |
|---|---|---|
| `artilus-oil-lockup.jpg` | RGB JPEG，1486×1062；与界面完整版源文件逐字节一致 | 图文完整版，适合品牌展示、说明页与来源复核。**保留 JPEG 原图，不含透明通道，也不把另制图片冒充原图。** |
| `artilus-oil-mark.png` | RGBA PNG，1024×1024；与无字透明源文件逐字节一致 | 无字鹦鹉螺成品，适合界面图标、头像及需要透明底的场景。源 alpha 范围为 0–255。 |
| `artilus-oil-wordmark.png` | RGBA PNG，953×393，包含真实透明像素与不透明笔触 | 从完整版原图提取的实际「Artilus」手写字标。适合浅色简洁背景上的文字标识与组合排版；保留干笔、飞白和原 JPEG 的细节限制。 |
| `artilus-oil-wordmark.svg` | SVG 容器，953×393 视图；内嵌同一张透明 PNG | 便于在支持 SVG 的网页或工具中复用，可用 `<img>` 引用。**这是 raster-embedded SVG（嵌入位图的 SVG），不是已矢量追踪的真实矢量路径，也不能无限无损放大。** |
| `archive_oil_logo.py` | 本地 Python/Pillow 归档脚本 | 重建、检查源文件并验证输出；只读取 `OilPaintingStudio` 中的源资产。 |

### 来源与制作方法

- 图文完整版只读来源：`OilPaintingStudio/gui/public/brand/artilus/artilus-lockup.jpg`，SHA-256 为 `42ba14c93b47b34b4ffa50bcb99780ab2c1b6d600d0b29dc0795ec4fdaf44a6e`。
- 无字透明版只读来源：`OilPaintingStudio/gui/public/brand/artilus/artilus-mark.png`，SHA-256 为 `9091ec9e5b025a62555f97dcfcf6f718b89049d8cdb7fbb3c3102ff8d00dfe4a`。
- 无字版的原图参考记录：`OilPaintingStudio/assets/brand/artilus-wordless/reference.jpg`（1501×1270 RGB JPEG）。它只作为来源记录读取，不修改，也不用它拼贴当前透明成品。
- 纯字标直接取自上述 `artilus-lockup.jpg`，通过两个限定字形空间的多边形遮罩排除螺壳，再做白底转 alpha、清理与裁切。**没有使用 Georgia 或其他字体重写「Artilus」，也没有手工伪造复杂 SVG 路径或生成式补画。** 两份输出均来自提取后的位图。
- 字标不是无损的原始分层设计稿：JPEG 压缩、局部抗锯齿和笔触边缘的限制仍会继承；本次不声称无限放大、印刷转曲或原笔画分层可编辑。深蓝色字标优先用于白色、珍珠白等浅底，深色反白版未在本次伪造生成。
- 本归档只记录文件来源与格式，不额外声称图像版权、商标或商用许可已经清查。

在仓库根目录可复现构建与检查（需要 Python/Pillow）：

```bash
py -X utf8 Artilus/brand/archive_oil_logo.py --build
py -X utf8 Artilus/brand/archive_oil_logo.py --verify
py -X utf8 Artilus/brand/archive_oil_logo.py --inspect
```

`--verify` 会检查文件可读性、尺寸、通道、透明范围、非空像素、JPEG/PNG 与源文件的逐字节一致性，以及 SVG 的内嵌 PNG 是否与字标成品一致。

**范围提示：下文色彩、字体、文件和使用建议均描述保留的几何矢量研究版，不是油画版的替代字标。**

## 几何矢量研究版：侧视鹦鹉螺

2026-12-23 根据用户反馈，放弃「正圆螺旋 + 附加书页」的原方案，参考真实鹦鹉螺的外壳侧视及腔室剖面照片重新设计。

- **不对称壳体**：区别一般的圆形涡纹，保留真实鹦鹉螺向右舒展的外形。
- **螺旋中心**：代表艺术探索的起点与持续的好奇心。
- **流动生长纹**：顺着壳体的自然方向绘制，以简化、均匀的线条代替不假思索的机械分格。
- **开放壳口**：寓意开放的学习空间。教育由字标和标语表达，不再叠加一个具象小书本符号。
- **人文衬线字标**：以 Georgia 等系统衬线字体构成主字标，兼顾美术馆的艺术感与教育出版物的可信度。

最终标志为独立绘制的矢量图形，**不嵌入、不拼贴参考照片**。照片仅用于本地形态研究，来源见 [`references/README.md`](references/README.md)。

## 色彩

| 颜色 | 色值 | 用途 |
|---|---|---|
| 深海蓝 | `#173E46` | 字标、外壳轮廓、单色标志、深色背景 |
| 陶珊瑚 | `#D47B5E` | 外壳生长纹、少量点缀 |
| 浅海青 | `#94C9BD` | 深色背景上的壳体轮廓 |
| 珍珠白 | `#F8F1E4` | 外壳、深色背景反白字标 |
| 贝壳白 | `#F7F3EA` | 主背景 |

## 字体

- 主字标：`Georgia → Palatino Linotype → Times New Roman → serif`
- 标语：`Avenir Next → Montserrat → Segoe UI → Arial → sans-serif`

无需下载字体即可预览；不同系统的字形可能略有差异。正式印刷或注册商标图样前，建议在设计软件中确定字体后转曲，避免跨平台替换。PNG 已保留本机实际渲染效果。

## 文件

| 文件 | 用途 |
|---|---|
| `artilus-logo.svg` / `artilus-logo.png` | 浅色背景横版主标志，PNG 1452×432 |
| `artilus-logo-reversed.svg` / `artilus-logo-reversed.png` | 深色背景横版标志，PNG 1452×432 |
| `artilus-mark.svg` / `artilus-mark.png` | 方形独立图标，适合应用图标、头像、收藏夹图标 |
| `artilus-profile-mark.svg` / `artilus-profile-mark.png` | 不带方形底板的侧视图，640×560 |
| `artilus-mark-mono.svg` / `artilus-mark-mono.png` | 白色或极浅背景上的单色侧视图 |
| `artilus-mark-sizes.png` | 128 / 64 / 32 px 小尺寸渲染复核图 |
| `artilus-preview.html` | 本地品牌与设计说明预览页 |

PNG 便于直接使用；SVG 是原始矢量文件，优先用于网页、UI 和后续编辑。

## 使用建议

- 横版标志的图标高度建议不低于 **28 px**；印刷不低于 **10 mm**。
- 独立图标建议不低于 **48 px**；在 **32 px** 使用时保留简化图，并先观察实际显示环境。
- 四周最小留白：不小于图标螺旋中心到壳缘距离的 **1/3**。
- 单色图标放在白色或极浅色的实底上，确保花纹为镂空负形。
- 不拉伸变形，不添加阴影或立体渐变，不改变生长纹方向，不把彩色字标直接放在复杂图片上。

## 名称使用提醒

「Artilus」是创意品牌命名方案。正式投入商业化、课程认证或公开传播前，仍应在目标国家/地区核查商标、应用商店名称和域名可用性；设计文件不代表已完成权利清查。
