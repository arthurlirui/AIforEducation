"""Export curated Artilus content and locally available artwork images.

No network access. The artwork metadata intentionally distinguishes the
public-domain original from the unverified provenance of local digital files.
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--repo", type=Path, required=True)
args = p.parse_args()
repo: Path = args.repo.resolve()
portal = repo / "Portal"
source = portal / "frontend" / "public" / "artilus"
(source / "paintings").mkdir(parents=True, exist_ok=True)
(portal / "backend" / "app" / "data").mkdir(parents=True, exist_ok=True)

spec = importlib.util.spec_from_file_location(
    "artrealm_masterpieces",
    repo / "ArtRealm3D" / "backend" / "app" / "data" / "masterpieces.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
starry = copy.deepcopy(next(x for x in module.MASTERPIECES if x["id"] == "starry-night"))
chapters = [{
    "id": chapter["id"],
    "title": chapter["title"],
    "subtitle": chapter["subtitle"],
    "text": chapter["text"],
    "duration": chapter["duration"],
    "artwork": "starry-night",
} for chapter in starry["chapters"]]

works = [
    dict(id="starry-night", mesh="StarryNight", title_zh="星月夜", title_en="The Starry Night",
         artist_zh="文森特·梵高", artist_en="Vincent van Gogh", year="1889",
         collection="纽约现代艺术博物馆 MoMA", source_url="https://www.moma.org/collection/works/79802",
         filename="Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg", image="starry-night.jpg",
         color="#466da3", camera=[0, 3.0, -7.3], target=[0, 3.05, -13.66],
         lesson_zh="天空的运动与小镇的宁静如何彼此对照？观察最亮的星、最暗的树与最深的空间层次。",
         lesson_en="How does the moving sky contrast with the quiet village? Compare its brightest stars, darkest trees and layered depth.",
         quiz_index=0),
    dict(id="mona-lisa", mesh="MonaLisa", title_zh="蒙娜丽莎", title_en="Mona Lisa",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1503–1519",
         collection="巴黎卢浮宫", source_url="https://www.louvre.fr/en/explore/the-palace/from-the-palace/mona-lisa",
         filename="TheMonaLisa.jpg", image="mona-lisa.jpg", color="#9a7450",
         camera=[-5.6, 2.9, -9.4], target=[-5.65, 3.05, -13.66],
         lesson_zh="寻找视线、手势与山水远景之间的关系。人物并没有与背景分离，环境同样参与叙事。",
         lesson_en="Follow the gaze, hands and distant landscape. The setting is part of the portrait's story, not a separate backdrop."),
    dict(id="pissarro-garden", mesh="PissarroGarden", title_zh="蓬图瓦兹的花园", title_en="The Garden of the Mathurins, Pontoise",
         artist_zh="卡米耶·毕沙罗", artist_en="Camille Pissarro", year="1877",
         collection="印象派与日常风景", source_url=None, filename="GardenOfLesMathurinsAtPontoise.jpg",
         image="pissarro-garden.jpg", color="#8a9c73", camera=[5.6, 2.9, -9.4], target=[5.65, 3.05, -13.66],
         lesson_zh="从前景的花园走向远处建筑，说一说光线如何穿过不同层次的空间。",
         lesson_en="Move from the garden toward the buildings and observe how light connects different planes of space."),
    dict(id="last-supper", mesh="LastSupper", title_zh="最后的晚餐", title_en="The Last Supper",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1495–1498",
         collection="米兰恩宠圣母教堂", source_url="https://cenacolovinciano.org/en/the-museum/the-work-of-art/",
         filename="LastSupper.jpg", image="last-supper.jpg", color="#ab977a",
         camera=[-4.2, 2.9, -4.8], target=[-9.62, 3.0, -4.8],
         lesson_zh="沿着透视消失线找到画面中心，再观察人物姿态如何形成一组组叙事节奏。",
         lesson_en="Follow the perspective lines to the central figure, then observe the rhythm of gestures among the groups."),
    dict(id="annunciation", mesh="Annunciation", title_zh="天使报喜", title_en="Annunciation",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1472–1476",
         collection="佛罗伦萨乌菲兹美术馆", source_url="https://www.uffizi.it/en/artworks/annunciation-leonardo",
         filename="Annunciation.jpg", image="annunciation.jpg", color="#73816b",
         camera=[-4.2, 2.9, 5.6], target=[-9.62, 3.0, 5.6],
         lesson_zh="比较人物、庭院与远山三个空间层次，找出用来建立深度的物体和视线。",
         lesson_en="Compare the figures, courtyard and distant mountains. Which objects and sight lines establish depth?"),
    dict(id="lady-ermine", mesh="LadyErmine", title_zh="抱银鼠的女子", title_en="Lady with an Ermine",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1489–1491",
         collection="克拉科夫恰尔托雷斯基博物馆", source_url="https://mnw.art.pl/",
         filename="Lady with an Ermine.jpg", image="lady-ermine.jpg", color="#74664e",
         camera=[4.2, 2.9, -4.8], target=[9.62, 3.0, -4.8],
         lesson_zh="观察人物的肩、头与银鼠分别朝向哪里。不同方向怎样让静态肖像充满动势？",
         lesson_en="Compare the directions of the sitter's shoulders, head and the ermine. How do they animate a still portrait?"),
    dict(id="portrait-musician", mesh="PortraitMusician", title_zh="音乐家肖像", title_en="Portrait of a Musician",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1483–1487",
         collection="米兰盎博罗削图书馆", source_url="https://www.ambrosiana.it/en/",
         filename="Portrait of a Musician.jpg", image="portrait-musician.jpg", color="#7b7557",
         camera=[4.2, 2.9, 5.6], target=[9.62, 3.0, 5.6],
         lesson_zh="留意乐谱、目光与明暗交界。画家如何用一个动作提示人物的身份？",
         lesson_en="Notice the score, gaze and changing light. How does one gesture reveal something about this person?"),
]
for art in works:
    art["asset"] = f"/media/images/{art.pop('filename')}"
    art["rights_status"] = "original_public_domain_digital_source_pending"
    art["rights_zh"] = "原作为公共领域；本地数字图像的来源及复制授权尚待核验，仅限本地项目演示。"
    art["rights_en"] = "The original artwork is public domain. The source and reproduction rights of this local digital file still require verification; local demonstration only."
    art["image"] = f"/artilus/paintings/{art['image']}"
    shutil.copy2(repo / "images" / Path(art["asset"]).name, source / "paintings" / Path(art["image"]).name)

payload = {
    "project": {
        "name": "Artilus",
        "tagline_zh": "让名画，成为可以走进的世界",
        "tagline_en": "Step inside a painting. Discover a new way to learn.",
        "description_zh": "Artilus 将艺术观察、三维探索与再创作连成一条学习旅程。这里不仅有作品可看，还有空间可走、问题可想、世界可创造。",
        "description_en": "Artilus connects close looking, spatial exploration and creative reinterpretation in one interactive learning journey.",
    },
    "artworks": works,
    "chapters": chapters,
    "quiz": starry["quiz"],
    "scenes": {
        "gallery": {
            "model": "/artilus/assets/gallery.glb", "poster": "/artilus/assets/gallery-poster.png",
            "blender": "/media/Portal/assets/artilus/museum.blend",
            "source": "Original Blender scene, authored for Artilus; not a surveyed Louvre reconstruction.",
        },
        "world": {
            "model": "/artilus/assets/world.glb", "poster": "/artilus/assets/world-poster.png",
            "blender": "/media/Portal/assets/artilus/starry-world.blend",
            "video": "/artilus/assets/starry-world.mp4",
            "webm": "/artilus/assets/starry-world.webm",
            "source": "Original Blender reinterpretation with the local public-domain painting as reference; not a TripoSplat result.",
        },
    },
    "bounds": {"x": 8.65, "z": 12.45},
    "benches": [{"x": -4, "z": -1, "width": 1.7, "depth": 4.1}, {"x": 4, "z": -1, "width": 1.7, "depth": 4.1}],
}
text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
(source / "curated.json").write_text(text, encoding="utf-8")
(portal / "backend" / "app" / "data" / "artilus.json").write_text(text, encoding="utf-8")
print(f"Exported {len(works)} artworks, {len(chapters)} chapters and {len(starry['quiz'])} quiz questions.")
