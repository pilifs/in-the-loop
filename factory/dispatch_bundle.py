"""Bundle the Pairs reader and its small dependency set for an isolated Python interpreter."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "engine/python/itl_work", "factory/run", "factory/base/pairing", "factory/base/person",
    "factory/base/problem", "factory/base/refs", "factory/rules/pair_dispatch", "factory/commands/dispatch",
    "factory/services/dispatch_delivery", "factory/services/dispatch_files", "factory/services/dispatch_lab",
    "factory/services/dispatch_routes", "factory/services/dispatch_signing", "factory/services/dispatch_terminal",
    "factory/services/pair_dispatch", "factory/services/dispatch_clients", "factory/services/dispatch_installation",
)
PACKAGES = ("engine", "engine/python", "factory/base", "factory/commands", "factory/rules", "factory/services")
ENTRY = b"""from factory.services.dispatch_entry import main
raise SystemExit(main())
"""


def build(path):
    """Include no working directory, client settings, journal or key in the executable."""
    path = Path(path)
    with path.open("xb") as output:
        output.write(b"#!/usr/bin/python3 -ISB\n")
        with zipfile.ZipFile(output, "w") as archive:
            # Deterministic members, including package markers. Do not import other Factory commands.
            def put(name, data):
                archive.writestr(zipfile.ZipInfo(name + ".py"), data)
            put("__main__", ENTRY)
            put("factory/__init__", b"from pathlib import Path\nROOT = Path(__file__).parents[1]\n")
            for package in PACKAGES:
                put(package + "/__init__", b"")
            for module in (*MODULES, "factory/services/dispatch_entry"):
                put(module, (ROOT / (module + ".py")).read_bytes())
    path.chmod(0o700)
