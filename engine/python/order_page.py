"""Moved to core/engine/python/order_page.py. This file keeps the old name working."""
from pathlib import Path
import sys

if (root := str(Path(__file__).resolve().parents[2])) not in sys.path:
    sys.path.append(root)
from core.engine.python import order_page

sys.modules[__name__] = order_page
