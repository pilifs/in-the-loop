"""Moved to build/orchestration/pairs/watcher_collector_fixture.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.orchestration.pairs.watcher_collector_fixture", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.pairs import watcher_collector_fixture

sys.modules[__name__] = watcher_collector_fixture
