"""Moved to build/landing/session_parity.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.landing.session_parity", run_name="__main__", alter_sys=True)
    sys.exit()

from build.landing import session_parity

sys.modules[__name__] = session_parity
