"""Moved to build/landing/service/watcher_runner_fixture.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    runpy.run_module("build.landing.service.watcher_runner_fixture", run_name="__main__", alter_sys=True)
    sys.exit()

from build.landing.service import watcher_runner_fixture

sys.modules[__name__] = watcher_runner_fixture
