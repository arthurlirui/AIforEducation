"""config 层测试: 默认值 / yaml 加载 / ${ENV} 替换 / 相对路径锚定."""

from pathlib import Path

from algohub.config import AlgoHubConfig, load_config


def test_default_config():
    cfg = AlgoHubConfig()
    assert cfg.port == 8720
    assert cfg.gpu_limit == 1
    assert cfg.llm.enabled is False
    assert cfg.sandbox.timeout_s == 120


def test_load_yaml_and_anchor(tmp_path: Path):
    abs_dir = tmp_path / "abs_skills"
    cfg_file = tmp_path / "algohub.yaml"
    cfg_file.write_text(
        f"port: 9999\ndata_dir: ./mydata\n"
        f"skills_dirs: [./skills, {abs_dir.as_posix()}]\n"
        f"adapters: [echo]\n", encoding="utf-8")
    cfg = load_config(cfg_file)
    assert cfg.port == 9999
    # 相对路径锚定到配置文件所在目录, 绝对路径不动
    assert cfg.data_dir == str((tmp_path / "mydata").resolve())
    assert cfg.skills_dirs[1] == str(abs_dir)
    assert cfg.adapters == ["echo"]


def test_env_substitution(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ALGOHUB_TEST_KEY", "sk-secret")
    monkeypatch.delenv("ALGOHUB_TEST_MISSING", raising=False)
    cfg_file = tmp_path / "algohub.yaml"
    cfg_file.write_text(
        "llm:\n  base_url: ${ALGOHUB_TEST_KEY}@host\n"
        "  api_key_env: ALGOHUB_TEST_MISSING\n", encoding="utf-8")
    cfg = load_config(cfg_file)
    assert cfg.llm.base_url == "sk-secret@host"


def test_llm_api_key_from_env(monkeypatch):
    monkeypatch.setenv("MY_KEY", "abc")
    cfg = AlgoHubConfig(llm={"api_key_env": "MY_KEY"})
    assert cfg.llm.api_key() == "abc"
