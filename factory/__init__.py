"""The code behind the commands, one folder for each area (README.md)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Much of it still uses tools in these folders by their bare names. They come last, so no name of theirs hides another.
for folder in ("jobs", "llm-dlc/tools", "verification", "lib/tools"):
    if (path := str(ROOT / folder)) not in sys.path:
        sys.path.append(path)
