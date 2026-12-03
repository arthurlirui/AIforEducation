"""沉淀飞轮 E2E: code 步接管成功 → 沉淀技能 → 同类意图直接命中技能直通.

这是 v0.2 设计的核心闭环 (README §2 signature 场景), 全程零 LLM.
"""

import io
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from algohub.config import AlgoHubConfig
from algohub.main import create_app

INVERT_SOURCE = """\
import json
from pathlib import Path
from PIL import Image, ImageOps

p = json.loads(Path('params.json').read_text())
img = Image.open(p['image']).convert('RGB')
out = ImageOps.invert(img)
out.save('out/result.png')
print('inverted', img.size)
"""


def wait_task(client, task_id, timeout=20.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        t = client.get(f"/api/tasks/{task_id}").json()
        if t["status"] in ("succeeded", "failed", "cancelled"):
            return t
        time.sleep(0.05)
    raise TimeoutError("任务未完成")


@pytest.fixture
def client(tmp_path):
    cfg = AlgoHubConfig(data_dir=str(tmp_path / "data"),
                        adapters=["echo"],
                        skills_dirs=[str(Path(__file__).resolve().parents[1]
                                         / "skills")])
    app = create_app(cfg)
    with TestClient(app) as c:
        yield c


def _upload_png(client) -> str:
    im = Image.new("RGB", (12, 12), (10, 200, 30))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    r = client.post("/api/uploads",
                    files={"file": ("in.png", buf.getvalue(), "image/png")})
    return r.json()["artifact"]["id"]


def test_crystallize_flywheel(client):
    sha = _upload_png(client)

    # ---- ① T3 接管: code 步 (审批) 执行成功
    plan = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "把图片颜色翻转",
                 "steps": [{"key": "c1", "kind": "code",
                            "source": INVERT_SOURCE,
                            "params": {"image": sha}}]}}).json()
    assert plan["status"] == "draft"
    # code 步确认必须带审批
    r = client.post(f"/api/plans/{plan['id']}/confirm", json={"approvals": {}})
    assert r.status_code == 422
    client.post(f"/api/plans/{plan['id']}/confirm",
                json={"approvals": {"c1": "approve"}})
    tid = client.post(f"/api/plans/{plan['id']}/run").json()["task_id"]
    task = wait_task(client, tid)
    assert task["status"] == "succeeded", task["error"]

    # ---- ② 沉淀为技能 (H2: 需显式 confirm=true)
    r = client.post(f"/api/tasks/{tid}/steps/c1/crystallize",
                    json={"name": "颜色翻转", "triggers": ["翻转颜色"],
                          "skill_id": "cryst.invert", "confirm": True})
    assert r.status_code == 200, r.text
    info = r.json()
    assert info["origin"] == "crystallized"
    assert info["inputs"] == ["image"]
    assert info["permission"] == "confirm"
    # 技能目录落盘
    root = Path(client.app.state.platform.cfg.data_dir) / "skills_crystallized"
    assert (root / "cryst-invert" / "scripts" / "run.py").exists()

    # ---- ③ 同类意图 → 规则层直接命中技能 (零 LLM)
    r = client.post("/api/sessions/s1/plan",
                    json={"intent": "帮我翻转颜色",
                          "context": {"artifacts": [sha]}})
    body = r.json()
    assert body["kind"] == "draft_plan"
    step = body["plan"]["spec"]["steps"][0]
    assert (step["kind"], step["skill"]) == ("skill", "cryst.invert")
    assert step["params"]["image"] == sha

    # ---- ④ 直通执行成功, 产物与 ① 相同 (确定性)
    # H2: 沉淀技能为 confirm 权限, 每次运行同样需要审批 —
    # 审批承诺不再被 crystallize 永久绕过
    plan2 = body["plan"]
    r0 = client.post(f"/api/plans/{plan2['id']}/confirm",
                     json={"approvals": {}})
    assert r0.status_code == 422          # 未审批 → 拒绝确认
    client.post(f"/api/plans/{plan2['id']}/confirm",
                json={"approvals": {"s1": "approve"}})
    tid2 = client.post(f"/api/plans/{plan2['id']}/run").json()["task_id"]
    task2 = wait_task(client, tid2)
    assert task2["status"] == "succeeded", task2["error"]
    out1 = json.loads(task["steps"][0]["output_json"])["result"]
    out2 = json.loads(task2["steps"][0]["output_json"])["result"]
    assert out1 == out2
    with Image.open(io.BytesIO(
            client.get(f"/api/artifacts/{out2}/file").content)) as im:
        assert im.getpixel((0, 0)) == (245, 55, 225)   # RGB 反转


def test_crystallize_guards(client):
    sha = _upload_png(client)
    # 非 code 步不可沉淀
    plan = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "工具步", "steps": [
            {"key": "s1", "tool": "echo.run",
             "params": {"image": sha}}]}}).json()
    client.post(f"/api/plans/{plan['id']}/confirm", json={"approvals": {}})
    tid = client.post(f"/api/plans/{plan['id']}/run").json()["task_id"]
    task = wait_task(client, tid)
    assert task["status"] == "succeeded"
    r = client.post(f"/api/tasks/{tid}/steps/s1/crystallize",
                    json={"confirm": True})
    assert r.status_code == 422
    assert "仅 code 步" in r.text
    # 失败任务不可沉淀
    plan2 = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "失败", "steps": [
            {"key": "s1", "tool": "echo.fail",
             "params": {"image": sha}}]}}).json()
    client.post(f"/api/plans/{plan2['id']}/confirm", json={"approvals": {}})
    tid2 = client.post(f"/api/plans/{plan2['id']}/run").json()["task_id"]
    wait_task(client, tid2)
    r2 = client.post(f"/api/tasks/{tid2}/steps/s1/crystallize",
                     json={"confirm": True})
    assert r2.status_code in (409, 422)


def test_replan_endpoint(client):
    sha = _upload_png(client)
    plan = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "失败后重规划", "steps": [
            {"key": "s1", "tool": "echo.fail", "params": {"image": sha}}]}}
        ).json()
    client.post(f"/api/plans/{plan['id']}/confirm", json={"approvals": {}})
    tid = client.post(f"/api/plans/{plan['id']}/run").json()["task_id"]
    task = wait_task(client, tid)
    assert task["status"] == "failed"

    r = client.post(f"/api/tasks/{tid}/replan")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["plan"]["status"] == "draft"
    assert body["plan"]["replan_of"] == plan["id"]
    assert body["plan"]["spec"]["steps"][0]["retry"] == 1
    # 重跑再失败 → 额度耗尽 → 409
    client.post(f"/api/plans/{body['plan']['id']}/confirm",
                json={"approvals": {}})
    tid2 = client.post(f"/api/plans/{body['plan']['id']}/run").json()["task_id"]
    wait_task(client, tid2)
    assert client.post(f"/api/tasks/{tid2}/replan").status_code == 409
    # 非失败任务 → 409
    plan2 = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "成功", "steps": [
            {"key": "s1", "tool": "echo.run", "params": {"image": sha}}]}}
        ).json()
    client.post(f"/api/plans/{plan2['id']}/confirm", json={"approvals": {}})
    tid3 = client.post(f"/api/plans/{plan2['id']}/run").json()["task_id"]
    wait_task(client, tid3)
    assert client.post(f"/api/tasks/{tid3}/replan").status_code == 409


# ---------------------------------------------------------------------------
# H1 回归 (2026-12-04): $ref 参数路径的沉淀
# ---------------------------------------------------------------------------

MAKE_PNG_SOURCE = """\
from PIL import Image
Image.new('RGB', (12, 12), (10, 200, 30)).save('out/made.png')
"""


def test_crystallize_ref_params_flywheel(client):
    """$ref 参数的 code 步沉淀 (H1): schema 推断必须基于执行期解析后的
    参数 — 旧实现读 plan spec 原始 params, "$s1.result" 占位符不匹配
    工件 id 正则, inputs 漏掉 image, 沉淀出的技能再运行必崩."""
    # s1: code 步生成一张 PNG; s2: code 步消费 "$s1.result"
    plan = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "生成再翻转",
                 "steps": [
                     {"key": "make", "kind": "code",
                      "source": MAKE_PNG_SOURCE},
                     {"key": "invert", "kind": "code",
                      "source": INVERT_SOURCE,
                      "params": {"image": "$make.result"},
                      "depends_on": ["make"]}]}}).json()
    assert plan["status"] == "draft"
    client.post(f"/api/plans/{plan['id']}/confirm",
                json={"approvals": {"make": "approve", "invert": "approve"}})
    tid = client.post(f"/api/plans/{plan['id']}/run").json()["task_id"]
    task = wait_task(client, tid)
    assert task["status"] == "succeeded", task["error"]

    # 沉淀 s2 → inputs 必须含 image (旧实现为空 → 技能必崩)
    r = client.post(f"/api/tasks/{tid}/steps/invert/crystallize",
                    json={"name": "翻转(ref)", "triggers": ["翻转图"],
                          "skill_id": "cryst.invert.ref", "confirm": True})
    assert r.status_code == 200, r.text
    info = r.json()
    assert info["inputs"] == ["image"], info
    assert info["params_schema"]["properties"]["image"]["description"] \
        == "输入工件 id"
    # runtime.packages 从源码 import 推断 (INVERT_SOURCE 用 PIL)
    assert info["runtime"]["packages"] == ["Pillow"]

    # 沉淀出的技能以新工件再运行 — 完整飞轮闭环 (confirm 权限需审批)
    sha2 = _upload_png(client)
    plan2 = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "x", "steps": [
            {"key": "r1", "kind": "skill", "skill": "cryst.invert.ref",
             "params": {"image": sha2}}]}}).json()
    client.post(f"/api/plans/{plan2['id']}/confirm",
                json={"approvals": {"r1": "approve"}})
    tid2 = client.post(f"/api/plans/{plan2['id']}/run").json()["task_id"]
    task2 = wait_task(client, tid2)
    assert task2["status"] == "succeeded", task2["error"]
    out = json.loads(task2["steps"][0]["output_json"])["result"]
    with Image.open(io.BytesIO(
            client.get(f"/api/artifacts/{out}/file").content)) as im:
        assert im.getpixel((0, 0)) == (245, 55, 225)   # RGB 反转


def test_infer_packages():
    """L4: runtime.packages 从源码 import 推断, 不再硬编码 Pillow."""
    from algohub.core.skills.crystallizer import _infer_packages
    assert _infer_packages(
        "import numpy as np\nimport cv2\nfrom PIL import Image\n"
        "import json\nfrom pathlib import Path\nx = 1"
    ) == ["Pillow", "numpy", "opencv-python"]
    assert _infer_packages("import json\nfrom pathlib import Path\nx = 1") == []
    assert _infer_packages("def f(:\n") == []      # 语法错误 → 空列表
