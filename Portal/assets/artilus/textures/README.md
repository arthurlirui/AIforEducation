# Gallery surface textures

All textures used by the gallery scene are CC0 (public domain) or generated from
those CC0 sources and embedded into `Portal/frontend/public/artilus/assets/gallery.glb`
by `Portal/scripts/artilus/build_scenes.py`.

| File | Source | License | Processing |
| --- | --- | --- | --- |
| `GrandFloorTiles.jpg` | ambientCG `Tiles081` (2K-JPG, Color) — https://ambientcg.com/view?id=Tiles081 | CC0 1.0 | Re-encoded JPEG; retained as an alternative surface |
| `TealDamaskWall.jpg` | Poly Haven `floral_jacquard` (2K diffuse) — https://polyhaven.com/a/floral_jacquard | CC0 1.0 | Recolored to deep petrol-blue damask and resized to 1024×1024 |
| `WainscotCreamMarble.jpg` | ambientCG `Marble020` (2K-JPG, Color) — https://ambientcg.com/view?id=Marble020 | CC0 1.0 | Resized to 1024×1024 |

`HanBaiyuMarble.png` and `HanBaiyuFloor.png` are deterministic derivatives of the
CC0 `WainscotCreamMarble.jpg`: warm-grey whitening, restrained mineral veins and
fine paving joints. The build recreates and embeds both textures, so no network
download or additional source dependency is required.

The 21 painting textures are the local public-domain artwork files under `images/`
and keep their existing rights notes in `Portal/assets/artilus/.gitignore` /
`curated.json`.
