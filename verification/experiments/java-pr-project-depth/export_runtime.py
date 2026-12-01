"""Retain the build tool's ordered runtime while the original reactor still exists."""
import hashlib
import json
from pathlib import Path
import shutil
import sys


def runtime(module, tool, orders):
    if tool == "gradle":
        return [Path(p) for p in json.loads((orders / (module + ".json")).read_bytes())]
    target = Path(module) / "target"
    products = [p for p in sorted(target.glob("*.jar")) if not p.name.startswith("original-")
                and not p.name.endswith(("-tests.jar", "-sources.jar", "-javadoc.jar", "-test-fixtures.jar"))]
    if len(products) != 1:
        raise ValueError(f"expected one production JAR in {target}, found {products}")
    return products + [Path(p) for p in (target / "itl-runtime-classpath.txt").read_text().strip().split(":") if p]


def main():
    tool, modules, case, side, revision, folder, order_folder = sys.argv[1:]
    out = Path(folder)
    dest = out / ("runtime-" + side) / "jars"
    dest.mkdir(parents=True, exist_ok=True)
    paths = [runtime(module, tool, Path(order_folder)) for module in modules.split(",")]
    rows = {}
    for jar in [p[0] for p in paths] + [jar for p in paths for jar in p[1:]]:
        if not jar.is_file() or jar.suffix != ".jar":
            raise ValueError(f"missing runtime JAR {jar}")
        data = jar.read_bytes()
        row = {"name": jar.name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        if jar.name in rows:
            if rows[jar.name] != row:
                raise ValueError(f"ambiguous runtime JAR {jar.name}")
            continue
        shutil.copyfile(jar, dest / jar.name)
        rows[jar.name] = row
    (out / f"artifacts-{side}.json").write_text(json.dumps({
        "case": case, "revision": revision, "step": side, "jars": list(rows.values())}, indent=2) + "\n")


if __name__ == "__main__":
    main()
