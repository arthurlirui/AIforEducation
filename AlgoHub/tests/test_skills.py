"""skills 层测试: 目录加载 / 触发词匹配 / 参数校验 (内置技能为样例)."""

from pathlib import Path

import pytest

from algohub.core.skills.loader import SkillIndex, validate_json_schema

REPO_SKILLS = Path(__file__).resolve().parents[1] / "skills"


@pytest.fixture(scope="module")
def index():
    idx = SkillIndex()
    idx.load_dirs([REPO_SKILLS])
    return idx


def test_builtin_skills_loaded(index):
    ids = index.ids()
    assert {"cv.denoise", "cv.sharpen", "cv.resize", "image.info"} <= set(ids)
    info = index.require("cv.denoise").info()
    assert info["permission"] == "auto"
    assert info["origin"] == "builtin"
    assert info["params_schema"]["required"] == ["image"]


def test_load_failures_recorded(tmp_path):
    idx = SkillIndex()
    bad = tmp_path / "bad-skill"
    bad.mkdir()
    (bad / "skill.json").write_text("{ 不是合法 json", encoding="utf-8")
    idx.load_dirs([tmp_path, tmp_path / "no-such-dir"])
    assert idx.ids() == []
    assert "bad-skill" in idx.failures
    assert any(k.endswith("no-such-dir") for k in idx.failures)


def test_match_triggers(index):
    assert index.match_triggers("帮这张图去噪") == "cv.denoise"
    assert index.match_triggers("把图片锐化一下") == "cv.sharpen"
    assert index.match_triggers("这张图尺寸是多少") == "image.info"
    assert index.match_triggers("毫无关系的句子") is None


def test_validate_params(index):
    # 通过
    assert index.validate_params(
        "cv.denoise", {"image": "a" * 64}) is None
    assert index.validate_params(
        "cv.denoise", {"image": "a" * 64, "method": "gaussian",
                       "size": 5}) is None
    # 缺必填
    assert "必填" in index.validate_params("cv.denoise", {})
    # 非法枚举
    assert "允许范围" in index.validate_params(
        "cv.denoise", {"image": "a" * 64, "method": "bilateral"})
    # 类型错 + 范围错
    assert "integer" in index.validate_params(
        "cv.denoise", {"image": "a" * 64, "size": "big"})
    assert "最大值" in index.validate_params(
        "cv.denoise", {"image": "a" * 64, "size": 99})


def test_json_schema_validator_direct():
    schema = {"type": "object", "required": ["a"],
              "properties": {"a": {"type": "string"},
                             "n": {"type": "integer", "minimum": 1},
                             "b": {"type": "boolean"}}}
    assert validate_json_schema({"a": "x", "n": 2, "b": True}, schema) is None
    assert "boolean" in validate_json_schema({"a": "x", "b": 1}, schema)
    assert "boolean" in validate_json_schema({"a": "x", "n": True}, schema)
    assert "object" in validate_json_schema([1, 2], schema)
