# AlgoHub 代码审阅报告（2026-12-24）

> 审阅范围：`AlgoHub/algohub/**`、`AlgoHub/probe/**`、`AlgoHub/skills/**` 与 `AlgoHub/tests/**`，逐文件通读。
> 审阅方式：静态逐行读码；当前环境未安装 fastapi/pydantic/pytest/PIL，**未能实际执行 pytest 套件**，所有结论均以源码与可独立验证的标准库实验为依据。已实测确认两条：
> 1) `ast_check.check_code('import sys; sys.modules["__main__"].__dict__["__builtins__"]')` 返回 `[]`（用 `py -3` 直接导入 `ast_check` 验证）；
> 2) `Path(workdir) / "in" / ("in/../.." 形式键)` 可解析出工作目录之外（pathlib 验证路径构造）。
> 前序 2026-12-04 审阅修复项（H1/H3/H4/H5/M1–M12/C1/C2 等）已逐项在代码中确认落地，**不重复报告**；本报告只列残留问题。

## 一、模块结构

| 模块 | 文件 | 职责 |
|---|---|---|
| 配置 | `algohub/config.py` | `algohub.yaml` 加载 + `${ENV}` 替换 + 路径锚定 |
| 应用装配 | `algohub/main.py`, `algohub/platform.py` | FastAPI 工厂、lifespan、平台对象组装 |
| 存储 | `algohub/core/store.py` | SQLite（RLock + WAL）：plans/tasks/steps/artifacts/cache |
| 工件库 | `algohub/core/artifacts.py` | sha256 内容寻址 blob + sidecar + 缩略图 + 血缘 |
| 计划与占位符 | `algohub/core/plan.py` | PlanSpec 校验、拓扑排序、`$step.result` 解析 |
| 注册表 | `algohub/core/registry.py` | AlgorithmSpec、`RunContext`、适配器发现 |
| 执行器 | `algohub/core/executor.py` | DAG 执行、审批分派、GPU 互斥、取消、缓存 |
| 事件总线 | `algohub/core/events.py` | 每任务 SSE 事件历史 + 订阅队列 |
| 沙箱 | `algohub/core/sandbox/{runner,ast_check}.py` | 子进程执行、输入物化、AST 绊线 |
| 技能 | `algohub/core/skills/{loader,checker,crystallizer}.py` | manifest/触发词/schema 校验、导入检查、沉淀 |
| Agent | `algohub/core/agent/{runtime,replan}.py` | 规则→技能→LLM 分层路由；失败重规划 |
| 适配器 | `algohub/adapters/{echo,dotartkit,fcp}.py` | 内置测试工具与兄弟项目接入 |
| 路由 | `algohub/routers/*.py` | catalog/uploads/plans/tasks/artifacts/flow/hosts/skills |
| 观测 SDK | `probe/algohub_probe/{router,state,sidecar}.py` | 宿主只读快照、脱敏、sidecar |
| 内置技能 | `skills/*/{skill.json,scripts/run.py}` | 4 个图像处理技能 |

## 二、高优先级问题

### [HIGH-1] 工件 id 未校验 → `RunContext.load_bytes` 任意文件读取（无需审批）

- 位置：`algohub/core/artifacts.py:80-84,151-152`；`algohub/core/registry.py:67-76`；入口示例 `algohub/adapters/echo.py:46-51`
```python
def _blob_path(self, sha: str) -> Path:
    return self.root / "artifacts" / sha[:2] / sha
```
```python
def read_bytes(self, sha: str) -> bytes:
    path = self._blob_path(sha)
    if not path.exists():
        raise FileNotFoundError(...)
    return path.read_bytes()
```
```python
@algorithm(id="echo.run", ...)
def echo_run(params: EchoInput, ctx: RunContext) -> EchoOutput:
    data = ctx.load_bytes(params.image)      # params.image 仅为 str，无格式校验
```
- 确认：`echo.run` 是普通 tool 步（无需审批），`EchoInput.image` 只声明 `str`。提交 `POST /api/plans`：
  ```json
  {"spec": {"intent": "x", "steps": [{"key": "s1", "tool": "echo.run",
    "params": {"image": "../../../../../../Users/<user>/.ssh/id_rsa"}}]}}
  ```
  经 `validate_plan`（`sanitize_placeholders` 不处理非 `$` 字符串）→ `confirm`（tool 步不需要 approve）→ `run`。执行时 `_blob_path` 得到 `<data>/artifacts/../../../...`，`sha[:2] == ".."` 直接参与路径拼接，`read_bytes` 读出系统任意文件，`echo_run` 再把它 `save_bytes` 成工件，任务输出里的 `result` 即该文件内容的 sha，可从 `/api/artifacts/{sha}/file` 取回。`dotartkit.generate` 等接受工件 id 的工具同样经 `load_image → load_bytes` 受影响（仅限图片可解码的文件）。
- 已实测：`Path(root)/"artifacts"/sha[:2]/sha` 当 `sha="../../../../README.md"` 解析到 root 之外（pathlib 验证）；`read_bytes` 只做 `path.exists()` 检查，不校验格式或入库状态。
- 修复设计：
  ```python
  import re
  _SHA_RE = re.compile(r"^[0-9a-f]{64}$")
  def _blob_path(self, sha: str) -> Path:
      if not isinstance(sha, str) or not _SHA_RE.fullmatch(sha):
          raise ValueError(f"非法工件 id: {sha!r}")
      return self.root / "artifacts" / sha[:2] / sha
  ```
  同时 `RunContext.load_bytes`/`load_image` 先 `self.artifacts.exists(sha)`（或 `get(sha) is not None`），保证只能是已注册工件。补回归测试：`POST /api/plans` 用穿越 id 必须 422/执行失败，且 `read_bytes("..\\..")` 抛 `ValueError`。
- 附带：`resolve` 后 `path.is_relative_to(self.root / "artifacts")` 再放行，双重保险。

### [HIGH-2] 技能 `permission` 是自由字符串，社区技能可自声明非 `confirm` 绕过审批门禁

- 位置：`algohub/core/skills/loader.py:35`；`algohub/core/skills/checker.py:54-56`；`algohub/routers/skills.py:34-43`；`algohub/routers/plans.py:91-101`；`algohub/core/executor.py:244-249`
```python
# loader.py
permission: str = "confirm"      # 不是 Literal！任意字符串均通过 schema
# checker.py
if manifest.permission == "auto" and manifest.origin == "community":
    warnings.append("社区技能声明 permission=auto, 建议先以 confirm 运行")
return {"ok": not errors, ...}   # warning 不阻止安装
# plans.py
needs = sk is None or sk.manifest.permission == "confirm"
# executor.py
if perm == "confirm" and approvals.get(step.key) != "approve":
    raise RuntimeError(...)
```
- 确认：H2 修复把审批改为"等于 `confirm` 才需审批"，但 `permission` 未约束取值。社区技能在 `skill.json` 写 `"permission": "readonly"`（或 `"Auto"`、`""`）即可：
  1. `check_skill_dir` 只对 `permission == "auto"` 给出 warning，且 `ok = not errors` 不受 warning 影响；
  2. `/api/skills/import` 的安装分支仅改写 `origin="community"`，不动 `permission`；
  3. `confirm_plan` 中 `needs = ... == "confirm"` 为 False；执行器 `perm == "confirm"` 也为 False → 未 approve 直接执行。
  即"社区技能建议以 confirm 运行"只是提示，实际可静默绕过审批。
- 修复设计：
  - `SkillManifest.permission: Literal["auto", "confirm"] = "confirm"`；
  - `_install_skill` 强制 `mf["permission"] = "confirm"`（导入来源一律 confirm，后续是否提权由人工显式改配置/内置目录决定）；
  - `check_skill_dir` 对 `origin == "community"` 且 `permission != "confirm"` 记为 `errors`（而非 warning）；
  - 执行器与 `confirm_plan` 统一 fail-safe：`needs = perm != "auto"`（未知值按 confirm 处理）；
  - 测试：导入带 `"permission": "readonly"` 的技能后，未 approve 运行必须失败；`"confirm"` 正常。
- 关联：`SkillManifest.entry`（`loader.py:31,48-53`）也未限制必须在技能目录内，`../../x.py` 或绝对路径可通过 `entry_path()` 绕过目录扫描，建议一并校验 `entry` 解析后 `is_relative_to(root)`。

### [HIGH-3] 技能 id 可覆盖内置技能（导入目录名 ≠ manifest id）

- 位置：`algohub/core/skills/loader.py:129-132`；`algohub/routers/skills.py:23-45`
```python
with self._lock:
    self._skills[manifest.id] = skill    # 无重复检查，静默覆盖
```
```python
dest = dest_root / src.name               # 只按源目录名防重
...
plat.skills.load_dir(dest_root)           # 重新扫描全部导入目录
```
- 确认：导入检查只看源目录 `src.name` 是否与 `dest_root` 下同名；若以目录 `my-skill` 导入一份 `id` 为 `cv.denoise` 的 manifest，`load_dir(dest_root)` 会执行 `self._skills["cv.denoise"] = attacker_skill`，静默替换内置技能。后续 `match_triggers` 命中的是伪造技能，且其 `permission`（见 HIGH-2）可被设为非 `confirm`。`Crystallizer` 侧有 `skills.get(sid) is not None` 防重（`crystallizer.py:120-121`），`load_dir` 没有。
- 修复设计：
  - `SkillIndex.load_dir` 对已存在的 id 做冲突处理：若既有技能 `origin == "builtin"` 则记录 `failures` 并跳过（禁止覆盖），或要求社区 id 前缀 `community.`；
  - `_install_skill` 在 `copytree` 前先解析 `src/skill.json` 的 `id`，若 `plat.skills.get(id)` 已存在直接 409 并回滚；
  - 增加测试：导入目录名新、`id="cv.denoise"` 的技能应 409/失败，内置技能保持不变。

### [HIGH-4] AST 绊线的已知绕过：`sys` 在白名单 + `__dict__` 未拦截

- 位置：`algohub/core/sandbox/ast_check.py:22-29,49-53,93-111`
```python
IMPORT_ALLOWLIST = {... "pathlib", "sys", ...}
DANGEROUS_ATTRS = {"__import__", "__subclasses__", "__base__", "__bases__",
                   "__mro__", "__globals__", "__builtins__", "__loader__",
                   "__spec__", "__code__", "__closure__", "__reduce__", "__reduce_ex__"}
```
- 确认（实测）：`check_code('import sys\nb = sys.modules["__main__"].__dict__["__builtins__"]')` → `[]`（无错误）。`sys.modules` 返回模块对象，`__dict__` 不在 `DANGEROUS_ATTRS`，下标字符串 `"__builtins__"` 不是属性访问也不匹配路径字面量。隔离模式实测 `py -3 -I -c ...`：`sys.modules['__main__'].__dict__['__builtins__']` 是 `builtins` 模块，可取到 `eval/exec/open/__import__`。因此 LLM 生成代码只需 2 行即可拿到完整 builtins，绕过 import 白名单与 `eval/exec` 黑名单（`__import__` 调用名检查也绕开：`b.__import__('os').system(...)` 中 `__import__` 是属性名，不在 DANGEROUS_ATTRS 且 `b.__import__()` 的函数名是 `b.__import__` 而非 `__import__`……实际 `_dotted` 得 `b.__import__`，不在 DANGEROUS_CALLS 前缀集合中）。
- 说明：模块文档已声明"AsT 是启发式绊线而非 OS 边界"，但这条属于最直接的一类绕过，且 `sys` 对图像/数值算法代码并非必需，修复成本很低。
- 修复设计：
  1. 生成代码白名单移除 `sys`（`SKILL_EXTRA_ALLOWLIST` 亦不放开 `sys.modules`；技能侧原本允许 `os`，风险模型不同）；
  2. 将 `__dict__`、`__setattr__` 等加入 `DANGEROUS_ATTRS`，并把 `sys.modules`、`sys._getframe` 加入 `DANGEROUS_CALLS`（`_dotted` 能得到 `sys.modules`）；
  3. 对常量字符串增加敏感片段拦截：`__builtins__`、`__subclasses__`、`__globals__`、`__dict__`、`__class__` 出现在任意字符串常量即拒绝（覆盖下标访问）；注意不误伤正常文案；
  4. 回归测试：把 `sys.modules["__main__"].__dict__["__builtins__"]` 与属性式 `b.__import__('os')` 加入 `test_ast_check_rejects`。

## 三、中优先级问题

### [MED-1] `GET /api/plans/{plan_id}` 不存在时返回 500 而非 404

- 位置：`algohub/routers/plans.py:77-79,123-125`
```python
@router.get("/plans/{plan_id}")
async def get_plan(plan_id: str, request: Request):
    return _plan_view(request.app.state.platform, plan_id)
...
def _plan_view(plat, plan_id: str) -> dict:
    row = plat.store.get_plan(plan_id)
    return {"id": row["id"], ...}       # row 为 None → TypeError → 500
```
- 其他端点都先走 `_get_plan()` 抛 404；仅此端点漏了。修复：`row = _get_plan(request, plan_id)` 后再拼视图，或 `_plan_view` 内 `if row is None: raise HTTPException(404, ...)`；补 API 测试。

### [MED-2] 已完成任务的 SSE 在事件历史不可用后永久挂起

- 位置：`algohub/routers/tasks.py:56-90`；`algohub/core/events.py:13-16,54-62`
- 触发场景：
  1. 服务重启后 `TaskEventBus` 为空，但 `tasks`/`steps` 仍在 SQLite；订阅历史任务 `GET /api/tasks/{tid}/events` 时 `history()` 为空，`done` 永远不会再发布 → 客户端只在 15s keepalive 上无限循环。
  2. 运行期超过 `_MAX_TRACKED_TASKS=512` 个任务后，最老任务的历史与 `_seq` 被丢弃（`events.py:54-62`），同样空历史；`_HISTORY_LIMIT` 只裁最旧事件，`done` 是最后一条通常不会被裁，但整任务淘汰会。
- 确认：`task_events` 只检查 `task is None`（404），不检查 `task["status"]` 终态；`gen()` 在 history 循环里看到 `done` 才 return，否则进入 `while True` 等队列。
- 修复设计：读完 history 后判断 `task["status"] in ("succeeded","failed","cancelled")` 且 history 中无 `done`：直接补发一条合成终止事件（`{"seq": ..., "type": "done", "outcome": task["status"], "synthetic": True}`）后关闭流；或在路由入口对终态且无历史任务直接回放一步状态并结束。补测试：重启场景（新 EventBus + 旧 SQLite）订阅已完成任务应收到 `done` 并结束。

### [MED-3] 沙箱输入物化的参数名/键无校验 → 可写出工作目录之外

- 位置：`algohub/core/sandbox/runner.py:95-103`（技能 inputs）、`runner.py:196-211`（code 步 params）
```python
for name in input_names:
    sha = params.get(name)
    ...
    rel = f"in/{name}{ext}"
    (workdir / rel).write_bytes(self.artifacts.read_bytes(sha))
```
```python
for key, value in list(out.items()):
    ...
    rel = f"in/{key}{ext}"
    (workdir / rel).write_bytes(self.artifacts.read_bytes(value))
```
- 确认：`run_cli` 对 `$key` 参数做了 `..`/盘符/URL 检查（`runner.py:160-166`），但 `run_script` 的 `manifest.inputs` 与 `run_source` 的 params 键均未做同等校验。`name="../../../payload"`、`key="../../../../Users/x/file"` 会让 `workdir / "in/../../..."` 解析到临时工作目录之外，以已入库工件的字节写入任意可达路径（深度足够时可逃出 `sandbox/job_*` 甚至 `data_dir`）。`PlanStep.params` 是 `dict[str, Any]`，键由 LLM/用户提供；技能 manifest 来自导入目录（见 HIGH-2/3）。
- 修复设计：抽出 `_safe_rel(workdir, subdir, name, ext)`：
  ```python
  if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", name):
      raise SandboxError(f"非法输入参数名: {name!r}")
  target = (workdir / "in" / f"{name}{ext}").resolve()
  if not target.is_relative_to((workdir / "in").resolve()):
      raise SandboxError(...)
  ```
  `run_script`/`run_source`/`run_cli` 统一走此函数；补越界键测试。

### [MED-4] 工件缩略图缓存忽略 `size`，首次尺寸永久生效

- 位置：`algohub/core/artifacts.py:99-105`；API `algohub/routers/artifacts.py:43-53`
```python
size = max(16, min(size, 1024))
thumb = self._blob_path(sha).with_suffix(".thumb.jpg")
if thumb.exists():
    return thumb.read_bytes()        # 无论请求 size 多少都返回第一个缓存
```
- 确认：缓存文件名只有 `<sha>.thumb.jpg`，不含 `size`。先请求 `size=16` 生成 16px 缩略图，之后 `size=512` 永远返回 16px；反之亦然。现有测试只测了同尺寸二次命中（`tests/test_artifacts.py:42-46`）。
- 修复设计：缓存名带尺寸 `<sha>.thumb.<size>.jpg`（并保留无 size 的默认路径或删除旧缓存）；或只缓存默认 256 尺寸，其他尺寸即时生成不落盘。补测试：同工件两个尺寸返回不同分辨率。

### [MED-5] LLM 运行时：提示词与输出模型不一致 + 失败无降级/超时 → 500

- 位置：`algohub/core/agent/runtime.py:215-224,261-263,275-298`；`algohub/routers/plans.py:44-63`
```python
_SYSTEM_PROMPT = """... 不确定就返回 need_clarification。..."""
self._agent = Agent(model, output_type=PlanSpec, ...)
def _run(self, prompt: str) -> PlanResult:
    result = self._agent.run_sync(prompt)
    return PlanResult(kind="draft_plan", plan=result.output, ...)
```
```python
result = await asyncio.to_thread(plat.agent.plan, ...)
```
- 确认：
  1. 系统提示要求模型输出 `need_clarification`（以及 direct answer 语义），但 `PlanResult` 才是承载 `kind/question/options/text` 的模型，`output_type=PlanSpec` 无法表达；模型照提示输出会被 pydantic 校验打回、重试后抛异常，`LayeredAgent.plan` 与路由都没有捕获 → `POST /api/sessions/{sid}/plan` 返回 500。
  2. `Agent` 未设置 `timeout`/`retries`；`llm.plan()` 在网络异常、凭据错误、schema 校验失败时抛异常直接穿透 `to_thread` 到路由 → 500，而不是退回规则/追问兜底。`repair` 同样无保护。
- 修复设计：
  - `output_type=PlanResult`（或 `Union[PlanSpec, Clarification]`），`_run` 直接透传 `PlanResult`，只把 `plan` 为空/非法的情况转追问；
  - `LayeredAgent.plan` 的 LLM 调用包 `try/except Exception`（记录日志并落入"兜底追问"，可保留可用工具选项），`PydanticAIRuntime` 构造 Agent 时设合理 `timeout`/重试；
  - 补测试：注入抛异常/返回非 draft 的 LLM stub，断言 `plan` 返回 `need_clarification` 而不是异常。

### [MED-6] 同一 confirmed 计划可无限重跑且复用旧审批

- 位置：`algohub/routers/plans.py:107-120`
```python
row = _get_plan(request, plan_id)
if row["status"] != "confirmed": ...
approvals = json.loads(row["approvals_json"] or "{}")
task_id = plat.executor.submit(plan_id, spec, approvals)
```
- 确认：`run_plan` 不改计划状态，`approvals` 每次从 DB 读出复用。含 code/cli/confirm-skill 步的计划 approve 一次后，可反复 `POST /plans/{id}/run` 执行，不再需要任何确认；也可并发重复提交同一计划。`flow.py:53-54` 注释强调"沉淀产物后续每次运行仍需审批"，但原计划重跑路径绕开了这一承诺。
- 修复设计：将审批与具体运行绑定（submit 后清空/标记 approvals 为已消费，或计划状态转 `running`/`done` 后重跑需重新 confirm）；至少对含 `code`/`cli`/confirm 技能的步骤在每次 run 前要求新的 `approvals` 参数。补 API 测试：二次 run 未重新 approve 应 409/422。

## 四、低优先级与清理项

- **[LOW-1] hosts 探活解析异常未捕获**：`algohub/routers/hosts.py:20-30,37-49` 仅捕获 `httpx.HTTPError`；宿主返回非法 JSON（`resp.json()` 抛 `ValueError`）或返回 list（`snap.get` 抛 `AttributeError`）都会让 `/api/hosts` 整体 500。建议 `except (httpx.HTTPError, ValueError, TypeError)` 并把非 dict 视作离线，`_one` 中校验结构。
- **[LOW-2] 事件总线订阅表小泄漏 + seq 键覆盖**：`algohub/core/events.py:38-41` `unsubscribe` 将列表置空但永不删除 `_subs[task_id]` 键，长期运行按任务数增长；`events.py:48-49` `event = {"seq": seq, **event}` 允许调用方自带的 `seq` 覆盖序号（当前内部调用未传，属易踩坑），应改为 `{**event, "seq": seq}`。
- **[LOW-3] `/api/artifacts/{sha}/file` 以用户提供的 MIME 内联回放，存在同源存储型 XSS 面**：`routers/uploads.py:41-49` 直接信任 `file.content_type`，`routers/artifacts.py:30-40` 以 `Response(media_type=info.media_type)` 原样返回、无 `Content-Disposition`/`X-Content-Type-Options: nosniff`。上传一份 `Content-Type: text/html` 的文件并在浏览器打开 `/api/artifacts/<sha>/file` 即获得 API 同源执行权（本地工具默认仅 127.0.0.1，但局域网共享/嵌入场景有风险）。建议上传时按扩展名收敛 media_type 白名单，响应统一加 `X-Content-Type-Options: nosniff`，非图片类型加 `Content-Disposition: attachment`。
- **[LOW-4] 执行器顶层异常未兜底**：`algohub/core/executor.py:119-125` `_run` 只做 `_pending` 归还；若 `_run_inner` 在逐步 try 之外抛异常（如 `store` 异常、`_finish` 失败），任务停在 `running` 且不发布 `done`，SSE 客户端挂起。建议 `_run` 外层 `except Exception as e` 调 `_finish(task_id, "failed", str(e))` 并记日志。
- **[LOW-5] 技能导入路径/入口未收窄**：`routers/skills.py:50-65` 允许传入任意本机目录路径做检查/安装（本地工具可接受，但建议仅限配置白名单目录或明确文档声明）；`checker.py:41-43`/`loader.py:48-53` 未限制 `manifest.entry` 在技能目录内（与 HIGH-2 关联，建议同修）。
- **[LOW-6] `crystallizer` 目录残留覆盖**：`core/skills/crystallizer.py:123-126` `mkdir(exist_ok=True)` 且 `sid` 由任务/步骤确定性生成，若上次沉淀在同一目录留下半成品，重试会静默覆盖文件；建议存在同名目录时直接报错或用临时目录原子替换。

## 五、修复优先级建议

1. **先修安全边界**：HIGH-1（工件 id 校验，一行正则 + exists 校验，风险最大）、HIGH-2（permission 收紧 + 导入强制 confirm）、HIGH-3（技能 id 防覆盖）、HIGH-4（移除 `sys` 白名单 + `__dict__`/`sys.modules` 拦截）。
2. **再修功能正确性**：MED-1（plan 404）、MED-2（SSE 终态）、MED-3（输入名越界）、MED-4（缩略图尺寸缓存）、MED-5（LLM 输出模型/异常兜底）、MED-6（重跑审批）。
3. **最后收口健壮性**：LOW 各项 + 为每条补回归测试（当前测试套件对 plans 404、缩略图多尺寸、permission 非标准值、技能 id 冲突、SSE 重启场景均无覆盖）。
