"""agent 层测试: LayeredAgent 三层路由 / 上下文自动填充 / LLM 修复循环 / replan."""

import json
from pathlib import Path

import pytest

from algohub.core.agent.replan import build_replan, substitute_outputs
from algohub.core.agent.runtime import LayeredAgent, ScriptedLLMRuntime
from algohub.core.artifacts import ArtifactStore
from algohub.core.events import TaskEventBus
from algohub.core.executor import Executor
from algohub.core.plan import PlanSpec, PlanStep, validate_plan
from algohub.core.registry import Registry, discover
from algohub.core.skills.loader import SkillIndex
from algohub.core.store import Store

REPO_SKILLS = Path(__file__).resolve().parents[1] / "skills"


@pytest.fixture
def env(tmp_path):
    store = Store(tmp_path / "a.db")
    arts = ArtifactStore(tmp_path / "data", store)
    reg = Registry()
    discover(reg, ["echo"], [])
    skills = SkillIndex()
    skills.load_dirs([REPO_SKILLS])
    return {"store": store, "arts": arts, "reg": reg, "skills": skills,
            "sha": arts.save_bytes(b"img-bytes", "image/png",
                                   title="输入").id}


# ------------------------------------------------------------- T1 规则层
def test_layered_t1_with_context_autofill(env):
    agent = LayeredAgent(env["reg"], env["skills"])
    r = agent.plan("做个回显测试", context={"artifacts": [env["sha"]]})
    assert r.kind == "draft_plan"
    step = r.plan.steps[0]
    assert (step.kind, step.tool) == ("tool", "echo.run")
    assert step.params["image"] == env["sha"]
    # 无上下文 → 追问列缺失参数
    r2 = agent.plan("做个回显测试")
    assert r2.kind == "need_clarification"
    assert "image" in r2.question


# ------------------------------------------------------------- T2 技能层
def test_layered_t2_skill_match(env):
    agent = LayeredAgent(env["reg"], env["skills"])
    r = agent.plan("帮这张图去噪", context={"artifacts": [env["sha"]]})
    assert r.kind == "draft_plan"
    step = r.plan.steps[0]
    assert (step.kind, step.skill) == ("skill", "cv.denoise")
    # schema 默认值被填充
    assert step.params["method"] == "median"
    assert step.params["size"] == 3
    assert validate_plan(r.plan, env["reg"], env["skills"]) == []


def test_layered_t2_without_artifact_clarifies(env):
    agent = LayeredAgent(env["reg"], env["skills"])
    r = agent.plan("帮这张图去噪")
    assert r.kind == "need_clarification"
    assert "cv.denoise" in r.question


# ------------------------------------------------------------- T3 LLM 层
def test_layered_llm_repair_loop(env):
    """LLM 首答非法工具 → 修复循环 → 二答通过."""
    good = {"kind": "draft_plan",
            "plan": {"intent": "自定义任务", "explanation": "两步链",
                     "steps": [
                         {"key": "a", "kind": "tool", "tool": "echo.run",
                          "params": {"image": env["sha"]}},
                         {"key": "b", "kind": "tool", "tool": "echo.chain",
                          "params": {"image": "$a.result"},
                          "depends_on": ["a"]}]}}
    bad = {"kind": "draft_plan",
           "plan": {"intent": "自定义任务", "explanation": "幻觉工具",
                    "steps": [{"key": "a", "kind": "tool",
                               "tool": "no.such.tool", "params": {}}]}}
    llm = ScriptedLLMRuntime([bad, good])
    agent = LayeredAgent(env["reg"], env["skills"], llm=llm)
    # 意图须避开 T1/T2 触发词
    r = agent.plan("自定义组合任务")
    assert r.kind == "draft_plan"
    assert r.plan.steps[0].tool == "echo.run"
    assert validate_plan(r.plan, env["reg"], env["skills"]) == []


def test_layered_llm_exhausted_falls_back(env):
    llm = ScriptedLLMRuntime([])          # 脚本用尽
    agent = LayeredAgent(env["reg"], env["skills"], llm=llm)
    r = agent.plan("完全没见过的任务")
    assert r.kind == "need_clarification"
    assert "echo.run" in r.options


def test_layered_llm_direct_answer_passthrough(env):
    llm = ScriptedLLMRuntime([{"kind": "direct_answer", "text": "直接回答"}])
    agent = LayeredAgent(env["reg"], env["skills"], llm=llm)
    assert agent.plan("随便问问").kind == "direct_answer"


# ------------------------------------------------------------- replan
def _run_task(env, spec, approvals=None):
    ex = Executor(env["store"], env["arts"], env["reg"], TaskEventBus())
    try:
        # replan 需要 plan 行存在: 先落库再提交.
        # L3: save_plan 已改普通 INSERT (id 碰撞显式报错), 每次生成新 id
        # — 旧固定 "plan-x" 是被 INSERT OR REPLACE 掩盖的测试坏味道
        from algohub.core.store import new_id
        pid = new_id("plan")
        env["store"].save_plan(pid, "sess", spec.model_dump(), "confirmed")
        tid = ex.submit(pid, spec, approvals or {})
        import time
        deadline = time.time() + 10
        while time.time() < deadline:
            t = env["store"].get_task(tid)
            if t["status"] in ("succeeded", "failed", "cancelled"):
                return tid, t
            time.sleep(0.03)
        raise TimeoutError
    finally:
        ex.shutdown()


def test_substitute_outputs():
    outputs = {"s1": {"result": "aaa", "outputs": ["aaa", "bbb"]}}
    assert substitute_outputs({"x": "$s1.result", "y": "$s1.outputs.1",
                               "z": "$nope.result", "w": 1}, outputs) == \
        {"x": "aaa", "y": "bbb", "z": "$nope.result", "w": 1}


def test_replan_deterministic(env):
    """s1 成功产物被替换进 s2 参数; s1 不再重跑; 重试一次后额度耗尽."""
    spec = PlanSpec(intent="重规划链", steps=[
        PlanStep(key="s1", tool="echo.chain",
                 params={"image": env["sha"], "image2": env["sha"]}),
        PlanStep(key="s2", tool="echo.fail", params={"image": "$s1.result"},
                 depends_on=["s1"]),
    ])
    tid, task = _run_task(env, spec)
    assert task["status"] == "failed"
    new_spec = build_replan(env["store"], env["reg"], env["skills"], tid)
    assert new_spec is not None
    assert [s.key for s in new_spec.steps] == ["s2"]
    s2 = new_spec.steps[0]
    assert s2.retry == 1
    # $s1.result 已替换为实际产物 id
    assert s2.params["image"] != "$s1.result"
    assert env["arts"].exists(s2.params["image"])
    assert validate_plan(new_spec, env["reg"], env["skills"]) == []

    # 重试再失败 → 额度耗尽 → None
    tid2, task2 = _run_task(env, new_spec)
    assert task2["status"] == "failed"
    assert build_replan(env["store"], env["reg"], env["skills"], tid2) is None


def test_replan_llm_path(env):
    """LLM 提供修订计划时优先采用."""
    spec = PlanSpec(intent="LLM重规划", steps=[
        PlanStep(key="s1", tool="echo.fail", params={"image": env["sha"]}),
    ])
    tid, task = _run_task(env, spec)
    assert task["status"] == "failed"
    revised = {"kind": "draft_plan",
               "plan": {"intent": "LLM重规划", "explanation": "换工具重试",
                        "steps": [{"key": "s1b", "kind": "tool",
                                   "tool": "echo.run",
                                   "params": {"image": env["sha"]}}]}}
    llm = ScriptedLLMRuntime([revised])
    agent = LayeredAgent(env["reg"], env["skills"], llm=llm)
    new_spec = build_replan(env["store"], env["reg"], env["skills"], tid,
                            llm_agent=agent)
    assert new_spec is not None
    assert new_spec.steps[0].key == "s1b"
    assert "LLM 重规划" in new_spec.explanation


def test_replan_rejects_non_failed(env):
    spec = PlanSpec(intent="成功任务", steps=[
        PlanStep(key="s1", tool="echo.run", params={"image": env["sha"]})])
    tid, task = _run_task(env, spec)
    assert task["status"] == "succeeded"
    assert build_replan(env["store"], env["reg"], env["skills"], tid) is None
