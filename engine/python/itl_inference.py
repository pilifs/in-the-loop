"""Moved to core/engine/python/itl_inference.py. This file keeps the old name working."""
from pathlib import Path
import sys

if (root := str(Path(__file__).resolve().parents[2])) not in sys.path:
    sys.path.append(root)
if __name__ == "__main__":
    import runpy
    target = Path(root) / "core/engine/python/itl_inference.py"
    sys.path.insert(0, str(target.parent))
    runpy.run_path(str(target), run_name="__main__")
    sys.exit(0)

from core.engine.python import itl_inference

sys.modules[__name__] = itl_inference
