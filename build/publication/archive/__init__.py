"""Archive and trace tools. The standalone uploader also runs from a copy of just its two files."""
from pathlib import Path
import sys

_tools = str(Path(__file__).resolve().parents[3] / "llm-dlc/tools")
if _tools not in sys.path:
    sys.path.append(_tools)
