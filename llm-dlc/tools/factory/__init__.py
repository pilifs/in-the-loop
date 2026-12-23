"""Lets a tool in this folder import `factory`, the package in the root folder of its own checkout."""
from pathlib import Path

__path__ = [str(Path(__file__).resolve().parents[3] / "factory")]
