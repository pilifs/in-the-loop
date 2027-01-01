"""Share the review types with adapters that import the standalone run_review module."""
from pathlib import Path
import sys

# The exported module is also pinned by saved calls. Leave its bytes and
# flat imports alone, whichever spelling a consumer uses first.
_here = Path(__file__).resolve().parent
_reader = sys.modules.get("run_review")
if _reader is not None and Path(_reader.__file__).resolve() == _here / "run_review.py":
    run_review = _reader
    sys.modules[__name__ + ".run_review"] = run_review
else:
    from . import run_review
    sys.modules["run_review"] = run_review

# The standalone reader imports the optional renderer only for browse.
if str(_here) not in sys.path:
    sys.path.append(str(_here))


def __getattr__(name):
    """A flat import can register its qualified name before Python imports this package."""
    if name in ("plugin_review", "review_cases", "run_html") and (module := sys.modules.get(f"{__name__}.{name}")):
        return module
    raise AttributeError(name)
