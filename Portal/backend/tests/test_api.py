"""Portal v2 后端 API 测试 (离线; 媒体与 PDF 探测用 tmp 目录, 不依赖仓库真实文件)。"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client():
    return TestClient(create_app())


# ---------- 健康与内容 ----------

def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_projects_structure(client):
    r = client.get("/api/projects")
    assert r.status_code == 200
    projects = r.json()
    assert len(projects) == 9
    ids = [p["id"] for p in projects]
    assert len(set(ids)) == 9
    allowed = {"dotart", "layers", "terrain", "pattern", "nodegraph", "slideshow", "gallery"}
    categories = {"art", "teaching", "platform"}
    for p in projects:
        for field in ("id", "name_zh", "name_en", "tagline_zh", "tagline_en",
                      "desc_zh", "desc_en", "detail_zh", "detail_en",
                      "accent", "demo", "repo_path", "category"):
            assert p.get(field), f"{p.get('id')}.{field} 缺失"
        # v2 新增字段
        for field in ("keywords_zh", "keywords_en", "tech_stack",
                      "highlights_zh", "highlights_en"):
            assert isinstance(p[field], list) and p[field], f"{p['id']}.{field} 非非空列表"
        assert len(p["highlights_zh"]) == len(p["highlights_en"])
        assert p["accent"].startswith("#") and len(p["accent"]) == 7
        assert p["demo"] in allowed
        assert p["category"] in categories
        assert p["repo_path"].endswith("/")
    assert sum(1 for p in projects if p["featured"]) == 3


def test_project_detail(client):
    r = client.get("/api/projects/dotartkit")
    assert r.status_code == 200
    p = r.json()
    assert p["id"] == "dotartkit"
    assert p["demo"] == "dotart"
    assert p["category"] == "art"


def test_project_detail_404(client):
    assert client.get("/api/projects/no-such").status_code == 404


def test_project_papers(client):
    r = client.get("/api/projects/oilpaintingstudio/papers")
    assert r.status_code == 200
    papers = r.json()
    assert {p["id"] for p in papers} >= {"canvas3d", "dynamic-painting-survey", "inkflow"}
    assert client.get("/api/projects/no-such/papers").status_code == 404


def test_papers_structure(client):
    r = client.get("/api/papers")
    assert r.status_code == 200
    papers = r.json()
    assert len(papers) == 5
    project_ids = {p["id"] for p in client.get("/api/projects").json()}
    for paper in papers:
        for field in ("id", "title", "venue", "status_zh", "status_en", "project", "pdf_available"):
            assert field in paper
        assert paper["project"] in project_ids


def test_stats(client):
    r = client.get("/api/stats")
    assert r.status_code == 200
    s = r.json()
    assert s == {"projects": 9, "papers": 5, "paintings": 18}


def test_data_files_schema_valid():
    # services 加载即校验; 显式调用确保测试套件触发
    from app.services import content
    assert len(content.projects()) == 9
    assert len(content.papers()) == 5


# ---------- 媒体探测 (tmp 仓库根) ----------

@pytest.fixture()
def tmp_repo(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_REPO_ROOT", str(tmp_path))
    yield tmp_path


def _make(root, rel: str, size: int = 16) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG" + b"\x00" * (size - 4))


def test_manifest_only_returns_existing(tmp_repo):
    _make(tmp_repo, "DotArtKit/outputs/demo/cat_seurat.png")
    _make(tmp_repo, "ArtRealm3D/docs/screenshot_tour_ch1.png")
    from app.services import media
    items = media.probe_media()
    ids = [i["id"] for i in items]
    assert "dotart-cat-seurat" in ids
    assert "artrealm-tour1" in ids
    assert "gesture-tab1" not in ids
    assert all(i["kind"] in {"video", "frames", "image"} for i in items)


def test_manifest_frames_sorted(tmp_repo):
    d = "bak/OilPaintingRevive/output/demo_run/stage4/rgb"
    for i in (0, 1, 2, 10):
        _make(tmp_repo, f"{d}/frame_{i:04d}.png")
    from app.services import media
    items = [i for i in media.probe_media() if i["kind"] == "frames"]
    assert len(items) == 1
    urls = items[0]["urls"]
    assert urls[0].endswith("frame_0000.png")
    assert urls[-1].endswith("frame_0010.png")
    assert len(urls) == 4


# ---------- 媒体/PDF 白名单 ----------

def test_media_serves_allowed_file(tmp_repo):
    rel = "DotArtKit/outputs/demo/cat_seurat.png"
    _make(tmp_repo, rel)
    c = TestClient(create_app())
    r = c.get(f"/media/{rel}")
    assert r.status_code == 200
    assert r.content.startswith(b"\x89PNG")


def test_media_rejects_traversal_and_disallowed(tmp_repo):
    _make(tmp_repo, "DotArtKit/outputs/demo/evil.py")
    _make(tmp_repo, "secrets/token.png")
    c = TestClient(create_app())
    for rel in ("../app/main.py", "..%2F..%2Fetc%2Fpasswd", "DotArtKit/../../README.md",
                "DotArtKit/outputs/demo/evil.py", "secrets/token.png"):
        assert c.get(f"/media/{rel}").status_code == 404, rel


def test_pdf_whitelist(tmp_repo):
    _make(tmp_repo, "DotArtKit/paper/main.pdf")
    _make(tmp_repo, "notpaper/x.pdf")
    c = TestClient(create_app())
    assert c.get("/pdf/DotArtKit/paper/main.pdf").status_code == 200
    assert c.get("/pdf/notpaper/x.pdf").status_code == 404
    assert c.get("/pdf/DotArtKit/paper/missing.pdf").status_code == 404


def test_pdf_availability_flag(tmp_repo):
    _make(tmp_repo, "DotArtKit/paper/main.pdf")
    c = TestClient(create_app())
    papers = {p["id"]: p for p in c.get("/api/papers").json()}
    assert papers["spatially-aware-stippling"]["pdf_available"] is True
    assert papers["inkflow"]["pdf_available"] is False  # pdf_path 为 null


# ---------- 根路由与 SPA history fallback ----------

def test_root_json_when_no_dist(tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.DIST_DIR", tmp_path / "no-such-dist")
    c = TestClient(create_app())
    r = c.get("/")
    assert r.status_code == 200
    assert r.json()["app"] == "Portal"
    # 无 dist 时深链接直接 404 (无 fallback 可用)
    assert c.get("/projects").status_code == 404


@pytest.fixture()
def dist_app(tmp_path, monkeypatch):
    fake = tmp_path / "dist"
    (fake / "assets").mkdir(parents=True)
    (fake / "assets" / "app.js").write_text("console.log('app')")
    (fake / "index.html").write_text("<html><body>SPA</body></html>")
    monkeypatch.setattr("app.config.DIST_DIR", fake)
    return TestClient(create_app())


def test_root_serves_index(dist_app):
    r = dist_app.get("/")
    assert r.status_code == 200
    assert "SPA" in r.text


def test_spa_history_fallback(dist_app):
    # 深链接直刷 → index.html (vue-router history 模式核心需求)
    for path in ("/projects", "/project/dotartkit", "/demo/fcp", "/papers", "/about"):
        r = dist_app.get(path)
        assert r.status_code == 200, path
        assert "SPA" in r.text, path


def test_fallback_does_not_hijack_reserved(dist_app):
    assert dist_app.get("/api/health").status_code == 200
    assert dist_app.get("/api/unknown-endpoint").status_code == 404
    assert dist_app.get("/media/missing.png").status_code == 404
    assert dist_app.get("/pdf/missing.pdf").status_code == 404
    assert dist_app.get("/assets/missing.js").status_code == 404
    # 看起来像文件的未知路径 → 404 而非 HTML
    assert dist_app.get("/favicon.ico").status_code == 404


def test_assets_served(dist_app):
    r = dist_app.get("/assets/app.js")
    assert r.status_code == 200
    assert "app" in r.text
