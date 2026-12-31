#!/usr/bin/env python3
"""The command that runs and renders the examples. Its code is in example_build.py beside it.

Jobs, records and saved experiments name this path, so it stays. New code imports example_build. Older code that imports
`build` gets that same module, so what it patches there counts. At the root the name belongs to the folder build/
(restructure.md#folder-map). A process with this folder on its path finds this file first, so it answers for that folder too.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:    # a running job runner loads this file by its path
    sys.path.insert(0, str(HERE))

import example_build  # noqa: E402

if __name__ == "__main__":
    sys.exit(example_build.main(sys.argv[1:]))

example_build.__path__ = [str(HERE.parents[1] / "build")]
sys.modules[__name__] = example_build


def __getattr__(name):    # for a program that loads this file by its path and keeps the module it made
    return getattr(example_build, name)
