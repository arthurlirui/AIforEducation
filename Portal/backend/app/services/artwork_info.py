"""Read-only, backend-stored artwork dossiers for the physical gallery plaques."""
from __future__ import annotations

import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data" / "artwork_info.json"


def get_artwork_info(artwork_id: str) -> dict | None:
    data = json.loads(_DATA.read_text(encoding="utf-8"))
    if data.get("schema") != "artilus-artwork-info-v1":
        raise RuntimeError("unsupported artwork dossier schema")
    records = data.get("artworks", [])
    if len({record.get("id") for record in records}) != len(records):
        raise RuntimeError("duplicate artwork dossier id")
    if len(records) != 18:
        raise RuntimeError("incomplete artwork dossier collection")
    record = next((record for record in records if record.get("id") == artwork_id), None)
    if record is None:
        return None
    for key in ("title_zh", "title_en", "collection_zh", "collection_en", "image"):
        if not record.get(key):
            raise RuntimeError(f"missing artwork dossier field: {key}")
    sections = record.get("sections", [])
    if not sections or len({section.get("id") for section in sections}) != len(sections):
        raise RuntimeError(f"invalid artwork dossier sections: {artwork_id}")
    for section in sections:
        for key in ("title_zh", "title_en", "text_zh", "text_en"):
            if not section.get(key):
                raise RuntimeError(f"missing bilingual dossier text: {artwork_id}")
    source_url = record.get("source_url")
    if source_url and not (source_url.startswith("https://") or source_url.startswith("http://")):
        raise RuntimeError(f"invalid artwork source URL: {artwork_id}")
    return record
