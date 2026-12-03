"""批次7 集成测试: dotartkit/fcp 适配器 + hosts 观测 API + 技能导入."""

import io
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from algohub.config import AlgoHubConfig, HostConfig
from algohub.core.artifacts import ArtifactStore
from algohub.core.events import TaskEventBus
from algohub.core.executor import Executor
from algohub.core.plan import PlanSpec, PlanStep
from algohub.core.registry import Registry, discover
from algohub.core.store import Store

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATHS = [str(ROOT.parent / "DotArtKit"),
                str(ROOT.parent / "AIforChinesePatterns" / "src")]


# --------------------------------------------------------- dotartkit / fcp
def _png_bytes(size=(48, 48)):
    im = Image.new("RGB", size, (200, 100, 50))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def adapters_env(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("adapters")
    store = Store(tmp / "a.db")
    arts = ArtifactStore(tmp / "data", store)
    reg = Registry()
    report = discover(reg, ["echo", "dotartkit", "fcp"], MODULE_PATHS)
    yield {"store": store, "arts": arts, "reg": reg, "report": report}


def test_adapters_discovered(adapters_env):
    ids = adapters_env["reg"].ids()
    assert "dotartkit.generate" in ids
    assert "dotartkit.kusama_depth" in ids
    assert "fcp.render_spec" in ids


def test_dotartkit_real_render(adapters_env):
    """真实调用 DotArtKit 纯 numpy 流派 (seurat)."""
    import sys
    try:
        import dotartkit  # noqa: F401
    except ImportError:
        pytest.skip("DotArtKit 不可导入 (module_paths 未生效)")
    import threading

    from algohub.adapters.dotartkit import DotArtInput
    from algohub.core.registry import Reporter, RunContext
    env = adapters_env
    sha = env["arts"].save_bytes(_png_bytes(), "image/png", title="输入").id
    ctx = RunContext(env["arts"], Reporter(), threading.Event(),
                     task_id="t-dot")
    fn = env["reg"].require("dotartkit.generate").fn
    out = fn(DotArtInput(image=sha, mode="seurat"), ctx)
    assert env["arts"].get(out.result).media_type == "image/png"
    with Image.open(io.BytesIO(env["arts"].read_bytes(out.result))) as im:
        assert im.size == (48, 48)


def test_dotartkit_mode_validation(adapters_env):
    from pydantic import ValidationError
    from algohub.adapters.dotartkit import DotArtInput
    with pytest.raises(ValidationError):
        DotArtInput(image="a" * 64, mode="kusama_depth")   # 非纯流派


def test_fcp_render_real(adapters_env):
    """真实调用 fcp 傅里叶内核渲染一个圆形母题纹样."""
    import dataclasses
    import threading
    try:
        from fcp.pattern import CurveLibrary, PatternSpec, Placement
    except ImportError:
        pytest.skip("fcp 不可导入 (module_paths 未生效)")
    env = adapters_env
    circle = CurveLibrary.circle(radius=1.0, order=4)
    spec = PatternSpec(
        name="circle-test", background="#f5efe0",
        motifs={"c": json.loads(circle.to_json())},
        placements=[dataclasses.asdict(Placement(motif="c"))])
    from algohub.adapters.fcp import RenderSpecInput
    from algohub.core.registry import Reporter, RunContext
    ctx = RunContext(env["arts"], Reporter(), threading.Event(),
                     task_id="t-fcp")
    fn = env["reg"].require("fcp.render_spec").fn
    out = fn(RenderSpecInput(spec_json=spec.to_json(), size=128), ctx)
    assert env["arts"].get(out.result).media_type == "image/png"


# ------------------------------------------------------------------ hosts
def _client_with_host(tmp_path, host_cfg):
    cfg = AlgoHubConfig(data_dir=str(tmp_path / "data"),
                        adapters=["echo"], hosts=host_cfg)
    from algohub.main import create_app
    app = create_app(cfg)
    return TestClient(app)


def test_hosts_api_with_fake_probe(tmp_path):
    from algohub_probe import start_sidecar
    state, sidecar = start_sidecar("FakeHost", port=0,
                                   capabilities=["demo"])
    try:
        cfg = {"fake": HostConfig(url=sidecar.url)}
        client = _client_with_host(tmp_path, cfg)
        with client:
            r = client.get("/api/hosts")
            assert r.status_code == 200
            hosts = r.json()["hosts"]
            assert hosts[0]["name"] == "fake"
            assert hosts[0]["online"] is True
            assert hosts[0]["software"] == "FakeHost"
            # 只读代理
            probe = client.get("/api/hosts/fake/probe").json()
            assert probe["software"]["capabilities"] == ["demo"]
            # 未登记宿主 → 404
            assert client.get("/api/hosts/nope/probe").status_code == 404
    finally:
        sidecar.stop()


def test_hosts_api_offline_host(tmp_path):
    cfg = {"dead": HostConfig(url="http://127.0.0.1:1/algohub/probe")}
    client = _client_with_host(tmp_path, cfg)
    with client:
        hosts = client.get("/api/hosts").json()["hosts"]
        assert hosts[0]["online"] is False
        assert client.get("/api/hosts/dead/probe").status_code == 502


# ------------------------------------------------------------ skills 导入
def _make_community_skill(root: Path, name: str, dangerous: bool = False):
    d = root / name
    (d / "scripts").mkdir(parents=True)
    body = ("import os\nimport json\nfrom pathlib import Path\n"
            "p = json.loads(Path('params.json').read_text())\n"
            "os.listdir('.')\n"
            "Path('out').mkdir(exist_ok=True)\n"
            "(Path('out') / 'r.txt').write_text(p.get('text', 'ok'))\n")
    if dangerous:
        body += "os.system('echo hacked')\n"
    (d / "scripts" / "run.py").write_text(body, encoding="utf-8")
    (d / "skill.json").write_text(json.dumps({
        "id": f"community.{name}", "name": name,
        "triggers": [f"{name}测试"],
        "entry": "scripts/run.py",
        "params_schema": {"type": "object", "properties": {
            "text": {"type": "string"}}},
        "runtime": {"packages": []},
        "permission": "confirm", "origin": "community",
    }, ensure_ascii=False), encoding="utf-8")
    return d


def _skill_client(tmp_path):
    cfg = AlgoHubConfig(data_dir=str(tmp_path / "data"),
                        adapters=["echo"],
                        skills_dirs=[str(ROOT / "skills")])
    from algohub.main import create_app
    return TestClient(create_app(cfg))


def test_skills_import_good_and_bad(tmp_path):
    good = _make_community_skill(tmp_path, "nice")
    bad = _make_community_skill(tmp_path, "evil", dangerous=True)
    client = _skill_client(tmp_path)
    with client:
        # 只检查不安装
        r = client.post("/api/skills/import",
                        json={"path": str(good), "install": False})
        assert r.status_code == 200
        assert r.json()["ok"] is True and r.json()["installed"] is False
        # 危险技能: 检查报告列出危险调用; 安装被拒 422
        # (2026-12-04: checker 与生成代码共用 _walk_errors, 措辞统一为
        #  "禁止调用: os.system()"; 多文件扫描时带脚本名前缀)
        r2 = client.post("/api/skills/import",
                         json={"path": str(bad), "install": False})
        assert r2.json()["ok"] is False
        assert any("os.system" in e for e in r2.json()["errors"])
        r3 = client.post("/api/skills/import",
                         json={"path": str(bad), "install": True})
        assert r3.status_code == 422
        # 好技能安装 → 注册 + 触发词可匹配
        r4 = client.post("/api/skills/import",
                         json={"path": str(good), "install": True})
        assert r4.status_code == 200, r4.text
        assert r4.json()["installed"] is True
        skills = client.get("/api/skills").json()["skills"]
        assert any(s["id"] == "community.nice" for s in skills)
        pr = client.post("/api/sessions/s/plan",
                         json={"intent": "做个nice测试", "context": {}})
        # 无必填参数的技能 → 直接产出 draft_plan
        assert pr.json()["kind"] == "draft_plan"
        assert pr.json()["plan"]["spec"]["steps"][0]["skill"] == \
            "community.nice"
        # 目录不存在
        assert client.post("/api/skills/import",
                           json={"path": str(tmp_path / "nope"),
                                 "install": False}).status_code == 404


def test_skills_import_rollback_on_register_failure(tmp_path):
    """M8 (2026-12-04): copytree 后注册失败必须回滚已复制目录 —
    旧实现残留目录会让同名技能从此永远 409."""
    good = _make_community_skill(tmp_path, "rollback")
    client = _skill_client(tmp_path)
    with client:
        # 模拟真实失败路径: 安装后技能未注册 (skills.get 返回 None)
        # → 路由抛 HTTPException(500) → 回滚已复制目录
        skills = client.app.state.platform.skills
        orig_get = skills.get
        skills.get = lambda sid: None
        try:
            r = client.post("/api/skills/import",
                            json={"path": str(good), "install": True})
        finally:
            skills.get = orig_get
        assert r.status_code == 500
        # 已复制的目录被回滚 → 同名技能可以再次导入
        dest = (Path(client.app.state.platform.cfg.data_dir)
                / "skills_imported" / "rollback")
        assert not dest.exists()
        r2 = client.post("/api/skills/import",
                         json={"path": str(good), "install": True})
        assert r2.status_code == 200, r2.text
