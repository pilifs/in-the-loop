"""Compatibility entry for projects/review_cases.py."""
from importlib import import_module
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
sys.modules[__name__] = import_module("projects.review_cases")
