"""artifacts 工件库测试: sha 去重 / sidecar / 缩略图 / 血缘."""

import io
import json

import pytest
from PIL import Image

from algohub.core.artifacts import ArtifactStore
from algohub.core.store import Store, new_id


@pytest.fixture
def art(tmp_path):
    return ArtifactStore(tmp_path / "data", Store(tmp_path / "data" / "a.db"))


def _png_bytes(color=(255, 0, 0), size=(32, 24)):
    im = Image.new("RGB", size, color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_save_bytes_dedupe_and_sidecar(art, tmp_path):
    a1 = art.save_bytes(b"hello", "text/plain", title="一号")
    a2 = art.save_bytes(b"hello", "text/plain", title="二号")   # 同字节去重
    assert a1.id == a2.id
    blob = tmp_path / "data" / "artifacts" / a1.id[:2] / a1.id
    assert blob.read_bytes() == b"hello"
    sidecar = blob.with_suffix(".json")
    meta = json.loads(sidecar.read_text(encoding="utf-8"))
    assert meta["title"] in ("一号", "二号")
    assert art.read_bytes(a1.id) == b"hello"
    assert art.get(a1.id).size == 5


def test_save_image_and_thumbnail(art):
    info = art.save_image(Image.new("RGB", (64, 48), (0, 128, 255)),
                          title="测试图")
    assert info.media_type == "image/png"
    thumb = art.thumbnail(info.id, size=16)
    with Image.open(io.BytesIO(thumb)) as im:
        assert max(im.size) <= 16
    # 二次调用命中磁盘缓存 (内容一致即可)
    assert art.thumbnail(info.id, size=16) == thumb


def test_thumbnail_non_image_raises(art):
    info = art.save_bytes(b"not an image", "text/plain")
    with pytest.raises(ValueError):
        art.thumbnail(info.id)


def test_missing_artifact(art):
    assert art.get("f" * 64) is None
    with pytest.raises(FileNotFoundError):
        art.read_bytes("f" * 64)


def test_lineage(art):
    """工件 ← task ← plan ← 输入工件 的血缘链."""
    # 输入工件
    src = art.save_bytes(_png_bytes(), title="输入图")
    # 造一个 task + plan, 参数引用 src, 产物挂 task
    store = art._store
    pid, tid = new_id("plan"), new_id("task")
    spec = {"intent": "测试血缘", "steps": [
        {"key": "s1", "kind": "tool", "tool": "echo.run",
         "params": {"image": src.id, "text": "hi"}}]}
    store.save_plan(pid, "sess", spec, "confirmed")
    store.create_task(tid, pid)
    out = art.save_bytes(_png_bytes(color=(0, 255, 0)), title="产物",
                         task_id=tid)
    lin = art.lineage(out.id)
    assert lin["artifact"]["id"] == out.id
    assert lin["task"]["id"] == tid
    assert lin["plan"]["id"] == pid
    assert lin["inputs"] == [src.id]
    # 无 task 归属的工件血缘只有自身
    assert art.lineage(src.id)["task"] is None if False else \
        "task" not in art.lineage(src.id)
