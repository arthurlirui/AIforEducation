# DotArtKit 真实数据实验报告（E1-D 主对比 + E2-D 消融 + M3 训练）

> 执行日期：2026-11-29。依据 [docs/real_experiment_designs.md](../../../docs/real_experiment_designs.md) §1 设计执行。
> 运行配置：`config.json`（git HEAD、版本、种子、模型 SHA-256）。
> 一条命令复现：`py -X utf8 scripts/run_real_experiments.py --mode train && py -X utf8 scripts/run_real_experiments.py --mode main --max-images 35 && py -X utf8 scripts/run_real_experiments.py --mode ablation --max-images 35`

## 1. 数据（全部真实、CC0、可溯源）

- **测试集 35 张**：The Met Open Access（CC0），7 类 × 5 张
  （portrait / landscape / still life / animal / architecture / food / flowers），
  `test_images/manifest.json` 记录每张的 objectID / 标题 / 作者 / 年代 / 来源 URL / SHA-256。
- **训练集 20 张**：同源 CC0，题材与测试集错开，采集时排除测试集 objectID（防泄漏）。
- **数据可用性发现**：The Met 开放馆藏**没有任何公版抽象绘画**（Kandinsky / Mondrian /
  Kupka / Dove / Malevich / Delaunay 逐一核验均 isPublicDomain=false）——论文实验章节的
  "abstract" 类别无法用许可干净的真实数据填充，按设计方案的类别表改为 food / flowers，
  architecture 作为额外补充。**论文类别列表需同步修订。**
- 采集工具：`scripts/collect_test_images.py`。Met 旧版 collection API v1 已于 2026-10-01
  退役（HTTP 410），脚本使用 v1.1 Elastic 端点（limit/offset 分页）。

## 2. 过程中修复的三个 bug（真实数据实验的直接产出）

| # | 位置 | 问题 | 修复 |
|---|---|---|---|
| 1 | `dotartkit/learned.py` | `StipplePerceptualLoss.target_hist` 是 register_buffer 但 `train_depth_radius_net` 未调 `.to(device)`，CUDA 训练必崩（CPU 训练不显形） | 损失随模型迁移到 device |
| 2 | `dotartkit/learned.py` | 训练目标存在退化解：`depth_align` 用 min-max 归一比较（尺度无关），coverage 项可被"density→0"满足——实测训练后 density head 塌缩（p90≈0.02），渲染期复合密度归一化后变成尖峰场 | 增加 `depth_align` 幂律绝对锚定 + `density_align` 深度先验锚定；修复后学习半径图与锚点逐像素偏差 mean 0.35px、0% 像素偏差 >2px |
| 3 | legacy `compute_metrics`（**论文现有表格同款指标**） | 用**角落像素** `gray[0,0]` 判背景色；角落被点覆盖时整个背景被计为"最大连通块"（arch_02 实测：假 b_max=73.5% vs 真实 0.23%） | 改为以调色板背景色为基准；runner 另提供 `--mode recompute` 从已存 PNG 离线重算 |

**建议：论文现有 3 图表格（pumpkin/cat/pepper）全部用修复后指标重算后再引用。**

## 3. M3 协议修订

legacy `method_learned` 用"单层 20000 点 + 全半径范围（1–18px）"渲染，在真实图像的
近景区会让全部大点相切粘连（arch_02：半径图与 fixed 几乎相同，但单层 b_max 与三层
差异巨大）——崩溃与学到的映射无关，是渲染协议缺陷。修订为：**M3 走与 M2 完全相同的
三层管线（`depth_kusama_polka_core`），仅把学习半径图经幂律反解为等效深度注入**
（`learned_radius_patched`），M2/M3 的唯一差异 = 半径映射来源，消融语义干净。

> **勘误（2026-12-04 审阅补充）**："幂律反解为等效深度"的注入**并非学习半径的逐像素
> 复现**——`depth_aware_stipple` 每层有自己的 `(r_min_layer, r_max_layer, alpha_layer)`，
> 学习半径曲线（按模型全局 [1,18] 归一化为 t∈[0,1]）会被逐层仿射重标到该层区间
> （例：学习半径 10px 在细点层 r∈[1,5] 实际渲染 ≈3.1px）。M2 的固定幂律同样以每层
> 参数进入同一公式，故对比发生在"归一化半径曲线"空间，协议公平；论文描述 M3 时
> 应表述为"以学习映射替换幂律的归一化半径曲线"，勿声明逐像素复现。

## 4. E1-D 主对比结果（35 张真实图，mean±SD）

| 方法 | N_cc | B_max (%) | Coverage (%) | Time (s) |
|---|---|---|---|---|
| Secord（亮度单层基线） | 1062±402 | **0.23±0.04** | 49.9±2.8 | 39.5±2.0 |
| Ours（固定幂律，三层） | 4137±1543 | 0.55±0.43 | 30.1±11.8 | 38.5±5.3 |
| Ours（learned，三层） | 4159±2506 | 0.57±0.62 | 25.7±10.8 | 36.0±9.3 |

（LaTeX 版：`table_main.tex`；逐图数据：`raw/main_results.json`、`summary.csv`；渲染：`imgs/` 105 张）

**关键发现（与论文现有主张的对照）**：
1. **"B_max < 0.65%" 在真实数据上不成立**：fixed 中位数 0.42% 健康，但 **8/35 张超过
   0.65%**（最大 1.84%；learned 最大 3.71%）。论文的 0.65% 声明来自 3 张精选图，真实
   博物馆图像的长尾更重（architecture 类最差 0.86% 均值）。论文应改为报告
   median/mean±SD 并承认长尾，或引入自适应半径上限作为改进方向。
2. Secord 的 B_max 更低但机制不同：其覆盖率高达 49.9%（近半画布被点填满）、点数仅
   ~1062 —— 它用"少而匀的大点"换低粘连，牺牲了 Kusama 式图底分离与深度表达；
   我们的方法点数多 4 倍、覆盖率 30%（深度调制密度所致）。
3. learned ≈ fixed（B_max/Coverage/N_cc 均同量级）：锚定训练使学习映射贴近幂律，
   差异主要来自曲率项修正——与"learned 作为 drop-in 替代"的论文定位一致，
   但也说明当前学习组件的增益有限（诚实结论，见 §7 建议）。

## 5. E2-D 消融结果（35 图 × 6 配置）

| 配置 | B_max (%) | Coverage (%) |
|---|---|---|
| full | 0.55±0.43 | 30.1 |
| no_depth_emphasis | 0.50±0.53 | 28.7 |
| **no_cross_prune** | **3.85±6.67（7.0×）** | 31.4 |
| no_edge | 0.23±0.17 | 27.9 |
| no_bg_fill | 0.54±0.42 | 29.6 |
| no_semantic | 0.85±0.43 | 45.8 |

（LaTeX 版：`table_ablation.tex`；渲染：`imgs_ablation/` 210 张全量保存）

**关键发现**：
1. **跨层剪枝仍是最关键组件**（0.55%→3.85%，7 倍劣化）——论文核心主张在真实数据上
   成立；幅度与论文 pumpkin 单图的 0.3%→10.7% 不同，应替换为 35 图真实数字。
2. **两个与论文叙述不一致的诚实发现**：
   - `no_edge` 反而降低 B_max（0.23% vs full 0.55%）——边缘层贡献的是轮廓清晰度
     （视觉质量），不是抗粘连；论文不应把边缘层计入 B_max 改善来源。
   - `no_bg_fill` 对覆盖率影响仅 0.5pp（29.6% vs 30.1%），远小于论文宣称的
     horror-vacui 背景 ~4% 覆盖率贡献——该宣称需修正或重新归因。
3. `no_semantic` 使 B_max 2 倍化且覆盖率飙到 45.8%（失去前景感知归一化后密度场
   分布改变）——语义感知的价值在真实数据上可量化。

## 6. M3 训练记录

- 20 张真实训练图（512² 下采样）× 50 epochs，CUDA 24.8s；
- loss 6503→0.61（首 epoch 大值来自 coverage 项对初始大半径的惩罚）；
- 修复后密度头不再塌缩（锚定项生效）；半径图与幂律锚点偏差 mean 0.35px。
- 权重：`train/learned_radius_model.pt`；训练日志：`train/train_log.json`。

## 7. 对论文的修订建议与后续

1. experiments.tex 现有 3 图表格 → 用本报告 35 图真实数据替换（`table_main.tex`
   / `table_ablation.tex` 可直接 \input）；
2. "B_max < 0.65%" 主张改为 median + mean±SD 并讨论长尾；引用指标修复说明；
3. abstract/几何类（回纹式锐边缘）是 B_max 长尾来源，与 AIforChinesePatterns 的
   "文字/锐折角是 EFD 弱点"发现互证；
4. learned 组件当前增益有限——要么增强曲率项权重做扩展实验，要么在论文中收敛为
   "可行性验证"而非性能提升主张；
5. 设计方案中 **E3-D 用户研究**（需真人，20 分钟/人）与 **D-depth 深度编码定量**
   （需 DIODE/NYU GT 深度数据集，本机网络仅 Met 域可达，无法下载）本轮未执行，
   是下一步剩余工作。

## 8. 产物清单

```
results/real_2026-11-29/
├── config.json               # git HEAD / 版本 / 种子 / 模型 SHA-256
├── summary.json              # 主对比聚合 (mean±SD)
├── ablation_summary.json     # 消融聚合
├── summary.csv               # 逐图逐方法明细
├── table_main.tex            # 论文可直接引用
├── table_ablation.tex        # 论文可直接引用
├── raw/main_results.json     # 35 行逐图原始指标
├── raw/ablation_results.json # 210 行逐图×配置原始指标
├── train/learned_radius_model.pt + train_log.json
├── imgs/                     # 105 张主对比渲染
└── imgs_ablation/            # 210 张消融渲染
```
