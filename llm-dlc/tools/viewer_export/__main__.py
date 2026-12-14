"""Module entrypoint: python3 -m viewer_export ..."""

import sys

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
