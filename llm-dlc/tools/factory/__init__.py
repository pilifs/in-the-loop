"""Lets a tool in this folder import `factory`, the package in the root folder of its own checkout."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
__path__ = [str(ROOT / "factory")]
# A forward in this package can import a sibling package from the same checkout.
if sys.path[:1] != [str(ROOT)]:
    sys.path.insert(0, str(ROOT))
