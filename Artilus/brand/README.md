# Artilus 品牌标志

**Artilus = Art + Nautilus**。以艺术启迪学习，以自然生长比喻逐步建构知识的过程。

推荐中文释义：**艺术启迪，自然生长**。
推荐英文标语：**Art inspires learning.**

## 油画版及当前网页 SVG（2026-12-24 归档 · SVG 矢量重绘）

当前网页使用 `artilus-oil-*.svg` 油画品牌家族。SVG 均包含可直接编辑的真实路径，**没有内嵌 JPEG/PNG，没有 `<image>` 位图，也没有字体依赖**；归档 JPEG/PNG 仍保留用于来源核对。

### SVG 文件与布局

| 文件 | 尺寸与内容 | 用途 |
|---|---|---|
| `artilus-oil-word.svg` | 1430×430 · 左图形、右字标 · 浅底 | 网页导航栏、横版展示 |
| `artilus-oil-word-reversed.svg` | 1430×430 · 深青底 + 反白字标 | 深色主题导航栏 |
| `artilus-oil-lockup.svg` | 1486×1062 · 原图完整构图 · 浅底 | 品牌展示、说明页 |
| `artilus-oil-lockup-reversed.svg` | 1486×1062 · 原图完整构图 · 深底 | 深色展示环境 |
| `artilus-oil-mark.svg` | 1024×1024 · 透明背景 · 纯鹦鹉螺图形 | 页脚、收尾条和独立图标 |
| `artilus-oil-wordmark.svg` | 953×393 · 透明背景 · 「Artilus」手写字标 | 首页 Hero、浅色简洁背景的文字标志 |

导航使用单独排版而不是直接缩小原图：原完整图为 1.4:1，不支持缩到 44px 后保持文字可读；导航横版在与原图相同的系列图形上重新排布为左图形、右字标。

`build_oil_svg.py` 使用 OpenCV 对归档油画图形做颜色聚类、区域轮廓重建与平滑，字标使用透明轮廓提取后转为矢量路径；这保留了油画的色块与干笔风格，但不是原分层设计稿，也不声称是逐像素照原图矢量化。运行此脚本需要 Python、Pillow、OpenCV 和 NumPy。

### 原始归档文件

| 文件 | 实际格式与尺寸 |
|---|---|
| `artilus-oil-lockup.jpg` | RGB JPEG，1486×1062；与界面完整版源文件逐字节一致；网页目录对应 `artilus-oil-word.jpg`。 |
| `artilus-oil-mark.png` | RGBA PNG，1024×1024；与无字透明源文件逐字节一致；网页目录对应同名文件。 |
| `artilus-oil-wordmark.png` | RGBA PNG，953×393；从完整版提取的实际手写纯文字版本。 |
| `archive_oil_logo.py` | 本地 Python/Pillow 归档脚本；只恢复归档位图，不会把新 SVG 覆写为位图内嵌版。 |
| `build_oil_svg.py` | 从归档位图生成以上真正的 SVG 路径文件。 |

### 来源与制作方法

- 图文完整版只读来源：`OilPaintingStudio/gui/public/brand/artilus/artilus-lockup.jpg`，SHA-256 为 `42ba14c93b47b34b4ffa50bcb99780ab2c1b6d600d0b29dc0795ec4fdaf44a6e`。
- 无字透明版只读来源：`OilPaintingStudio/gui/public/brand/artilus/artilus-mark.png`，SHA-256 为 `9091ec9e5b025a62555f97dcfcf6f718b89049d8cdb7fbb3c3102ff8d00dfe4a`。
- 无字版的原图参考记录：`OilPaintingStudio/assets/brand/artilus-wordless/reference.jpg`（1501×1270 RGB JPEG）。它只作为来源记录读取，不修改，也不用它拼贴当前透明成品。
- 纯字标通过两个多边形空间隔离螺壳与字形，再做白底转 alpha；没有用 Georgia 或其他字体重写「Artilus」。接下来将其透明轮廓平滑为 SVG 路径，不是字体排版替代。
- 本归档只记录文件来源与格式，不额外声称图像版权、商标或商用许可已经清查；正式发布前应按需求进行品牌与素材权利核验。

在仓库根目录可复现检查（位图归档只需 Python/Pillow）：


```bash
py -X utf8 Artilus/brand/archive_oil_logo.py --verify
py -X utf8 Artilus/brand/archive_oil_logo.py --inspect
```

`--verify` 检查归档文件、原始位图逐字节一致性、预览引用有效，以及当前 SVG 确实是路径格式、没有嵌入位图。

**范围提示：下文色彩、字体和使用建议是历史几何矢量研究记录；当前网页以本节的油画 SVG 为准。**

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
