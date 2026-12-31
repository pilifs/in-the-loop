#!/usr/bin/env python3
"""The command that runs and renders the examples. Its code is in example_build.py beside it.

Jobs, records and saved experiments name this path, so it stays. New code imports example_build. At the root the name `build`
belongs to the folder build/ (restructure.md#folder-map). A process with this folder first on its path finds this file instead,
so imported as `build` it becomes that package, and runs its __init__.py if it has one. Older code that imports `build` still
finds the names of example_build, and what it patches there counts.
"""
import importlib.util
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:    # a running job runner loads this file by its path
    sys.path.insert(0, str(HERE))

import example_build  # noqa: E402

if __name__ == "__main__":
    sys.exit(example_build.main(sys.argv[1:]))

OURS = frozenset(name for name in vars(example_build) if not name.startswith("__"))


def __getattr__(name):    # for a program that loads this file by its path and keeps the module it made
    return getattr(example_build, name)


class Package(types.ModuleType):
    """The package build. Its own names come first. A name that only example_build has is read, set and removed there, or a patch
    would miss the code that reads it."""

    def _shared(self, name):
        return name in OURS and name not in vars(self)

    def __getattr__(self, name):    # asked only for what the package doesn't have
        if name in OURS:
            return getattr(example_build, name)
        raise AttributeError(f"module 'build' has no attribute {name!r}")

    def __setattr__(self, name, value):
        setattr(example_build, name, value) if self._shared(name) else super().__setattr__(name, value)

    def __delattr__(self, name):
        delattr(example_build, name) if self._shared(name) else super().__delattr__(name)


if __name__ == "build":
    folder = HERE.parents[1] / "build"
    spec = importlib.util.spec_from_file_location("build", folder / "__init__.py", submodule_search_locations=[str(folder)])
    package = importlib.util.module_from_spec(spec)
    package.__class__ = Package
    sys.modules["build"] = package
    if (folder / "__init__.py").is_file():
        spec.loader.exec_module(package)
