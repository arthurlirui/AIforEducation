"""Run the complete Artilus asset production pipeline with check failures surfaced."""
from __future__ import annotations

import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--blender", default="blender")
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--verify-only", action="store_true")
    p.add_argument("--quick", action="store_true")
    args = p.parse_args()
    repo = args.repo.resolve()
    scripts = repo / "Portal" / "scripts" / "artilus"
    assets = repo / "Portal" / "frontend" / "public" / "artilus" / "assets"
    brand_source = repo / "OilPaintingStudio" / "gui" / "public" / "brand" / "artilus"
    for name in ("artilus-mark.png", "artilus-favicon.png"):
        source = brand_source / name
        if not source.is_file():
            raise FileNotFoundError(f"Brand asset missing: {source}")
        (repo / "Portal" / "frontend" / "public" / "artilus" / name).write_bytes(source.read_bytes())
    public_brand = repo / "Portal" / "frontend" / "public" / "artilus"
    wordmark_source = repo / "Artilus" / "brand" / "artilus-oil-wordmark.svg"
    for name in ("artilus-oil-wordmark.svg", "artilus-oil-mark.svg",
                 "artilus-oil-word.svg", "artilus-oil-word-reversed.svg"):
        source = repo / "Artilus" / "brand" / name
        if not source.is_file():
            raise FileNotFoundError(f"Brand asset missing: {source}")
        (public_brand / name).write_bytes(source.read_bytes())
    commands = [
        [args.python, "-X", "utf8", str(scripts / "export_content.py"), "--repo", str(repo)],
        [args.python, "-X", "utf8", str(scripts / "export_artwork_info.py"), "--repo", str(repo)],
        [args.python, "-X", "utf8", str(scripts / "prepare_images.py"), "--repo", str(repo)],
    ]
    for command in commands:
        subprocess.run(command, check=True)
    if not args.verify_only:
        for mode in ("gallery", "world"):
            command = [args.blender, "-b", "-t", "4", "--python-exit-code", "1", "--python", str(scripts / "build_scenes.py"),
                       "--", "--repo", str(repo), "--mode", mode]
            if args.quick:
                command.append("--quick")
                if mode == "world":
                    command.extend(["--frames", "4"])
            if mode == "world":
                command.append("--animate")
            subprocess.run(command, check=True)
        frames = assets / "animation-frames" / "frame_%04d.png"
        subprocess.run(["ffmpeg", "-y", "-framerate", "12", "-i", str(frames), "-c:v", "libx264", "-crf", "19",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(assets / "starry-world.mp4")], check=True)
        subprocess.run(["ffmpeg", "-y", "-framerate", "12", "-i", str(frames), "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "30",
                        "-threads", "4", "-deadline", "good", "-cpu-used", "3", "-pix_fmt", "yuv420p",
                        str(assets / "starry-world.webm")], check=True)
    for name in ("gallery", "world"):
        glb = assets / f"{name}.glb"
        header, version, total_length = struct.unpack("<4sII", glb.read_bytes()[:12])
        data = glb.read_bytes()
        length, chunk_type = struct.unpack("<I4s", data[12:20])
        assert header == b"glTF" and version == 2 and chunk_type == b"JSON", (header, version, chunk_type)
        model = json.loads(data[20:20 + length])
        assert len(model.get("meshes", [])) > 20, f"Missing scene geometry: {name}"
        assert model.get("images"), f"Missing embedded artwork textures: {name}"
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate",
                            "-of", "json", str(assets / "starry-world.mp4")], capture_output=True, text=True, check=True)
    video = json.loads(probe.stdout)
    expected_duration = (4 / 12) if args.quick else 8.0
    assert abs(float(video["format"]["duration"]) - expected_duration) < .02
    assert video["streams"][0]["codec_name"] == "h264"
    assert int(video["format"]["size"]) > 10000
    webm_probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate",
                                 "-of", "json", str(assets / "starry-world.webm")], capture_output=True, text=True, check=True)
    webm = json.loads(webm_probe.stdout)
    assert webm["streams"][0]["codec_name"] == "vp9"
    assert abs(float(webm["format"]["duration"]) - float(video["format"]["duration"])) < .02
    print(json.dumps({"glb": "validated", "video": video, "webm": webm}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
