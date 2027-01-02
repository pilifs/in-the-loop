"""Moved to build/publication/sessions/session_occurrence_fixture.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    runpy.run_module("build.publication.sessions.session_occurrence_fixture", run_name="__main__", alter_sys=True)
    sys.exit()

from build.publication.sessions import session_occurrence_fixture

sys.modules[__name__] = session_occurrence_fixture
