"""Moved to build/publication/sessions/reviewer_fallback_lab.py. This file keeps the old name working."""
import sys

if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.publication.sessions.reviewer_fallback_lab", run_name="__main__", alter_sys=True)
    sys.exit()

from build.publication.sessions import reviewer_fallback_lab

sys.modules[__name__] = reviewer_fallback_lab
