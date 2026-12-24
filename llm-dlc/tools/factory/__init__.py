"""Lets a tool in this folder import `factory`, the package in the root folder of its own checkout."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
__path__ = [str(ROOT / "factory")]
