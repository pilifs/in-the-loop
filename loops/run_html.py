"""Moved to projects/run_html.py. This file keeps the old name working."""
from importlib import import_module
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
sys.modules[__name__] = import_module("projects.run_html")
