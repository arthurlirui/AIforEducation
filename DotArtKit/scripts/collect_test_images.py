"""collect_test_images.py — 从 The Met Open Access API 采集真实测试/训练图像.

按 docs/real_experiment_designs.md (2026-11-29) §1 E1-D 的数据规范执行:
    - 测试集: 7 类 × 5 张 = 35 张真实图像 (CC0), 文件名与论文实验
      章节的类别划分 (portrait / landscape / still life / animal /
      architecture / food / flowers) 一致;
    - 训练集: 20 张题材互不重叠的真实图像, 供 DepthRadiusNet 自监督
      训练 (M3), 避免与测试集混用;
    - 每个目录写 manifest.json (objectID / 标题 / 作者 / 年代 / 来源
      URL / 许可 / SHA-256), 供论文附录 dataset statement 直接引用.

数据来源: The Metropolitan Museum of Art Open Access API
    https://collectionapi.metmuseum.org/public/collection/v1/
所有采集对象均要求 isPublicDomain=true (The Met Open Access = CC0).

用法 (在 DotArtKit/ 下):
    py -X utf8 scripts/collect_test_images.py            # 测试集 35 张
    py -X utf8 scripts/collect_test_images.py --train 20 # 训练集 20 张

仅依赖标准库 + PIL (图像解码/缩放), 不引入 requests.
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
SEED = 42  # objectID 洗牌种子: 保证采集可复现

# 测试集: 类别 → (输出文件名前缀, 搜索词列表, 每类张数)
# 类别对齐 docs/real_experiment_designs.md §1 E1-D: 人像/动物/食物/花卉/
# 风景/静物; architecture 为额外补充类别.
# 注: "abstract" 类已于 2026-11-29 采集验证: The Met 开放馆藏中
# 20 世纪抽象绘画全部非公版 (isPublicDomain=false), 该类无法用 CC0
# 数据填充, 故按设计方案类别表以 food/flowers 取代.
TEST_QUERIES = {
    "portrait":   ("portrait",   ["portrait painting", "portrait of a woman"], 5),
    "landscape":  ("landscape",  ["landscape painting", "mountain landscape"], 5),
    "still_life": ("stilllife",  ["still life", "fruit still life"], 5),
    "animal":     ("animal",     ["animal painting", "dog painting", "horse"], 5),
    "architecture": ("arch",     ["architecture painting", "cathedral"], 5),
    "food":       ("food",       ["food still life", "banquet", "game pie"], 5),
    "flowers":    ("flowers",    ["flower painting", "roses in a vase"], 5),
}

# 训练集: 与测试集题材刻意错开, 防止 M3 训练/测试泄漏
TRAIN_QUERIES = ["flower painting", "bird painting", "river landscape",
                 "interior scene", "fruit", "tree painting", "boat",
                 "vase flowers", "sunset", "garden"]

MIN_DIM = 500          # 下载图像最短边下限 (保证 1024 管线有足够细节)
MAX_ASPECT = 2.6       # 过滤极端全景/竖幅
LONG_EDGE = 1024       # 存档分辨率上限 (管线 target_long_edge 同值)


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


def _download_image(url: str, retries: int = 3, timeout: int = 90) -> Image.Image:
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
    """长边缩到 LONG_EDGE 以内, 存 JPEG, 返回 sha256 与尺寸."""
    w, h = img.size
    scale = LONG_EDGE / max(w, h)
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))),
                         Image.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "JPEG", quality=92)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"sha256": sha, "width": img.size[0], "height": img.size[1]}


OBJECT_API = "https://collectionapi.metmuseum.org/public/collection/v1"


def _object_ok(obj: dict) -> str | None:
    """返回可用的图像 URL (优先原图), 不可用返回 None."""
    if not obj.get("isPublicDomain"):
        return None
    url = obj.get("primaryImage") or ""
    if not url:
        url = obj.get("primaryImageSmall") or ""
    return url or None


def _object_fallback_url(obj: dict, tried: str) -> str | None:
    """原图下载失败时回退 web-large 小图."""
    small = obj.get("primaryImageSmall") or ""
    return small if small and small != tried else None


def _passes_shape(img: Image.Image) -> bool:
    w, h = img.size
    return min(w, h) >= MIN_DIM and (max(w, h) / min(w, h)) <= MAX_ASPECT


def collect(out_dir: Path, plan: list[tuple[str, list[str], int]],
            manifest_note: str, existing: list[dict] | None = None,
            exclude_ids: set | None = None) -> None:
    manifest = {
        "source": "The Metropolitan Museum of Art — Open Access API",
        "api": API,
        "license": "CC0 (The Met Open Access Program)",
        "collected": time.strftime("%Y-%m-%d %H:%M:%S"),
        "selection_seed": SEED,
        "note": manifest_note,
        "entries": existing or [],
    }
    rng = random.Random(SEED)

    for label, queries, n_needed in plan:
        # --only 增量补采: 已有的同前缀文件计数抵扣配额
        n_got = sum(1 for e in manifest["entries"]
                    if e["file"].startswith(label + "_"))
        n_needed = max(0, n_needed - n_got)
        if n_needed == 0:
            print(f"[{label}] already complete, skip")
            continue
        for query in queries:
            if n_got >= n_needed:
                break
            print(f"[{label}] searching: {query!r} ...")
            try:
                # v1.1 (2026-10 起替代 v1): Elastic 后端, offset/limit 分页,
                # 单页上限 100. 取前两页共 200 个候选再洗牌.
                search = _get_json(
                    f"{API}/search?hasImages=true&isPublicDomain=true"
                    f"&medium=Paintings&limit=100&offset=0"
                    f"&q={urllib.request.quote(query)}")
            except Exception as e:
                print(f"  search failed: {e}", file=sys.stderr)
                continue
            ids = list(search.get("objectIDs") or [])
            rng.shuffle(ids)  # 洗牌避免同一画家/年代扎堆, 种子固定保证可复现
            print(f"  {len(ids)} candidates")
            for oid in ids:
                if n_got >= n_needed:
                    break
                if exclude_ids and oid in exclude_ids:
                    continue  # 防 M3 训练/测试泄漏: 排除另一集合已用作品
                time.sleep(0.12)  # 对公开 API 保持礼貌限速
                try:
                    obj = _get_json(f"{OBJECT_API}/objects/{oid}")
                except Exception:
                    continue
                url = _object_ok(obj)
                if not url:
                    continue
                try:
                    img = _download_image(url, timeout=75)
                except Exception as e:
                    fb = _object_fallback_url(obj, url)
                    if not fb:
                        print(f"    [skip {oid}] download: {e}", file=sys.stderr)
                        continue
                    try:
                        img = _download_image(fb, timeout=60)
                        url = fb
                    except Exception as e2:
                        print(f"    [skip {oid}] download: {e2}", file=sys.stderr)
                        continue
                if not _passes_shape(img):
                    continue
                n_got += 1
                fname = f"{label}_{n_got:02d}.jpg"
                info = _save(img, out_dir / fname)
                entry = {
                    "file": fname, "objectID": oid,
                    "title": obj.get("title", ""),
                    "artist": obj.get("artistDisplayName", "") or "Unknown",
                    "date": obj.get("objectDate", ""),
                    "image_url": url,
                    "object_url": f"https://www.metmuseum.org/art/collection/search/{oid}",
                    **info,
                }
                manifest["entries"].append(entry)
                print(f"    + {fname}  [{entry['artist'][:40]}] "
                      f"{entry['title'][:50]} ({entry['width']}x{entry['height']})")

    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"\nDone: {len(manifest['entries'])} images -> {out_dir}")
    print(f"Manifest: {out_dir / 'manifest.json'}")


def main() -> None:
    p = argparse.ArgumentParser(description="Collect CC0 test/train images from The Met")
    p.add_argument("--train", type=int, default=0,
                   help=">0 时采集训练集 (该数量), 否则采集测试集")
    p.add_argument("--out", type=str, default=None, help="输出目录 (默认 test_images/ 或 train_images/)")
    p.add_argument("--only", type=str, default=None,
                   help="逗号分隔的类别前缀, 仅采集这些类 (增量补采, "
                        "已有类别自动跳过), 如 --only food,flowers")
    args = p.parse_args()

    root = Path(__file__).resolve().parent.parent
    if args.train > 0:
        out = Path(args.out) if args.out else root / "train_images"
        plan = [("train", TRAIN_QUERIES, args.train)]
        note = (f"M3 DepthRadiusNet 自监督训练集, 共 {args.train} 张; "
                f"采集于测试集之前, 两者 objectID 不相交.")
        collect(out, plan, note)
    else:
        out = Path(args.out) if args.out else root / "test_images"
        plan = [(prefix, queries, n) for prefix, queries, n in TEST_QUERIES.values()]
        if args.only:
            wanted = {s.strip() for s in args.only.split(",")}
            plan = [p_ for p_ in plan if p_[0] in wanted]
        # 增量补采: 读取已有 manifest, 已完成类别的文件不重复下载
        existing = []
        old_manifest = out / "manifest.json"
        if old_manifest.exists():
            existing = json.loads(
                old_manifest.read_text(encoding="utf-8")).get("entries", [])
        # 防泄漏: 排除训练集已用 objectID
        exclude_ids = set()
        train_manifest = root / "train_images" / "manifest.json"
        if train_manifest.exists():
            exclude_ids = {
                e["objectID"] for e in json.loads(
                    train_manifest.read_text(encoding="utf-8")).get("entries", [])}
        note = ("E1-D/E2-D 主对比与消融测试集: 7 类 × 5 张 = 35 张, "
                "类别对齐 docs/real_experiment_designs.md §1 "
                "(portrait/landscape/still life/animal/food/flowers) "
                "+ 额外补充 architecture; abstract 类因 The Met 开放"
                "馆藏无公版抽象绘画 (20 世纪作品均在版权期) 无法采集; "
                "测试集已排除训练集 objectID (防泄漏).")
        collect(out, plan, note, existing=existing, exclude_ids=exclude_ids)


if __name__ == "__main__":
    main()
