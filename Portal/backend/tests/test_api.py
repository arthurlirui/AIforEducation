"""Portal 后端 API 测试 (离线; 媒体探测用 tmp 目录, 不依赖仓库真实文件)。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import config, content
from app.main import create_app


@pytest.fixture()
def client():
    return TestClient(create_app())


# ---------- 内容元数据 ----------

def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_projects_structure(client):
    r = client.get("/api/projects")
    assert r.status_code == 200
    projects = r.json()["projects"]
    assert len(projects) == 9
    ids = [p["id"] for p in projects]
    assert len(set(ids)) == 9
    allowed_demos = {"dotart", "layers", "terrain", "pattern", "nodegraph", "slideshow", "gallery"}
    for p in projects:
        for field in ("id", "name_zh", "name_en", "tagline_zh", "tagline_en",
                      "desc_zh", "desc_en", "accent", "demo", "repo_path"):
            assert p.get(field), f"{p.get('id')}.{field} 缺失"
        assert p["accent"].startswith("#") and len(p["accent"]) == 7
        assert p["demo"] in allowed_demos
        assert p["repo_path"].endswith("/")


def test_papers_structure(client):
    r = client.get("/api/papers")
    assert r.status_code == 200
    papers = r.json()["papers"]
    assert len(papers) == 5
    known_projects = {p["id"] for p in content.PROJECTS}
    for paper in papers:
        for field in ("id", "title", "venue", "status_zh", "status_en", "project"):
            assert paper.get(field), f"{paper.get('id')}.{field} 缺失"
        assert paper["project"] in known_projects
        # pdf_path 允许 None (未编译), 但必须指向白名单目录
        if paper["pdf_path"] is not None:
            assert paper["pdf_path"].endswith(".pdf")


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
    # 缺失的条目应被省略
    from app import media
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
    from app import media
    items = [i for i in media.probe_media() if i["kind"] == "frames"]
    assert len(items) == 1
    urls = items[0]["urls"]
    assert urls[0].endswith("frame_0000.png")
    assert urls[-1].endswith("frame_0010.png")
    assert len(urls) == 4


def test_manifest_video(tmp_repo):
    _make(tmp_repo, "bak/OilPaintingRevive/output/demo_run/stage5/final_mock.mp4")
    from app import media
    items = [i for i in media.probe_media() if i["id"] == "revive-final-video"]
    assert len(items) == 1
    assert items[0]["url"] == "/media/bak/OilPaintingRevive/output/demo_run/stage5/final_mock.mp4"


# ---------- 媒体服务白名单 ----------

def test_media_serves_allowed_file(tmp_repo):
    rel = "DotArtKit/outputs/demo/cat_seurat.png"
    _make(tmp_repo, rel)
    from app.main import create_app as _caf
    c = TestClient(_caf())
    r = c.get(f"/media/{rel}")
    assert r.status_code == 200
    assert r.content.startswith(b"\x89PNG")


def test_media_rejects_traversal(tmp_repo):
    c = TestClient(create_app())
    for rel in ("../app/main.py", "..%2F..%2Fetc%2Fpasswd", "DotArtKit/../../README.md"):
        r = c.get(f"/media/{rel}")
        assert r.status_code == 404, rel


def test_media_rejects_disallowed_ext_and_dir(tmp_repo):
    _make(tmp_repo, "DotArtKit/outputs/demo/evil.py")
    _make(tmp_repo, "secrets/token.png")
    c = TestClient(create_app())
    assert c.get("/media/DotArtKit/outputs/demo/evil.py").status_code == 404
    assert c.get("/media/secrets/token.png").status_code == 404


def test_pdf_whitelist(tmp_repo):
    _make(tmp_repo, "DotArtKit/paper/main.pdf")
    _make(tmp_repo, "GestureCoach/latex/IJCAI2027/main.pdf")
    _make(tmp_repo, "notpaper/x.pdf")
    c = TestClient(create_app())
    assert c.get("/pdf/DotArtKit/paper/main.pdf").status_code == 200
    assert c.get("/pdf/GestureCoach/latex/IJCAI2027/main.pdf").status_code == 200
    assert c.get("/pdf/notpaper/x.pdf").status_code == 404
    assert c.get("/pdf/DotArtKit/paper/missing.pdf").status_code == 404


# ---------- 根路由 ----------

def test_root_json_when_no_dist(tmp_path, monkeypatch):
    # dist 不存在时 → 返回 JSON 元信息 (monkeypatch 避免依赖真实构建产物)
    monkeypatch.setattr(config, "DIST_DIR", tmp_path / "no-such-dist")
    c = TestClient(create_app())
    r = c.get("/")
    assert r.status_code == 200
    assert r.json()["app"] == "Portal"


def test_root_redirects_when_dist_exists(tmp_path, monkeypatch):
    # dist 存在时 → 302 到 /index.html
    fake_dist = tmp_path / "dist"
    fake_dist.mkdir()
    (fake_dist / "index.html").write_text("<html></html>")
    monkeypatch.setattr(config, "DIST_DIR", fake_dist)
    c = TestClient(create_app())
    r = c.get("/", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "/index.html"
    # 跟随后应拿到 index.html
    r2 = c.get("/")
    assert r2.status_code == 200 and "html" in r2.headers.get("content-type", "")
