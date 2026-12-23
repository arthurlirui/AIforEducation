"""Caller-invoked Blender GLB generation with bounded local artifacts."""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from ..common.config import PROJECT_ROOT, Settings
from .errors import ArtilusConfigurationError, ArtilusProviderError
from .schemas import SceneSpec

BUILDER_SCRIPT = PROJECT_ROOT / "scripts" / "artilus_blender_builder.py"


def output_root(settings: Settings) -> Path:
    root = settings.artilus_output_dir
    return root if root.is_absolute() else PROJECT_ROOT / root


def validate_job_artifact(root: Path, job_id: str, filename: str) -> Path:
    """Allow only canonical UUID jobs and exact known output filenames."""
    try:
        parsed = UUID(job_id)
    except (ValueError, AttributeError) as exc:
        raise FileNotFoundError("artifact not found") from exc
    if str(parsed) != job_id or filename not in {"scene.glb", "animation.mp4", "guide.mp4"}:
        raise FileNotFoundError("artifact not found")
    root = root.resolve()
    parent = (root / job_id).resolve()
    if parent.parent != root:
        raise FileNotFoundError("artifact not found")
    path = (parent / filename).resolve()
    if path.parent != parent or not path.is_file():
        raise FileNotFoundError("artifact not found")
    return path


@dataclass(frozen=True)
class BlenderBuilder:
    executable: Path
    root: Path
    timeout_seconds: int = 180

    @classmethod
    def from_settings(cls, settings: Settings) -> "BlenderBuilder":
        explicit = settings.artilus_blender_path.strip()
        if explicit:
            executable = Path(explicit).expanduser()
            if not executable.is_file():
                raise ArtilusConfigurationError(
                    "ARTILUS_BLENDER_PATH does not point to a Blender executable"
                )
        else:
            discovered = shutil.which("blender")
            if not discovered:
                raise ArtilusConfigurationError(
                    "GLB generation requires Blender; configure ARTILUS_BLENDER_PATH"
                )
            executable = Path(discovered)
        if not BUILDER_SCRIPT.is_file():
            raise ArtilusConfigurationError("the local Artilus Blender builder script is missing")
        return cls(executable=executable.resolve(), root=output_root(settings))

    def build(self, plan_id: str, spec: SceneSpec) -> Path:
        # Revalidate at the persistence boundary, including calls from outside the API.
        validated = SceneSpec.model_validate(spec.model_dump())
        try:
            canonical_id = str(UUID(plan_id))
        except (ValueError, AttributeError) as exc:
            raise ArtilusProviderError("GLB jobs require a canonical UUID plan id") from exc
        if canonical_id != plan_id:
            raise ArtilusProviderError("GLB jobs require a canonical UUID plan id")
        job = self.root / plan_id
        try:
            job.mkdir(parents=True, exist_ok=False)
        except OSError as exc:
            raise ArtilusProviderError("could not create the local GLB job directory") from exc
        spec_path = job / "spec.json"
        output = job / "scene.glb"
        spec_path.write_text(
            json.dumps(validated.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        command = [
            str(self.executable),
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(BUILDER_SCRIPT),
            "--",
            str(spec_path),
            str(output),
        ]
        try:
            completed = subprocess.run(
                command,
                cwd=PROJECT_ROOT,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ArtilusProviderError("local Blender GLB generation failed") from exc
        if completed.returncode != 0:
            raise ArtilusProviderError("local Blender GLB generation failed")
        try:
            if not output.is_file() or output.read_bytes()[:4] != b"glTF":
                raise ArtilusProviderError("Blender did not produce a valid GLB container")
        except OSError as exc:
            raise ArtilusProviderError("Blender did not produce a readable GLB artifact") from exc
        return output
