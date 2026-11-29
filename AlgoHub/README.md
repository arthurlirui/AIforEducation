# AlgoHub — Agent 驱动的通用算法中台 设计方案 v0.2

> 状态：**后端 M1–M3 已实现**（2026-11-30，91 项 pytest 全绿）——插件注册表 / PlanSpec / 内容寻址工件库 / 执行器+SSE / REST API / probe 观测 SDK / 技能系统+内置技能×4 / AST 沙箱 / LayeredAgent(规则→技能→LLM 修复循环) / replan / 动态沉淀飞轮 / dotartkit+fcp 适配器 / hosts 观测 API / 技能导入安全检查。**未实现**：Vue3 前端、Pydantic AI 实测（pydantic_ai 未装，接口就位降级纯规则）、CLI 白名单实机验证、多宿主部署。启动：`cd AlgoHub && py -m algohub`（默认 127.0.0.1:8720，配置 `algohub.yaml`）。
> 日期：2026-11-29（v0.2 设计稿），2026-11-30（后端实现）
> 定位：monorepo 第八个子项目。**通用算法中台**：Agent 嵌入各软件/网页后端运行，通过观测 API 读取软件/用户/后端运行信息；遇到界面未覆盖的算法需求（滤波、CV 常见操作等）时，Agent **接管任务**，调用合适的开源库与工具完成；能力以"插件 + Skill + 动态代码"三层扩展。

---

## 0. v0.1 → v0.2 变更摘要

| # | v0.1 | v0.2 | 动因 |
|---|------|------|------|
| 1 | LLM 只编排**预注册插件**，绝不执行代码 | **能力三层**：插件 / Skill / 动态代码沙箱，Agent 可接管界面没做过的任务 | 核心新需求："用户的处理要求需要用到滤波或 CV 常见算法，当前界面往往没有设计或没有接口，这时智能体能够接管" |
| 2 | Agent 循环自研（薄封装） | **Agent 运行时采用开源方案**（推荐 Pydantic AI），Skill 机制对齐开源约定 | 核心新需求："agent 的模块是否可以用开源的方案，通过设计 skill 来解决" |
| 3 | （无） | 新增**观测层 Probe**：SDK 嵌入宿主后端/桌面软件，暴露软件/用户/运行时信息，Agent 以工具读取 | 核心新需求："通过设计的 api，读取软件、用户、后端的运行信息" |
| 4 | PlanSpec 步骤只有 `tool` | 步骤类型扩展为 `tool / skill / code / cli`，信任分级审批 | 支撑三层能力 |
| 5 | 单机单宿主 | 宿主注册表：中台可观测/调度局域网内多个宿主 | 观测层自然延伸 |

保留 v0.1 的：内容寻址工件库、执行器（队列/GPU 互斥/取消/缓存）、Plan-then-Execute 审计骨架、FastAPI+Vue3 技术栈。

### 0.1 两个设计问题的直接回答

**Q1：agent 模块能否用开源方案？**
能，且推荐用。选型结论（详见 §6）：**Pydantic AI 作为 Agent 运行时**——pydantic v2 原生（本仓库五个子项目已有 pydantic 文化）、OpenAI-compatible 端点直连 GLM、**原生 Skills 支持**（skills/ 目录 + SKILL.md 按需加载）、人工审批工具调用（human approval）、OTel 观测。但边界要清楚：开源框架解决的是 **30% 的通用件**（agent 循环、工具调用协议、重试修复、观测埋点）；**70% 的领域件必须自研**——插件协议、Skill 生态与审核、工件库、沙箱策略、Probe 观测契约。为此设计一个 `AgentRuntime` 薄接口，开源框架只是其默认实现，可替换（LangGraph 为升级路径）。

**Q2：用 Skill 解决 agent 设计问题？**
是，Skill 是正确的扩展抽象。它把"Agent 遇到某类任务该怎么处理"的知识**从代码里挪到声明式文件**（指令 + 参数化脚本 + 清单），Agent 按需加载、照章执行。Skill 有四个来源形成能力飞轮（详见 §4.2）：**内置**（随平台发布的常用算法集）→ **社区导入**（目录约定兼容开源生态）→ **动态沉淀**（Agent 接管成功后把生成的代码提炼为 Skill，人工审核入库）→ **手写**。界面没做的算法，第一次由 Agent 写代码接管，之后就是一条 Skill 直通——系统越用能力越全，这正是"根据任务类型扩展"的机制化答案。

---

## 1. 背景与目标

### 1.1 现状痛点

| 问题 | 表现 |
|------|------|
| 算法入口分散 | 七个子项目各自为政：tkinter / pywebview / Web 三种 GUI，跨项目管线只能手写脚本 |
| 界面能力固化 | 用户想要"中值滤波去噪""批量去水印"这类**常见但界面没设计**的操作时，无接口可用，只能提需求等开发 |
| Agent 与宿主割裂 | 各项目的 LLM 调用（剧本/课程/反馈）不知道宿主软件的运行状态、用户在做什么，无法提供上下文感知的接管 |
| LLM 用法各异 | 五个子项目各自接 LLM，没有统一的"LLM 编排算法"层 |

### 1.2 目标

1. **观测**：宿主（网页后端/桌面软件）嵌入 Probe SDK，Agent 通过只读 API 读取软件信息、运行状态、用户上下文。
2. **接管**：界面没有的能力，Agent 三层递进——调 Skill → 生成代码在沙箱执行（调用 cv2/scipy/skimage/ffmpeg 等开源工具）→ 沉淀为 Skill 供复用。
3. **统一**：既有算法仍以 v0.1 的插件协议接入（最快路径、类型安全、可缓存），Skill 与动态代码作为长尾覆盖。
4. **安全**：分层信任 + 审批；动态代码只进受控沙箱，AST 静态检查 + 资源限制 + 人工 diff 确认。

### 1.3 非目标

- 不做多租户/公网部署（单机与局域网研究工具）。
- 不做通用编程 agent（接管范围限定为"数据处理/图像/媒体类算法任务"，有工具与资源约束）。
- 不替换各子项目现有 GUI，只做旁路汇聚与增强。

---

## 2. 总体架构

```
┌────────────────────────────────────────────────────────────────────────┐
│  前端工作台 (Vite + Vue3 + Pinia)                                        │
│  算法广场 │ 智能编排(对话+DAG+代码diff确认) │ 任务中心(SSE) │ 画廊(血缘)  │
│  技能库(内置/社区/沉淀审核) │ 观测面板(宿主健康/运行信息)                 │
└──────────────────────────────┬─────────────────────────────────────────┘
                        REST + SSE (http://127.0.0.1:8720)
┌──────────────────────────────┴─────────────────────────────────────────┐
│  API 层  FastAPI                                                       │
│  routers: catalog / skills / plans / tasks / artifacts / hosts / chat  │
├────────────────────────────────────────────────────────────────────────┤
│  Agent 运行时  (开源: Pydantic AI, 薄封装为 AgentRuntime 接口)          │
│  意图路由(规则) → Skill 匹配 → PlanSpec 规划(tool/skill/code/cli 步)   │
│  代码生成(AST 检查) → 分级审批 → 执行监控 → 失败 replan                 │
├────────────────────────────────────────────────────────────────────────┤
│  能力三层                                                               │
│  T1 插件注册表 (AlgorithmSpec, v0.1 保留)                               │
│  T2 Skill 库 (SKILL.md + 参数化脚本 + manifest, 四来源飞轮)             │
│  T3 动态接管 (LLM 生成代码 → 受控沙箱 → 白名单 CLI → 沉淀)              │
├────────────────────────────────────────────────────────────────────────┤
│  执行层  TaskRunner (线程池/GPU 信号量/取消/缓存)                        │
│          Sandbox (工作区隔离/超时/内存/AST 检查/环境裁剪)                │
├────────────────────────────────────────────────────────────────────────┤
│  观测层  Host Registry (hosts.yaml) + Probe 客户端工具                   │
├────────────────────────────────────────────────────────────────────────┤
│  存储  SQLite(SQLModel) + 内容寻址工件库 (sha256, v0.1 保留)             │
└────────────────────────────────────────────────────────────────────────┘
          ▲ Probe 契约 (只读 HTTP: /algohub/probe)
┌─────────┴──────────────────────────────────────────────────────────────┐
│  宿主系统 (各子项目)                                                     │
│  ArtRealm3D 后端   HistorySandbox 后端   PaintingStudio GUI:8710        │
│  → 嵌入 algohub-probe SDK (FastAPI router)                              │
│  DotArtKit tkinter 编辑器   fcp 桌面 GUI   OilPaintingPlatform          │
│  → algohub-probe sidecar (后台线程 localhost HTTP)                      │
└────────────────────────────────────────────────────────────────────────┘
```

一次"接管"的端到端数据流（signature 场景）：

```
用户: "把这张图做中值滤波，再把右下角水印区域的噪点修掉"
 1. 规则路由 → 无 T1 插件命中
 2. Skill 匹配 → cv.denoise 命中(中值滤波)；水印修复无 skill
 3. PlanSpec(draft): [skill: cv.denoise] + [code: inpaint 修复]
    code 步由 LLM 生成 (cv2.inpaint) → AST 静态检查通过
 4. 前端展示 DAG + 代码 diff → 用户确认
 5. 沙箱执行 → 进度 SSE → 工件入库(血缘: plan→task→artifacts)
 6. 提示: "沉淀为技能?" → 用户审核 → skill 入库
    下次同类请求: 直接命中 skill, 不再走 LLM 写码
```

---

## 3. 核心抽象（承接 v0.1，标注变更）

- **AlgorithmSpec 插件协议**：不变（装饰器注册、pydantic io schema、设备画像、examples 兼做规则路由与 few-shot）。适配器懒加载，依赖缺失仅降级单项。
- **工件库**：不变（sha256 内容寻址、一切皆工件、缩略图、血缘）。T3 生成的代码本身也作为工件存档（`kind=text/x-python`），保证可追溯可复现。
- **PlanSpec v2**（变更）：

```python
class PlanStep(BaseModel):
    key: str
    kind: Literal["tool", "skill", "code", "cli"]   # 新增后三种
    tool: str | None = None          # kind=tool/skill: 注册表或 skill id
    skill: str | None = None
    params: dict = {}                # tool/skill: schema 校验
    source: str | None = None        # kind=code: 生成的 Python 源码(工件引用或内联)
    cli: list[str] | None = None     # kind=cli: 白名单可执行文件 + 参数
    depends_on: list[str] = []
    approval: Literal["auto", "confirm"] = "confirm"   # 按信任层推导

class PlanSpec(BaseModel):
    intent: str
    steps: list[PlanStep]
    explanation: str
    confidence: float = 1.0
```

- **Task/TaskEvent/SSE**：不变，新增 `step.diff_ready`（code 步待确认）与 `skill.suggested`（沉淀建议）两类事件。
- **执行器**：不变（线程池 + GPU 信号量 + 协作取消 + deterministic 缓存）。

---

## 4. 能力三层模型（v0.2 核心）

### 4.1 三层递进与信任分级

| 层 | 覆盖 | 执行方式 | 审批 | 速度/成本 |
|----|------|---------|------|----------|
| **T1 插件** | 重点项目核心算法（dotartkit 流派、fcp 内核…） | 进程内函数调用 | auto（deterministic 单步免确认） | 最快，可缓存 |
| **T2 Skill** | 常见但界面没做的算法（滤波/形态学/边缘/直方图/批量转码/水印…） | 子进程运行 skill 自带脚本，参数经 schema 校验 | 按 manifest: auto 或 confirm | 快，零 LLM 成本（仅意图匹配） |
| **T3 动态接管** | T1/T2 都没有的长尾需求 | LLM 生成 Python → 受控沙箱执行；或白名单 CLI | **每次 confirm**（代码 diff 确认）+ AST 检查；沉淀后再审可转 T2 | 慢，LLM 成本最高 |

路由顺序：**规则关键词 → T1/T2 命中直通 → 未命中才进入 T3**。这与 v0.1 的"规则→LLM"双层一致，只是 LLM 层的能力从"选工具"扩展为"选工具 + 调 skill + 写代码"。

### 4.2 Skill 系统设计

#### 目录约定（对齐开源 SKILL.md 生态，可直接交换）

```
skills/
└── cv-denoise/
    ├── skill.json          # manifest
    ├── SKILL.md            # Agent 指令: 何时用/怎么用/参数说明/注意事项
    ├── params.json         # JSON Schema (参数校验 + 前端表单)
    └── scripts/
        └── run.py          # 参数化入口: 读 --params JSON, 输出工件
```

```jsonc
// skill.json
{
  "id": "cv.denoise",
  "name": "图像去噪",
  "version": "1.0.0",
  "triggers": ["去噪", "噪声", "降噪", "denoise", "中值滤波", "高斯滤波"],
  "category": "cv/filter",
  "entry": "scripts/run.py",
  "runtime": {"packages": ["opencv-python", "numpy"], "device": "cpu",
               "typical_seconds": [1, 30]},
  "permission": "auto",               // auto | confirm
  "origin": "builtin"                 // builtin | community | crystallized | manual
}
```

#### 四来源飞轮

1. **内置（builtin）**：随平台发布的首发技能集，约 10–15 个，覆盖用户最常遇到而界面没做的操作：中值/高斯/双边滤波、锐化、直方图均衡、形态学操作、边缘检测、区域 inpaint 修复、批量缩放/转格式、ffmpeg 转码/抽帧/加字幕、批量水印。每个就是一段 50–150 行的参数化脚本 + SKILL.md。
2. **社区导入（community）**：skill 即目录约定。`algohub skill import <git-url|path>` 安装到本地；导入时执行**静态安全检查**：manifest schema 校验、脚本 AST 扫描（危险调用黑名单：`os.system / subprocess / socket / requests / eval / exec` 等）、依赖声明与已装环境核对，检查报告呈给用户确认。
3. **动态沉淀（crystallized）**：T3 接管成功后，Agent 将"生成的代码 + 提炼出的参数 schema + 触发词（从原始意图提取）"打包成 skill 草稿，前端弹出审核视图（代码 + 参数 + 触发词可编辑）→ 用户确认入库。**这是系统自我扩展的核心机制**：一次性写码变成永久能力。
4. **手写（manual）**：用户在技能库页面按模板手写，等价于社区导入的本地版。

#### Skill 与 T1 插件的关系

两者最终都表现为注册表里的"能力"（统一出现在算法广场与 LLM 工具清单），区别只在实现载体与信任级：插件是进程内 Python 函数（重点项目核心算法，需要性能与工件系统集成）；skill 是子进程脚本（长尾算法，重兼容与可交换）。fcp 这类内核将来可以两者并存：核心渲染走插件，外围处理走 skill。

### 4.3 T3 动态接管与沙箱

#### 代码生成约束

- Agent 生成代码时给定**受限运行时契约**：输入从 `in/` 目录读工件文件，输出写 `out/` 目录（由平台在执行后自动入库）；可用库白名单（numpy / scipy / opencv / PIL / scikit-image / ffmpeg-python）；禁止网络、禁止子进程、禁止文件系统越出工作区。
- **AST 静态检查**（执行前，强制）：import 白名单比对、危险调用黑名单、越界路径字面量检测。不过关直接打回重新生成（带错误信息，最多 2 次）。
- **前端 diff 确认**（执行前，强制）：代码以 diff/全文视图展示，标注将访问的输入工件与预期输出。

#### 沙箱执行（Windows 现实的分级方案）

| 档位 | 机制 | 说明 |
|------|------|------|
| **基线（默认，无 Docker 依赖）** | 专用临时工作目录；`subprocess` 独立进程；超时上限（默认 120s）+ psutil 内存监控超限击杀；stdout/stderr 尺寸截断；**环境变量裁剪**（剥离全部 API key/凭据再启动）；磁盘配额（工作区大小检查） | 研究场景可接受；诚实说明：无 Docker 时不是硬隔离，网络访问靠 AST 检查 + 环境裁剪阻吓而非阻断 |
| **强化档（可选 profile）** | Docker 容器（`--network none` 只读挂载工作区） | 机器上有 Docker 时自动建议切换 |
| **云沙箱（不启用，预留）** | Pydantic AI Harness 生态的 E2B/Modal sandbox | 局域网研究场景用不上，接口预留 |

#### CLI 白名单（kind=cli 步骤）

`ffmpeg / magick / soffice / git` 等常用开源工具以"白名单可执行文件 + 参数模板"形式注册（参数经校验、注入防护：拒绝 shell=True，argv 数组传参）。LLM 只能从白名单选并填参数，不能任意执行命令。

---

## 5. 观测层 Probe（读取软件/用户/后端运行信息）

### 5.1 宿主侧：algohub-probe SDK

一个近零依赖的可分发小包（`pip install algohub-probe`，或 monorepo 内路径依赖），两种嵌入形态：

```python
# 形态 A: FastAPI 宿主 (ArtRealm3D / HistorySandbox / PaintingStudio GUI ...)
from algohub_probe import probe_router
app.include_router(probe_router(app_name="ArtRealm3D", token="optional"))

# 形态 B: 桌面软件 (DotArtKit tkinter 编辑器 / fcp GUI)
from algohub_probe import start_sidecar
start_sidecar(app_name="DotArtKitEditor", port=8730)   # 后台线程 localhost HTTP
probe.track("generate", {"mode": "kusama_depth"})       # 业务代码手动埋点
```

### 5.2 数据契约（`GET /algohub/probe`，只读）

```jsonc
{
  "software": {                       // 软件信息
    "name": "ArtRealm3D", "version": "1.2.0",
    "routes": ["/api/chapters", "/api/quiz", ...],     // 能力自述
    "capabilities": ["3d-tour", "quiz"],
    "config": {"model": "...", "api_key": "***"}       // 密钥类字段一律 mask
  },
  "runtime": {                        // 运行状态
    "uptime_s": 8123, "active_requests": 2,
    "task_queue_depth": 1, "memory_mb": 1430,
    "gpu": {"available": true, "util_pct": 12, "mem_free_mb": 8192},  // psutil/torch 尽力而为
    "recent_errors": [                // 环形缓冲最近 N 条 (诊断用)
      {"at": "...", "where": "GET /api/quiz", "summary": "TypeError: ..."}
    ]
  },
  "user": {                           // 用户上下文 (SDK 埋点聚合)
    "sessions": [{"id": "s1", "started_at": "...", "actions": 42}],
    "recent_actions": [               // 最近操作流
      {"at": "...", "event": "chapter.open", "detail": {"chapter": "starry_night"}}
    ]
  }
}
```

### 5.3 中台侧：宿主注册表与 Agent 工具

`hosts.yaml` 登记宿主（name → probe url + token）。Agent 获得 4 个只读探针工具：

| 工具 | 用途 |
|------|------|
| `host.probe(name)` | 全量快照。诊断"为什么我的任务卡住"（看队列深度/GPU/最近错误）；也可发现宿主新暴露的能力 |
| `host.capabilities(name)` | 只读 software 段——Agent 回答"这个软件能不能做 X" |
| `host.recent_errors(name)` | 只读错误缓冲——辅助诊断与 replan 决策 |
| `user.context(session)` | 用户最近操作——让建议贴合用户当前正在做的事（如刚打开星夜章节→推荐相关处理） |

安全约束：probe **只读**、绑定 localhost/内网、可选 token、config 脱敏（值等于密钥字段名的 key 一律 `***`）；中台侧 host 工具默认只在诊断/接管场景由 Agent 主动调用，调用记录进任务日志。

---

## 6. Agent 运行时：开源选型（回答 Q1）

### 6.1 候选对比（2026-11 现状核实）

| 框架 | 定位 | 对本台的适配点 | 顾虑 |
|------|------|---------------|------|
| **Pydantic AI** ★推荐 | 类型安全 agent 框架 + Harness 能力库（2026 年综合评价第一梯队） | ① pydantic v2 原生，仓库五个项目同文化；② OpenAI-compatible 端点直连 GLM；③ **原生 Skills**（skills/ 目录 + SKILL.md 按需加载，与 §4.2 约定兼容）；④ **human approval 工具审批**（正好实现分级确认）；⑤ 结构化输出即 PlanSpec（校验失败自动重试）；⑥ OTel/Logfire 观测、可选 durable execution | Python-only（本仓库无碍）；版本迭代快 → pin 版本 |
| LangGraph | 图编排运行时，企业采用最广 | 长流程 checkpoint/resume 精细 | 重、抽象层级多；单 agent 场景 overhead 大 → 留作多智能体/超长流程升级路径 |
| smolagents | CodeAgent 极简派（"写代码当动作"+ E2B 沙箱） | T3 接管的思想源头；code-as-action 比多次工具调用少 ~30% 步数 | 太极简，缺观测/审批/工件集成 → **借鉴模式不引依赖** |
| OpenAI Agents SDK | 轻量四原语 | 轻 | OpenAI 生态倾向 |
| CrewAI / AG2 | 角色型多智能体 | — | 本场景单 agent + 规划器足够，多角色属过度设计 |

### 6.2 结论：Pydantic AI 为默认 AgentRuntime，薄接口可替换

```python
# algohub/core/agent/runtime.py —— 自研的全部"框架胶水"只有这一层
class AgentRuntime(Protocol):
    async def plan(self, intent: str, ctx: AgentContext) -> PlanResult: ...
    async def replan(self, failure: StepFailure, ctx: AgentContext) -> PlanResult: ...

class PydanticAIRuntime:              # 默认实现
    def __init__(self, cfg):
        self.agent = Agent(
            OpenAIChatModel(cfg.model, base_url=cfg.llm_base_url),  # GLM
            output_type=PlanSpec,               # 结构化输出 = 计划, 校验失败框架自动重试
            tools=[*registry_tools(), *skill_tools(),
                   *probe_tools(), *artifact_tools()],
            # 审批: code/cli 步标记 requires_approval → 走前端确认
        )
```

**取用与不取用**（明确边界）：

- 取用：agent 循环、typed tools 协议、结构化输出校验重试、Skills 目录加载机制（保证 skill 格式与开源生态可交换）、human approval 钩子、OTel 埋点。
- 不取用：Harness 的 Coder/Shell/LocalWorkspace（**我们不让 agent 直接碰 shell 与任意文件系统**，一切经沙箱与工件库）；云沙箱（局域网用不上）。
- 自研（约 70% 工作量）：插件/skill 注册与安全审核、工件库、沙箱策略与 AST 检查、Probe 契约与 SDK、宿主注册表、前端。

备选实现留 `LangGraphRuntime` 空位：若未来出现跨重启超长研究管线（如整夜批量实验），其 checkpoint/resume 更合适。

---

## 7. API 设计 v0.2

Base: `http://127.0.0.1:8720/api`。v0.1 端点全部保留（/algorithms /uploads /sessions /plans /tasks /artifacts /health），新增与变更：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/skills` | 技能清单（id/触发词/来源/权限/状态） |
| POST | `/skills/import` | 从 git/路径导入社区技能 → 返回静态安全检查报告 → 确认安装 |
| POST | `/skills/{id}/review` | 审核动态沉淀的技能草稿（可编辑参数/触发词后入库，或拒绝） |
| GET | `/plans/{id}/steps/{key}/code` | code 步源码（diff 确认视图用） |
| POST | `/plans/{id}/confirm` | **变更**：body 携带各步审批决定（approve/modify/reject），code 步必显式 approve |
| GET | `/hosts` | 宿主注册表 + 各宿主 probe 健康摘要 |
| GET | `/hosts/{name}/probe` | 代理读取宿主 probe（观测面板 + Agent 工具共用） |
| GET | `/tasks/{id}/events` | **变更**：SSE 新增 `step.diff_ready` / `skill.suggested` 事件 |

前端新增三个视图（其余四视图沿用 v0.1）：

1. **技能库 Skills**：卡片列表（按 category 分组，来源徽标）＋导入向导（安全检查报告页）＋**沉淀审核页**（代码/参数/触发词三栏可编辑，diff 高亮）。
2. **代码确认抽屉**（编排视图内）：code 步的源码 + 输入输出工件说明 + 权限声明（"将在沙箱运行，限时 120s，无网络"）。
3. **观测面板 Hosts**：宿主卡片（在线状态/内存/GPU/最近错误），数据来自 probe 轮询 + Agent 诊断结论入口。

---

## 8. 目录结构 v0.2

```
AlgoHub/
├── README.md                  # 本设计方案
├── algohub.yaml               # llm / adapters / skills_dirs / hosts / sandbox / auto_approve
├── backend/
│   ├── pyproject.toml
│   └── algohub/
│       ├── main.py            # FastAPI 工厂 + lifespan
│       ├── config.py
│       ├── core/
│       │   ├── registry.py    # T1 插件协议 (v0.1)
│       │   ├── skills/        # T2: 加载/匹配/校验/导入检查/沉淀打包
│       │   │   ├── loader.py  checker.py  crystallizer.py
│       │   ├── agent/
│       │   │   ├── runtime.py     # AgentRuntime 接口 + PydanticAI 实现
│       │   │   ├── router.py      # 规则路由 (v0.1)
│       │   │   ├── tools.py       # registry/skill/probe/artifact 工具桥接
│       │   │   └── replan.py
│       │   ├── sandbox/       # T3: AST 检查 / 子进程沙箱 / CLI 白名单
│       │   │   ├── ast_check.py  runner.py  cli_whitelist.py
│       │   ├── executor.py    # (v0.1) + code/cli 步执行分支
│       │   ├── artifacts.py   # (v0.1)
│       │   ├── events.py      # (v0.1) + 新事件类型
│       │   ├── store.py       # (v0.1) + Skill / HostRun 表
│       │   └── probe_client.py# 宿主 probe 读取
│       ├── adapters/          # (v0.1) dotartkit / fcp / artrealm3d / oilpainting
│       └── routers/           # (v0.1) + skills.py  hosts.py
├── skills/                    # 内置技能库 (首发 10–15 个)
│   ├── cv-denoise/  cv-sharpen/  cv-inpaint/  cv-morphology/
│   ├── cv-histogram/  media-ffmpeg-convert/  batch-resize/  ...
├── probe/                     # algohub-probe SDK (独立可分发小包)
│   └── algohub_probe/
│       ├── router.py          # FastAPI 形态
│       ├── sidecar.py         # 桌面软件形态 (线程 HTTP)
│       └── track.py           # 埋点 API
├── frontend/                  # (v0.1 四视图) + 技能库 / 代码确认 / 观测面板
└── tests/                     # (v0.1) + test_skills / test_sandbox / test_probe
```

---

## 9. 测试与验收

- **mock 策略**（v0.1 基础上新增）：LLM fake 增加分支——"生成含危险调用的代码"（应被 AST 打回）、"生成非法 import"、"成功生成可沉淀代码"；probe 用 fake 宿主（本地起一个假 probe server）。
- **关键用例**（新增）：
  1. 意图"中值滤波去噪" → 命中 `cv.denoise` skill，**全程零 LLM 调用**直通执行；
  2. T3 接管：生成代码含 `os.system` → AST 打回 → 修正后通过 → 前端收到 `step.diff_ready` → 确认 → 沙箱执行成功 → 收到 `skill.suggested` → 审核入库 → **同意图二次请求命中新 skill 直通**（飞轮闭环，全链路断言）；
  3. CLI 白名单：`ffmpeg` 合法模板通过；尝试注入 `; rm` 被参数校验拒绝；白名单外可执行文件直接拒绝；
  4. probe：fake 宿主埋点后，`host.probe` 读到 recent_actions/recent_errors；config 中 `api_key` 字段返回 `***`；
  5. 沙箱超时：死循环代码 120s 被击杀，任务标记 failed，错误信息可读；
  6. 环境裁剪：沙箱子进程内读不到宿主 API key 环境变量。
- **验收（M3 末浏览器 E2E）**：启动 ArtRealm3D（嵌 probe）+ AlgoHub → 观测面板看到宿主健康 → 上传名画 → 输入"中值滤波去噪再修掉右下角水印" → 确认含 code 步的计划（查看 diff）→ SSE 分步进度 → 画廊结果 + 血缘 → 沉淀技能入库 → 重开对话同意图直通。

---

## 10. 里程碑

| 里程碑 | 内容 | 出口标准 |
|--------|------|---------|
| **M1 协议与直调** | T1 注册表 / PlanSpec / 工件库 / catalog+uploads+单步 run；适配器 dotartkit+fcp；**probe SDK + fake 宿主**；算法广场视图 | 手动跑通两个真实工具；probe 契约测试绿 |
| **M2 执行器与任务中心** | executor(队列/取消/缓存/GPU 互斥) / SSE / store；任务视图 | v0.1 M2 标准（多步 DAG/取消/缓存用例） |
| **M3 Agent 与接管（核心价值）** | Pydantic AIRuntime / 规则+skill 匹配 / T2 内置技能 10–15 个 / **T3 沙箱+AST+代码确认** / Studio 视图 | §9 验收 E2E 全过（含沉淀飞轮闭环用例） |
| **M4 观测与生态** | 沉淀审核完善 / 技能导入安全检查 / 多宿主观测面板 / oilpainting 适配器 / 真实宿主嵌 probe（ArtRealm3D 试点） | 两个真实宿主上线观测；技能库 ≥15；全量测试绿 |

---

## 11. 风险与对策

| 风险 | 对策 |
|------|------|
| LLM 生成代码质量差/幻觉 | AST 强校验打回重试、沙箱超时与资源上限、工件自动验证（输出必须是可解码图像）、失败进 replan |
| 动态代码安全（无 Docker 时非硬隔离） | 诚实分级：基线=AST+环境裁剪+资源限制+人工 diff 确认；有 Docker 自动建议强化档；凭据一律不进沙箱 |
| 技能供应链风险（社区导入恶意脚本） | 导入静态检查（AST 黑名单+依赖核对）+ 检查报告人工确认 + 来源徽标区分信任级 |
| 开源框架版本变动（Pydantic AI 迭代快） | pin 版本；`AgentRuntime` 薄接口隔离，框架可替换（LangGraph 备选） |
| probe 隐私/安全 | 只读、内网绑定、token、config 脱敏；宿主可随时摘除 |
| Skill 与插件双轨混乱 | 统一注册表呈现（同一能力清单/广场/工具列表），差异只留在执行载体与信任级 |
| GPU 任务被并发打爆 | 信号量互斥 + typical_seconds 预估（v0.1） |
| Windows 中文路径 / GBK 控制台 | 工件按 sha 落盘规避路径问题；日志统一 UTF-8（v0.1） |

---

## 12. 与既有子项目的关系

- **不侵入**：AlgoHub 只 import 各子项目稳定入口；probe SDK 是可选组件，宿主不嵌也不影响中台其余功能（只是少了观测）。
- **模式复用**：v0.1 全部沿用（Provider 注册表/GPU 队列/设备三档/LLM+规则双层/SQLModel），新增部分对齐开源生态（SKILL.md 约定、Pydantic AI、OTel）。
- **接入次序建议**：先 dotartkit + fcp（算法价值最高）→ ArtRealm3D（probe 试点，它结构最干净）→ 其余宿主。
- **论文价值**：本台的贡献点从 v0.1 的"声明式插件+安全编排"升级为——**观测感知（Probe）× 三层能力扩展（插件/Skill/动态接管沉淀飞轮）× 分级信任的人机协同**，可作为任一子项目（如 AIforChinesePatterns）的系统章节，也可独立成文。
