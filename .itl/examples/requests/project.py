"""Read the public npm lock as declarations only. No installation or version resolution."""
from pathlib import Path
import sys

SOURCE = "llm-dlc/infra/cdn/package-lock.json"
PIN = "73537b6b6f52108c0ba95d9bf580e5777e0d038d96e4e1cc0caf3fdaf26b9c26"


def project(raw):
    from itl_inference import decode, pin, require
    from itl_support import Projection

    require(pin(raw) == PIN, "npm lock changed")
    lock = decode(raw)
    require(lock["lockfileVersion"] == 3, "expected lockfile v3")
    p = Projection()
    plans = {}
    for path, package in lock["packages"].items():
        origin = path or "<root>"
        for table in ("dependencies", "optionalDependencies", "peerDependencies", "devDependencies"):
            for name, value in package.get(table, {}).items():
                require(isinstance(value, str) and value, "missing request text")
                groups = plans.setdefault(name, {"regular-optional": [], "declared": []})
                pointer = "/".join(k.replace("~", "~0").replace("/", "~1") for k in (path, table, name))
                key = p.evidence(f"request/{origin}/{table}/{name}", f"{SOURCE}#/packages/{pointer}",
                                 value, origin=origin)
                groups["declared"].append(key)
                if table in ("dependencies", "optionalDependencies"):
                    groups["regular-optional"].append(key)
    for name, groups in plans.items():
        excluded = {group: "no request in this group" for group, keys in groups.items() if not keys}
        p.case(name, SOURCE + "#/packages", groups, excluded=excluded)
    return p.ledger


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    ledger = project(Path(SOURCE).read_bytes())
    with Path(sys.argv[2]).open("xb") as output:
        ledger.write(output)
    print(len(ledger), ledger.revision)
