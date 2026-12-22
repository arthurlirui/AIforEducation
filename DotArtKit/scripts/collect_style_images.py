"""collect_style_images.py — 从 The Met Open Access API 采集波点风格高清图像.

与 scripts/collect_test_images.py 同规范 (2026-11-29 建立的 CC0 采集惯例):
    - 全部对象要求 isPublicDomain=true (The Met Open Access = CC0);
    - 保存原始分辨率原图 (不缩放), 即用户要求的高清图像;
    - 排除 train_images/ 与 test_images/ 已用 objectID, 三个数据集
      互不重叠, 可作为独立的风格参考集使用;
    - 写 manifest.json (objectID / 标题 / 作者 / 年代 / 来源 URL /
      许可 / SHA-256 / 分辨率), 供论文附录 dataset statement 引用.

数据来源: The Metropolitan Museum of Art Open Access API
    https://collectionapi.metmuseum.org/public/collection/v1.1/
检索采用 title=true 标题限定 (2026-12-20 验证): 全文检索 q=polka dot
会混入大量无关照片 (棒球卡等), 标题命中则为真正的波点/点纹作品 ——
19 世纪法国织物点纹样本版画、纺织设计稿、点纹服饰等; 不限定
medium (草间弥生等当代波点艺术均在版权期, 公版数据无法覆盖,
由生成管线本身补足).

用法 (在 DotArtKit/ 下):
    py -X utf8 scripts/collect_style_images.py            # 默认 30 张
    py -X utf8 scripts/collect_style_images.py --count 50 # 自定数量

仅依赖标准库 + PIL (图像解码/校验), 不引入 requests.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

from PIL import Image

API = "https://collectionapi.metmuseum.org/public/collection/v1.1"
OBJECT_API = "https://collectionapi.metmuseum.org/public/collection/v1"
SEED = 42  # objectID 洗牌种子: 保证采集可复现

# 检索词按相关度递进 (title=true 标题限定): "polka dot"/"polkadot" 命中
# 最准, "dotted"/"dot pattern" 为织物点纹样本版画的兜底
STYLE_QUERIES = ["polka dot", "polkadot", "dotted", "dot pattern"]

MIN_DIM = 600          # 高清下限: 原图最短边不足者跳过
MAX_ASPECT = 3.0       # 过滤极端长条 (织物细节图偶见)
MIN_LONG_EDGE = 1000   # 高清下限: 原图长边不足者跳过


def _get_json(url: str, retries: int = 3, timeout: int = 30) -> dict:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DotArtKit-experiments/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            if attempt == retries - 1:
                raise
            print(f"    [retry {attempt+1}] {e}", file=sys.stderr)
            time.sleep(1.5 * (attempt + 1))


def _download_image(url: str, retries: int = 3, timeout: int = 120) -> Image.Image:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DotArtKit-experiments/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            return Image.open(io.BytesIO(data)).convert("RGB")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
            if attempt == retries - 1:
                raise
            print(f"    [retry {attempt+1}] {e}", file=sys.stderr)
            time.sleep(2.0 * (attempt + 1))


def _save(img: Image.Image, path: Path) -> dict:
    """保持原始分辨率存 JPEG (高清要求, 不缩放), 返回 sha256 与尺寸."""
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "JPEG", quality=95)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"sha256": sha, "width": img.size[0], "height": img.size[1]}


def _object_ok(obj: dict) -> str | None:
    """返回可用的图像 URL (仅原图, 高清要求不接受 web-small 回退)."""
    if not obj.get("isPublicDomain"):
        return None
    return obj.get("primaryImage") or None


def _passes_shape(img: Image.Image) -> bool:
    w, h = img.size
    return (min(w, h) >= MIN_DIM and max(w, h) >= MIN_LONG_EDGE
            and (max(w, h) / min(w, h)) <= MAX_ASPECT)


def _load_used_ids(root: Path) -> set:
    """train_images/ 与 test_images/ 已用 objectID: 保证三集互斥."""
    used: set = set()
    for sub in ("train_images", "test_images"):
        mf = root / sub / "manifest.json"
        if mf.exists():
            used |= {
                e["objectID"] for e in json.loads(
                    mf.read_text(encoding="utf-8")).get("entries", [])}
    return used


def collect(out_dir: Path, count: int) -> None:
    root = out_dir.parent
    used_ids = _load_used_ids(root)
    rng = random.Random(SEED)

    # 增量补采: 已有条目计入配额
    entries: list[dict] = []
    old_manifest = out_dir / "manifest.json"
    if old_manifest.exists():
        entries = json.loads(
            old_manifest.read_text(encoding="utf-8")).get("entries", [])
        used_ids |= {e["objectID"] for e in entries}
    n_got = len(entries)
    if n_got >= count:
        print(f"already have {n_got} >= {count}, nothing to do")
        return

    for query in STYLE_QUERIES:
        if n_got >= count:
            break
        print(f"searching: {query!r} ...")
        try:
            # v1.1 (2026-10 起替代 v1): Elastic 后端, offset/limit 分页,
            # 单页上限 100. 取前两页共 200 个候选再洗牌.
            search = _get_json(
                f"{API}/search?hasImages=true&isPublicDomain=true&title=true"
                f"&limit=100&offset=0&q={urllib.request.quote(query)}")
        except Exception as e:
            print(f"  search failed: {e}", file=sys.stderr)
            continue
        ids = list(search.get("objectIDs") or [])
        rng.shuffle(ids)  # 洗牌避免同一类文物扎堆, 种子固定保证可复现
        print(f"  {len(ids)} candidates (excluded {len(used_ids)} used ids)")
        for oid in ids:
            if n_got >= count:
                break
            if oid in used_ids:
                continue  # 三集互斥: 排除 train/test/style 已用作品
            time.sleep(0.12)  # 对公开 API 保持礼貌限速
            try:
                obj = _get_json(f"{OBJECT_API}/objects/{oid}")
            except Exception:
                continue
            url = _object_ok(obj)
            if not url:
                continue
            try:
                img = _download_image(url, timeout=120)
            except Exception as e:
                print(f"    [skip {oid}] download: {e}", file=sys.stderr)
                continue
            if not _passes_shape(img):
                continue
            n_got += 1
            fname = f"style_{n_got:02d}.jpg"
            info = _save(img, out_dir / fname)
            entry = {
                "file": fname, "objectID": oid,
                "title": obj.get("title", ""),
                "artist": obj.get("artistDisplayName", "") or "Unknown",
                "date": obj.get("objectDate", ""),
                "classification": obj.get("classification", ""),
                "image_url": url,
                "object_url": f"https://www.metmuseum.org/art/collection/search/{oid}",
                **info,
            }
            entries.append(entry)
            print(f"    + {fname}  [{entry['classification'][:30]}] "
                  f"{entry['title'][:50]} ({entry['width']}x{entry['height']})")

    manifest = {
        "source": "The Metropolitan Museum of Art — Open Access API",
        "api": API,
        "license": "CC0 (The Met Open Access Program)",
        "collected": time.strftime("%Y-%m-%d %H:%M:%S"),
        "selection_seed": SEED,
        "note": (f"波点风格参考集: polka dot / dotted 检索, 保存原始分辨率"
                 f"高清原图; 与 train_images/ test_images/ 的 objectID"
                 f"互斥; 共 {len(entries)} 张."),
        "entries": entries,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"\nDone: {len(entries)} images -> {out_dir}")
    print(f"Manifest: {out_dir / 'manifest.json'}")


def main() -> None:
    p = argparse.ArgumentParser(
        description="Collect CC0 high-res polka-dot style images from The Met")
    p.add_argument("--count", type=int, default=30, help="采集数量 (默认 30)")
    p.add_argument("--out", type=str, default=None,
                   help="输出目录 (默认 style_images/)")
    args = p.parse_args()

    root = Path(__file__).resolve().parent.parent
    out = Path(args.out) if args.out else root / "style_images"
    collect(out, args.count)


if __name__ == "__main__":
    main()
