"""测试路径设置: 把 AlgoHub 根与 probe/ 加入 sys.path."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "probe"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
