# 基于真实数据的论文实验设计方案

> 生成日期：2026-11-29。针对 2026-11-29 全仓论文审阅发现的实验缺口（DotArtKit 实验缩水、GestureCoach 全部 \TBD、Canvas3D 占位数字、InkFlow 零实验），给出可执行的真实数据实验设计。
>
> **约束条件**（所有设计以此为前提）：
> - 硬件：单卡 RTX A4500 24 GB（Windows，可 WSL2）；IJCAI'27 摘要截稿约 2027-01-12、全文约 2027-01-19，**距今天约 6 周**。
> - 所有实验必须落在现有代码之上：`DotArtKit/scripts/run_ijcai_experiments.py`（batch/baseline/study/ablation 四模式）、`GestureCoach/data_collection/`（协议 01–08 + `run_technical_evaluation.py` + `ingest_videos.py` + `annotation_tool.py`）、`OilPaintingStudio/oilpainting_studio/revive/`（stage1–8 + `eval.py`）。

---

## 0. 全局原则（所有论文共用）

### 0.1 数据来源与许可
| 来源 | 许可 | 适用 |
|---|---|---|
| The Met Open Access | CC0 | DotArtKit 测试图、Canvas3D 油画 |
| Wikimedia Commons（公版名画扫描） | Public Domain | Canvas3D 水墨/壁画（选博物馆官方扫描，避免"数字敦煌"等条款不明的来源） |
| Unsplash | Unsplash License | DotArtKit 现代题材测试图（食物/花卉/人像） |
| Wenyang 中国传统纹样图鉴 | CC BY-NC 4.0 | ChinesePatterns（研究/论文用途允许，须署名非商用） |
| DIODE / NYU Depth V2 | 研究许可 | DotArtKit 深度编码定量评估（带 GT 深度） |

每份实验数据落一个 `manifest.json`（来源 URL、作者、许可、采集日期、SHA-256），与论文附录的 dataset statement 一致。

### 0.2 统计与报告标准
- 定量表一律 **mean ± SD**（30 图）并给 95% CI；用户研究用 **Wilcoxon 符号秩**（配对）或 **Wilcoxon rank-sum**（独立），多重比较 **Holm 校正**；学习效果用混合效应模型（被试随机效应）。
- 用户研究**预注册**（AsPredicted 或 OSF，1 天完成）：假设、样本量、排除标准、分析计划在数据采集前冻结。
- 每个实验目录统一：`results/<paper>/<exp-id>/{config.json, raw/*.json, figs/, table.tex}`，`config.json` 记录种子与命令行，保证一条命令复现。

### 0.3 伦理
- GestureCoach 参考数据采集与用户研究**必须走 IRB**（材料已备，见 §2）。
- DotArtKit / Canvas3D 的感知评分研究属于低风险评测，建议走所在单位简化伦理认定或豁免备案；问卷保留知情同意页。

### 0.4 六周主时间线（与各论文章节的 go/no-go 门）
| 周 | 日期 | 关键动作 | 门 |
|---|---|---|---|
| W1 | 11-29 ~ 12-05 | IRB 提交（P3）；DotArtKit 30 图收集+manifest；Canvas3D 15 画收集+SAM 辅助标注启动；revive/eval 真实指标模块开发 | — |
| W2 | 12-06 ~ 12-12 | DotArtKit batch+ablation 全量跑完（GPU ~3h）；Canvas3D stage2 真实化验证（TripoSplat/WSL2 或改口径）；GestureCoach 阈值校准框架 | **12-12：Canvas3D lifting 若不通 → 论文改口径** |
| W3 | 12-13 ~ 12-19 | Canvas3D 主对比+消融生成（GPU 夜间）；DotArtKit 用户研究上线 | — |
| W4 | 12-20 ~ 12-26 | Canvas3D 指标计算+用户研究；GestureCoach IRB 结果 | **12-15 前 IRB 未批 → P3 切 Plan B** |
| W5 | 12-27 ~ 01-02 | GestureCoach 真实技术评估（若 IRB 过，G1 采集启动）；全部表格 LaTeX 化；论文返修 | — |
| W6 | 01-03 ~ 01-12 | 摘要截止（01-12）；全文打磨至 01-19 | InkFlow 本周期不投（§4 决策） |

---

## 1. P1 — DotArtKit（Depth-as-Radius）

**要填的坑**：`paper/sec/experiments.tex` 宣称 30 图/6 类但表格只有 3 张图；Learned vs Secord/AdaIN 基线无数字；§Perceptual User Study 无结果。

### E1-D 主对比实验（30 张真实图 × 4 方法）
- **数据**：新建 `DotArtKit/test_images/`，6 类 × 5 张 = 30 张，1024×1024：
  ①人像（Met CC0 肖像画 + Unsplash 人像）②动物 ③食物 ④花卉 ⑤风景 ⑥静物。
  图像选取标准写入 `test_images/manifest.json`：主体单一、景深可辨、无大面均匀背景。
- **2026-11-29 执行记录与修订**：数据全部改用 The Met Open Access (CC0) 采集
  （Unsplash 计划取消——单源许可链更干净）；实际类别为 **7 类 × 5 张 = 35 张**：
  portrait / landscape / still life / animal / food / flowers + 额外补充
  architecture。**abstract 类无法采集**：The Met 开放馆藏中 20 世纪抽象绘画
  全部非公版（Kandinsky/Mondrian/Kupka/Dove 等逐一核验均 isPublicDomain=false），
  这是数据可用性的真实约束，论文实验章节的类别列表需同步修订。
  Met 旧版 collection API v1 已于 2026-10-01 退役（HTTP 410），采集脚本
  使用 v1.1 Elastic 端点；测试集采集时排除训练集 objectID 防泄漏。
  采集脚本：`DotArtKit/scripts/collect_test_images.py`。
- **方法**（`run_ijcai_experiments.py --mode batch` 与 `--mode baseline` 已支持）：
  M1 Secord 均匀点绘基线；M2 固定幂律映射（α=1.4）；M3 Learned（`learned.py`，先跑 `train_depth_radius_net` 得到 `learned_radius_model.pt`，训练用 DIODE 训练子集）；M4 本文完整方法（三层+剪枝+语义双色）。
- **指标**（脚本已含 n_cc / b_max / coverage，需补两项）：
  - 既有：最大 blob 比 B_max、覆盖率、半径动态范围、点数、运行时间；
  - **新增 D-depth**：在 **DIODE 户外/室内各 5 张（带 GT 深度）** 上计算渲染半径场与 GT 深度的 Spearman ρ（验证"深度确实被编码"这一核心主张，M1 应显著低于 M2–M4）；
  - **新增 D-learned**：M3 vs M2 的半径预测 MAE + 感知损失分解。
- **预算**：~64 s/图 × 30 × 4 ≈ 2.2 h GPU（A4500），一夜完成。
- **产出**：`table_main.tex`（30 图 mean±SD，替换现有 3 图表）+ `table_depth_fidelity.tex`（新增小节）。

### E2-D 消融（--mode ablation，脚本已支持）
在 30 图全量上跑 5 个变体：去跨层剪枝 / 去边缘层 / 去背景层 / 去语义双色 / 去 horror-vacui。产出替换现有消融表（现有数字基于 3 图，需 30 图重算）。

### E3-D 用户研究（--mode study 生成协议，线上执行）
- **设计**：被试内。N=24（功效分析：Wilcoxon 配对，中等效应 d=0.5，α=.05 双侧、power .80 需 ~23 对）。每人看 15 对图（30 图抽一半，M4 vs M1 与 M4 vs M2 各半，左右位置平衡），二选一 + 对胜者打 3 个 7 点 Likert（风格相似度/深度感知/整体偏好）。
- **平台**：自托管单页 Web 表单（FastAPI，复用 OilPaintingPlatform 骨架）或 PsyToolkit；预计 20 分钟/人，1 周收满。
- **分析**：胜率 vs 50% 的二项检验 + Likert 的 Wilcoxon，Holm 校正；报告胜率 95% CI。
- **产出**：`table_user_study.tex` + 重写 `sec/experiments.tex` §Perceptual User Study 的结果段。

### E4-D 曲率扩展（可选加分项，不阻塞投稿）
把 `depth_curv`（E_geo）作为 M5 加入对比（30 图 B_max 对比已有内部数据：pumpkin 0.39%→0.11%）。若 W3 有余力，加入主表并扩写 method 一段；否则留给第二篇论文。

### ✅ E1-D / E2-D / M3 执行结果（2026-11-29 完成）

真实执行完毕，结果与完整报告见 `DotArtKit/results/real_2026-11-29/REPORT.md`。
要点：
- **35 张真实图（Met CC0）× 3 方法 + 35×6 消融全部跑完**，表格/JSON/315 张渲染落盘，
  217 项测试全绿；
- **修复 3 个 bug**（损失 device 迁移、训练目标退化解、**B_max 指标角落像素缺陷——
  论文现有表格同款指标**），M3 协议修订为三层管线仅注入学习半径；
- **诚实发现**："B_max < 0.65%" 主张在真实数据上不成立（8/35 超阈值，最大 1.84%，
  中位数 0.42% 健康）；跨层剪枝 7× 劣化的核心主张成立；no_edge 反而降 B_max、
  no_bg_fill 覆盖率贡献远小于论文宣称的 4%——论文实验章节需按真实数字重写；
- **未执行**：E3-D 用户研究（需真人）、D-depth（DIODE/NYU 不可达，本机网络仅 Met 域）。

---

## 2. P3 — GestureCoach

**要填的坑**：`sec/results.tex` 全部 \TBD；偏差 precision 0.40（合成数据）；保真度/消融 A1–A5/学习效果 H1–H4/主观感知全空。**IRB 是 critical path，W1 立即提交。**

### G0 IRB 提交（W1，零开发量）
`data_collection/01_IRB_application.md` 已备好（酬金、时间线齐全），本周内走流程提交。**Go/No-Go：12-15 未获批准 → 切 Plan B（见下）。**

### G1 参考数据采集（真实画家数据）
- **规模**：5 位水墨画家 × 每人 2 幅小画 × 15 min，固定三阶段脚本（起稿/铺色/细节各 5 min），双机位（正面 + 侧 45°）1080p60。
- **加工**：`ingest_videos.py` 入库 → `annotation_tool.py` 按三阶段切分 + 标注笔画事件；`04_data_collection_protocol.md` 与 `05_annotation_guidelines.md` 照章执行。
- **产出**：技法模板库（每位画家一套）+ 数据集统计表（论文 §Experimental Setup 的 \TBD 数量/时长全部填实）。

### G2 技术评估真实化（修 precision 0.40）
- **协议**：**留一画家交叉验证（leave-one-artist-out）**：用 4 位画家数据校准四轴偏差阈值（每轴在验证集上最大化 F1），第 5 位做测试；轮换 5 次。
- **指标**：PCK@0.1、逐窗延迟、端到端 FPS、偏差四轴 P/R/F1（**真实数据 + 校准后阈值**，预期 precision 从 0.40 显著回升——这本身就是论文的一个点：合成→真实的域差距及校准）、阶段分割 F1（Bi-GRU+ST-GCN 需先在 G1 上训练，5 折交叉）。
- **工具**：`run_technical_evaluation.py` 已有，替换数据源即可。

### G3 保真度评估（过程-产品）
- **设计**：从 G1 每位画家的三阶段参考中，请 6 名初学者临摹"铺色"阶段（每人 2 幅，共 12 份画稿），600 DPI 扫描 + 仿射配准后算 PSNR/SSIM/LPIPS/笔画骨架 IoU，SSIM 热图做定性图。
- **注意**：论文 limitation 已自评"保真度≠艺术价值"，报告中须配上两位盲评者的构型质量 Likert（`08_expert_scoring_rubric.md`）作为补充。

### G4 消融 A1–A5（真实数据子集）
A1 DTW 代价（α/β 网格）、A2 规则 vs 规则+LLM、A3 刚性/弹性拆解、A4 阶段感知匹配开关、A5 遮挡处理开关。在 G1 的 5 折上跑，各报 F1/延迟。

### G5 用户研究（完整版，若 IRB 及时）
- **修订原协议**（原 4 组 × 30-40 人 5 次会话在 6 周内不可行）：**3 组 × 12 人 = 36 人**（完整 GestureCoach / 仅可视化骨架 / 视频教程对照；"延迟反馈"组改为组内条件：完整组每次会话末回看一次延迟汇总）。**3 次 × 40 min 会话压缩到 2 周**内完成；前-后测各画一幅同构型静物。
- **测量**：后测画稿由 3 位盲评者按 `08_expert_scoring_rubric.md` 五维评分（ICC>0.85 达标）+ 保真度指标（G3 管线）+ NASA-TLX + 采纳率（反馈条目点击/执行比）。
- **分析**：H1 学习增益（3×2 混合 ANOVA：组间组×前/后组内）、H2 采纳率、H3 感知、H4 过程-产品相关（Spearman）；Holm 校正；预注册先行。
- **风险**：IRB 4 周 → 12 月底才批 → 用户研究最早 1 月中结束，**赶不上 01-12**。

### Plan B（IRB 延迟时的投稿口径）
IJCAI'27 版只含 **G1–G4 真实技术结果**（画家数据若 12 月下旬能录到 2-3 位也可先做小规模技术评估）+ N=8 pilot 学习效果，全部标注 preliminary；完整 G5 用户研究投 **AIED 2027 或 CHI 2027**（这类过程教学研究在 AIED 更对口）。论文 §5.4 Status of Pending Data 诚实改写。

---

## 3. P4 — Canvas3D

**要填的坑**：`sec/experiment.tex` 全部数字是基于设计阈值的占位估计（`IMPROVEMENT_NOTES.md` 自认）；3 个 figure 是 fbox 占位；`revive/eval.py` 只有 3 个 proxy 指标（颜色直方图/边缘 IoU/深度方差）。

### C1 真实数据集（论文口径从 50 画收缩到 15 画，或宣称 50 但本周期先完成 15）
- **构成**：15 幅测试画 = 8 油画（The Met CC0，含人物/静物/风景）+ 5 水墨（Wikimedia 公版博物馆扫描）+ 2 壁画风（公版复制品）。选画标准：≥3 个可分割前景实例、构图有明确前后景。
- **标注**：SAM 辅助 + 人工精修实例 mask（预算 2 h/幅 ≈ 30 人时，W1–W2 完成）；线稿 2 套/幅（1 位插画师 + 1 位作者，SketchComp 的输入）；"GT 相机轨迹"改为**固定协议轨迹**（每幅 B-spline ±30° 环绕 + 一条 ±60° stress 轨迹），论文措辞同步修改——没有多视角真值就不该声称 GT。
- **产出**：`revive/data/paintinganim15/` + `manifest.json` + 论文 §Experimental Setup 改写。

### C2 3D lifting 真实化（W2 决策门）
现状：`stage2/triposplat.py` 导入即抛异常，实际走深度反投影 mock。两条路：
- **路 A（首选）**：WSL2 下跑 TripoSplat 前馈推理（单图 3DGS，24 GB 可容纳推理）；W2 周内验证 3 幅画的效果，用渲染-输入一致性（CLIP-I、mask IoU）确认可用。
- **路 B（回退）**：论文方法如实改写为"深度反投影 3DGS 初始化 +（可选）逐物体 2DGS 精化"，把 TripoSplat 移到 future work——诚实口径比占位数字重要。
- **注**：SAM 3D 方案（`SAM3D_research_report.md`）**本周期排除**——它要求 Linux + ≥32 GB VRAM，A4500 24 GB 不满足；该方案保留为下一周期计划。

### C3 真实指标模块（W1 开发，替换 `revive/eval.py`）
新建 `revive/eval_real.py`，依赖 `open_clip`（CLIP-I）、`lpips`（LPIPS-AlexNet）、`cd-fvd`（I3D FVD）：
| 指标 | 协议 |
|---|---|
| CLIP-I | 生成视频每帧 vs 原画，帧均值 ± 帧间 SD |
| LPIPS | 同上 |
| FVD | 25 帧视频 vs 原画 Ken Burns 实拍序列（每幅以固定缓慢推拉渲染的"伪视频"作参考分布，协议写入论文） |
| Disocclusion-PSNR | 对 stress 轨迹帧：可见区域（深度测试通过）的 inpaint 区域 vs 周边外推均值的 PSNR——**须在论文中明确定义此协议**，因不存在新视角真值 |
| Composition-IoU | 线稿前景区域 vs 渲染首帧分割 silhouette 的 IoU |
- 每个指标先在 2 幅画上做 sanity check（W2），再全量。

### C4 主对比（4 个可本地跑的基线 + 本文）
| 方法 | 实现来源 |
|---|---|
| Direct-I2V (Wan2.2) | `stage5/workflow.py` 的 wan 工作流，去掉几何条件 |
| Direct-I2V (LTX-2.3 IC-LoRA) | 同上 ltx_iclora 模板 |
| 2DGS 反投影重渲染 | stage2 mock 路径 + stage4 surfel 投影 |
| OilPaintingRevive | 旧管线（论文已将其定位为基线） |
| Canvas3D（完整） | stage1–5 全流程 |
LivePortrait 人像子集：若 W3 有余力在 3 幅人像画上加跑，否则从论文表格删除该行（不可跑的行不要留）。

### C5 消融（5 画子集 × 4 变体）
去前馈 3D lifting / 去深度 ControlNet / 去轮廓配准 / 去深度 inpainting——对应论文 Table 2 的四行全部重算真实数字。

### C6 用户研究（线上，W3–W4）
N=24，每人看 10 组视频对（15 画抽 10，Canvas3D vs OilPaintingRevive + Canvas3D vs Direct-I2V 各半），3 个 5 点 Likert（艺术风格保真/运动自然/构图意图遵循）+ 强制二选一。Wilcoxon + Holm；预注册。

### C7 预算与排序
- 生成：~14 min/画 × 15 画 × (5 方法 + 4 消融×5 画) ≈ 24 h GPU → 3 个夜间跑完；
- 24 GB 边界：Wan 分支用 bf16 + attention slicing；LTX 走 2B distill。若 OOM，帧数从 25 降到 17 并在论文注明。
- **Go/No-Go：12-12 C2 路A不通 → 走路 B 并在 W3 修改论文方法章节**；12-19 指标 sanity check 不过 → 压缩到 10 幅画。

---

## 4. P2 — InkFlow：本周期决策为「不投，保留 scoped 方案」

**理由**：零代码零实验 + 与 Canvas3D 抢同一块 A4500，6 周内两者不可兼得；Canvas3D 数字已是占位、必须优先真实化。

若坚持本周期投稿，唯一可行的是如下缩水方案（**二选一，W1 内决定**）：
- 数据：12 幅公版山水（Wikimedia），半自动标注（U-Net 初筛 + 人工 2 h/幅）；
- 训练：Wan2.1-**1.3B**-I2V + 两个 5M 参数 ControlNet 分支，12 画 × 4 帧 clip 微调（A4500 上 ~2 天）；
- 对比：仅 2 基线（plain I2V / 仅线稿单条件）；
- 指标：FVD / LPIPS / CLIP-I + 墨色直方图 EMD + 留白率（后两项是本文特色指标，必须报）；
- 评估：6 位水墨背景评分者成对比较（无时间做 20+ 人研究）。
即使全部顺利，这也只是 workshop 短文水平。**建议：转投 IJCAI AI4Art workshop 或推迟到下一投稿周期**，主线 GPU 让给 Canvas3D。

---

## 5. P5 — AIforChinesePatterns（前瞻：为论文预置实验）

无论文，但实验设计先立起来，写作时直接引用：
- **数据**：50 张纹样（Wenyang 8 张 + 博物馆开放藏品纹样 42 张，覆盖团花/卷草/几何/文字四大类）；
- **量化**（全部已有代码可算）：部件分解 RMS 与压缩率、同形聚类**纯度 vs 两位标注者的人工母题分组**（报 Cohen's κ 与聚类 P/R）、对称归并前后的 Spec 体积对比、端到端耗时；
- **基线**：potrace/autotrace 通用矢量化 + 直接 EFD 不归并（证明"对称归并"贡献）；
- **专家评估**：5–6 位艺术史/设计背景评分者，修复保真 5 点 Likert + 可编辑性排序；
- **已知弱点如实报**：文字类（团寿）RMS 115 px 与冰裂 268 px 写入 limitation，配合"分段编码"future work。

---

## 6. 执行顺序总览（个人周历）

1. **本周（W1）三件事并行**：① GestureCoach IRB 提交；② DotArtKit 30 图收集 + 一夜跑完 E1/E2；③ Canvas3D 15 画收集 + 标注启动 + `eval_real.py` 开发。
2. **W2 起每周一个 go/no-go**（12-12 Canvas3D lifting、12-15 GestureCoach IRB、12-19 Canvas3D 指标）。
3. **GPU 夜间排队**：W2 DotArtKit → W3–W4 Canvas3D 生成；InkFlow 不占卡。
4. **所有用户研究共享一套基础设施**：同一 FastAPI 表单模板 + 预注册模板 + 同一统计脚本，三个研究（D/C/G）只换刺激材料。

---

## 附：各实验 → 论文章节映射表

| 实验 | 填入位置 | 替换内容 |
|---|---|---|
| E1-D/E2-D | `DotArtKit/paper/sec/experiments.tex` Table 1–2 | 3 图表 → 30 图 mean±SD |
| E3-D | 同上 §Perceptual User Study | 空段 → 胜率+Likert 表 |
| D-depth | 同上新小节 | （新增）深度编码定量验证 |
| G1–G4 | `GestureCoach/latex/IJCAI2027/sec/results.tex` | 合成数字 → 真实+LOAO 校准；\TBD 填实 |
| G5 | 同上 §5.2/5.3 | \TBD → 混合 ANOVA 结果（或 Plan B pilot） |
| C1–C5 | `OilPaintingStudio/paper/Canvas3D/sec/experiment.tex` Table 1–2、Fig 1–3 | 占位估计 → 真实数字；fbox → 真图 |
| C6 | 同上 §User Study | 估计值 → 真实评分 |
| §4/§5 | （InkFlow 不动；ChinesePatterns 待写论文时启用） | — |
