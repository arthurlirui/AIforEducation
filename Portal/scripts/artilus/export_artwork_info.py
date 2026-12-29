"""Generate backend artwork dossiers from the curated bilingual source notes.

The backend remains the source of the reading UI; no network requests are made.
The notes preserve which claims are school-reading guidance and which describe
collection, attribution or provenance, so uncertain attribution stays labelled.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

COLLECTION_EN = {
    "starry-night": "The Museum of Modern Art (MoMA), New York",
    "mona-lisa": "The Louvre, Paris",
    "pissarro-garden": "Impressionism and the everyday landscape",
    "last-supper": "Santa Maria delle Grazie, Milan",
    "annunciation": "The Uffizi Galleries, Florence",
    "lady-ermine": "The Czartoryski Museum, Kraków",
    "portrait-musician": "The Ambrosian Library, Milan",
    "ginevra-de-benci": "National Gallery of Art, Washington, D.C.",
    "madonna-carnation": "Alte Pinakothek, Munich",
    "titian-portrait": "The Metropolitan Museum of Art, New York",
    "bellini-young-man": "Brooklyn Museum, New York",
    "prophet-jeremiah": "Sistine Chapel, Vatican City",
    "prophet-joel": "Sistine Chapel, Vatican City",
    "castelfranco-madonna": "Cathedral of Castelfranco Veneto, Italy",
    "bouguereau-rest": "The Cleveland Museum of Art",
    "leonardo-self-portrait": "Private collection; attribution remains under discussion",
    "bridge-at-moret": "Musée d'Orsay, Paris",
    "torment-of-saint-anthony": "Kimbell Art Museum, Fort Worth",
}

# Additional fact checked against MoMA's collection object 472.1941.
RESEARCH_NOTES = {
    "starry-night": [
        {
            "label_zh": "馆藏记录：圣雷米，1889年6月；布面油画 73.7 × 92.1 cm",
            "label_en": "Collection record: Saint-Rémy, June 1889; oil on canvas, 73.7 × 92.1 cm",
            "body_zh": "MoMA 馆藏对象 472.1941 指出，画面结合了从疗养院窗口所见的景象、记忆和想象，而非一次夜空的定点写生。",
            "body_en": "MoMA object 472.1941 explains that the work combines the asylum-window view, memory and imagination, rather than documenting one observed night sky exactly.",
        },
    ],
    "leonardo-self-portrait": [
        {
            "label_zh": "归属说明：即使有专家支持达·芬奇所作，也应把归属讨论与作者证书分开。",
            "label_en": "Attribution note: agreement about a Leonardo attribution is not the same as an established authorship record.",
            "body_zh": "本卡保留“归属存疑”的办学说明，不把它作为达·芬奇真迹直接介绍。",
            "body_en": "This dossier retains the disputed-attribution label instead of presenting the drawing as a confirmed Leonardo original.",
        },
    ],
}


def export(repo: Path) -> None:
    curated_path = repo / "Portal" / "frontend" / "public" / "artilus" / "curated.json"
    target = repo / "Portal" / "backend" / "app" / "data" / "artwork_info.json"
    curated = json.loads(curated_path.read_text(encoding="utf-8"))
    records = []
    for artwork in curated["artworks"]:
        artwork_id = artwork["id"]
        # Use museum-topic vocabulary when no institutional record is assigned.
        source_title = "Leonardo self-portrait attribution discussion" if artwork_id == "leonardo-self-portrait" else artwork["collection"]
        records.append({
            "id": artwork_id,
            "image": artwork["image"],
            "title_zh": artwork["title_zh"],
            "title_en": artwork["title_en"],
            "artist_zh": artwork["artist_zh"],
            "artist_en": artwork["artist_en"],
            "year": artwork["year"],
            "collection_zh": artwork["collection"],
            "collection_en": COLLECTION_EN[artwork_id],
            "sections": artwork["appreciation"]["sections"],
            "research_notes": RESEARCH_NOTES.get(artwork_id, []),
            "source_title": source_title,
            "source_url": artwork.get("source_url"),
            "rights_status": artwork["rights_status"],
            "rights_zh": artwork["rights_zh"],
            "rights_en": artwork["rights_en"],
            "lesson_zh": artwork["lesson_zh"],
            "lesson_en": artwork["lesson_en"],
        })
    target.write_text(json.dumps({"schema": "artilus-artwork-info-v1", "artworks": records},
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {len(records)} backend artwork dossiers to {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    args = parser.parse_args()
    export(args.repo.resolve())
