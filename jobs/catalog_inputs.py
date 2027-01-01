"""Moved to projects/java-proof-workflow/workloads/catalog_inputs.py. This file keeps the old name working."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

new = Path(__file__).resolve().parents[1] / "projects/java-proof-workflow/workloads/catalog_inputs.py"
if __name__ == "__main__":
    import runpy
    runpy.run_path(str(new), run_name="__main__")
else:
    spec = spec_from_file_location(__name__, new)
    sys.modules[__name__] = module = module_from_spec(spec)
    spec.loader.exec_module(module)
