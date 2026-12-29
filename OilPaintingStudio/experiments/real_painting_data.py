"""Load a verified real painting and its artist-authored paired geometry."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from oilpainting_studio.canvas3d.fields import extract_art_field
from oilpainting_studio.canvas3d.model import SceneSpec, TriangleMesh
from oilpainting_studio.canvas3d.pipeline import Canvas3DPrototype
from oilpainting_studio.video.mesh2video.camera import Camera


STARRING_IMAGE_SHA256 = "dbca2f16b195f6e83feb98d44c0d98eb0b39f560314efbedfedab9e45caa8a2f"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_starry_context(image_path: Path, scene_path: Path, curated_path: Path, *, blend_path: Path | None = None) -> tuple[Canvas3DPrototype, dict]:
    """Fail on incorrect file identity, source rights semantics or pose evidence."""
    actual_hash = file_sha256(image_path)
    if actual_hash != STARRING_IMAGE_SHA256:
        raise ValueError("input does not match the verified Starry Night image hash")
    curated = json.loads(curated_path.read_text(encoding="utf-8"))
    work = next(item for item in curated["artworks"] if item["id"] == "starry-night")
    rights = work["rights_status"]
    if rights != "original_public_domain_digital_source_pending":
        raise ValueError("rights status differs from the reviewed local-demo record")
    payload = json.loads(scene_path.read_text(encoding="utf-8"))
    if payload["schema_version"] != 1 or payload["coordinate_system"] != "blender_world_right_handed_with_camera_minus_z":
        raise ValueError("not the curated Blender scene schema")
    if payload["camera"]["source"] != "author_keyframed_camera_not_estimated":
        raise ValueError("the camera must preserve author registration rather than support estimation claims")
    objects = tuple(
        TriangleMesh(
            object_id=record["id"],
            label=record["name"],
            vertices=np.asarray(record["vertices"], dtype=np.float32),
            faces=np.asarray(record["faces"], dtype=np.int32),
            model_name=record["model_name"],
        )
        for record in payload["objects"]
    )
    if len(objects) != 328 or sum(len(obj.faces) for obj in objects) != 65504:
        raise ValueError("unexpected artist scene inventory")
    image = np.asarray(Image.open(image_path).convert("RGB").resize(
        (payload["width"], payload["height"]), Image.Resampling.LANCZOS,
    ))
    camera_data = payload["camera"]
    camera = Camera(
        payload["width"], payload["height"], camera_data["f_x"], camera_data["f_y"],
        camera_data["c_x"], camera_data["c_y"], camera_data["near"], camera_data["far"],
        np.asarray(camera_data["eye"]), np.asarray(camera_data["target"]), np.asarray(camera_data["up"]),
    )
    scene = SceneSpec(objects, payload["units"], payload["coordinate_system"])
    field = extract_art_field(image, stroke_cell_size=16)
    prototype = Canvas3DPrototype(scene, field, camera)
    trajectory_records = payload.get("camera_trajectory", [])
    if [entry.get("frame") for entry in trajectory_records] != [1, 48, 96]:
        raise ValueError("expected authored camera frames [1, 48, 96]")
    cameras = []
    for entry in trajectory_records:
        cameras.append(Camera(
            payload["width"], payload["height"], entry["f_x"], entry["f_y"],
            entry["c_x"], entry["c_y"], entry["near"], entry["far"],
            np.asarray(entry["eye"]), np.asarray(entry["target"]), np.asarray(entry["up"]),
        ))
    prototype.camera_trajectory = cameras
    metadata = {
        "sample_id": "starry-night",
        "is_real_historical_painting": True,
        "title": work["title_en"],
        "artist": work["artist_en"],
        "year": work["year"],
        "source_url": work["source_url"],
        "source_image": str(image_path),
        "source_image_sha256": actual_hash,
        "source_image_original_resolution": [1920, 1520],
        "evaluation_resolution": [payload["width"], payload["height"]],
        "rights_status": rights,
        "rights_note_zh": work["rights_zh"],
        "distribution_scope": "local_demo_not_unverified_open_license",
        "geometry_provenance": payload["scene_provenance"],
        "geometry_source": str(blend_path or payload["source_blend"]),
        "geometry_objects": len(objects),
        "geometry_triangles": int(sum(len(obj.faces) for obj in objects)),
        "camera_source": camera_data["source"],
        "camera_frames": [entry["frame"] for entry in trajectory_records],
        "generative_backend": "none_deterministic_reference_control",
        "neural_reconstruction_or_video_verified": False,
    }
    return prototype, metadata
