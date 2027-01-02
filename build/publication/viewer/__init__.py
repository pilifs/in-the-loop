"""Viewer export and snapshot readers. Older dependencies still use the flat tools directory."""
from pathlib import Path
import sys

_tools = str(Path(__file__).resolve().parents[3] / "llm-dlc/tools")
if _tools not in sys.path:
    sys.path.append(_tools)
