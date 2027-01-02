"""python3 llm-dlc/tools/viewer_snapshot COMMAND --out DIRECTORY"""
from pathlib import Path
import sys

if not __package__:  # A directory started by its path has no package context.
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from build.publication.viewer.viewer_snapshot.snapshot_command import main

if __name__ == "__main__":
    raise SystemExit(main())

# Link the two import names only after import. Preloading __main__ in the package breaks -m.
sys.modules.setdefault("viewer_snapshot.__main__", sys.modules[__name__])
sys.modules.setdefault("build.publication.viewer.viewer_snapshot.__main__", sys.modules[__name__])
