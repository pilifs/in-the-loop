"""Moved to projects/pelican-swarm-benchmark/runs/pelican_runs.py. This file keeps the old name working."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "loops"))
spec = spec_from_file_location(__name__, root / "projects/pelican-swarm-benchmark/runs/pelican_runs.py")
module = module_from_spec(spec)
sys.modules[__name__] = module
spec.loader.exec_module(module)
