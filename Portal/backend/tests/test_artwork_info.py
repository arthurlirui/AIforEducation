"""Backend-stored artwork dossiers and plaque-detail API."""
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.artwork_info import get_artwork_info


def test_all_eighteen_dossiers_match_catalog_and_have_bilingual_details():
    records = get_artwork_info("starry-night")
    assert records["id"] == "starry-night"
    assert records["image"] == "/artilus/paintings/starry-night.jpg"
    assert records["source_url"] == "https://www.moma.org/collection/works/79802"
    assert records["research_notes"][0]["label_en"].startswith("Collection record")
    assert len(records["sections"]) >= 3
    assert all(section["title_zh"] and section["title_en"] for section in records["sections"])

    client = TestClient(create_app())
    catalog = client.get("/api/artilus/catalog").json()
    for artwork in catalog["artworks"]:
        response = client.get(f"/api/artilus/artworks/{artwork['id']}/detail")
        assert response.status_code == 200
        detail = response.json()
        assert detail["title_zh"] == artwork["title_zh"]
        assert detail["title_en"] == artwork["title_en"]
        assert detail["collection_en"]
        assert len(detail["sections"]) >= 3
        assert all(section["text_zh"] and section["text_en"] for section in detail["sections"])
        assert detail["rights_zh"] and detail["rights_en"]


def test_unknown_dossier_is_not_fabricated():
    client = TestClient(create_app())
    response = client.get("/api/artilus/artworks/not-a-real-painting/detail")
    assert response.status_code == 404
    assert get_artwork_info("not-a-real-painting") is None
