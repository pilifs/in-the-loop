"""Module entrypoint: python3 -m viewer_export ..."""

import sys

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

# Link the two import names only after import. Preloading __main__ in the package breaks -m.
sys.modules.setdefault("viewer_export.__main__", sys.modules[__name__])
sys.modules.setdefault("build.publication.viewer.viewer_export.__main__", sys.modules[__name__])
