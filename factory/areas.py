"""Where the code behind the commands lies today. A command loads a module when it runs, so asking for help loads none of
them. Once the files have moved into folders of their own, only this page changes."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("jobs", "llm-dlc/tools", "verification", "lib/tools")


def load(module: str):
    for folder in FOLDERS:
        if (path := str(ROOT / folder)) not in sys.path:
            sys.path.append(path)
    return importlib.import_module(module)
