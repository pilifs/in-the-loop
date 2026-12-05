"""Recover this study's exact two-sided deployments from neutral readiness inventories."""
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import classpath

STORE = Path(os.environ.get("ITL_READINESS_STORE", "/home/filip/.cache/in-the-loop/readiness"))
INPUTS = json.loads((HERE / "inputs.json").read_bytes())


def sha(path):
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def checked(candidates, expected, description):
    for p in candidates:
        if p.is_file() and sha(p) == expected:
            return p
    raise ValueError(f"recover {description} with SHA-256 {expected}")


def source_output(receipt, name):
    entry = next((e for e in receipt["offline"]["outputs"] if e["path"] == name), None)
    if not entry:
        raise ValueError(f"receipt {receipt['key']} does not attest {name}")
    choices = sorted((STORE / "work").glob(receipt["key"][:16] + "-*/out-*/" + name))
    return json.loads(checked(choices, entry["sha256"], name).read_bytes())


def stock_jdk(pin):
    lock = json.loads((ROOT / pin["lock"]).read_bytes())
    setup = json.loads((ROOT / pin["setup"]).read_bytes())
    task = next((r for r in setup["ready"] if r["key"] == pin["receipt"]), {})
    key = task.get("template", {}).get("fix", {}).get("buildOn") or "jdk-21.0.13-9-LTS"
    tool = next(r for r in lock["entries"] if r["id"] == "tool:" + key)
    home = Path(tool["path"]).expanduser()
    return home, {"id": key, "lockTree": tool["tree"]["sha256"], "release": sha(home / "release")}


def original_archives(key, side, position, modules, auxiliary=None):
    pin = INPUTS[position - 1]
    receipt = classpath.receipt_at(key)
    inv = source_output(receipt, f"artifacts-{side}.json")
    revision = pin["parent" if side == "parent" else "merge"]
    if inv["revision"] != revision:
        raise ValueError("artifact inventory and registered Git revision differ")
    if position == 12:
        record = source_output(receipt, f"consumer-{side}-baseline.json")
        rows = []
        for i, item in enumerate(record["entries"]):
            own = i == 0
            rows.append({"kind": "own" if own else "repository", "file": f"{side}/" + item["file"] if own else "dependencies/" + item["file"],
                         "sha256": item["sha256"], "bundle": item["path"].replace("$M2/", "m2/")})
    else:
        rows = classpath.written(receipt, modules, sides=[side])["sides"][side]
    if position == 10:
        config_key = next(r["key"] for r in json.loads((ROOT / pin["setup"]).read_bytes())["ready"]
                          if r["task"] == "micrometer-configurations")
        config = classpath.receipt_at(config_key)
        info = source_output(config, f"configurations-{side}.json")
        if info["revision"] != revision or not info["exporterClosure"]["resolved"]:
            raise ValueError("the registered Prometheus deployment did not resolve on this revision")
        exporter = info["exporterClosure"]["entries"]
        # Keep the registered downstream 1.16.0 exporter stack first. Remove older copies
        # of the same module to prevent class-path order from silently moving this deployment.
        names = {e["id"].rsplit(":", 1)[0] for e in exporter}
        rows = ([row for row in rows if row["kind"] in ("own", "sibling")] +
                [{"kind": "repository", "file": "dependencies/" + e["file"], "sha256": e["sha256"],
                  "bundle": "m2/" + e["m2"], "key": config_key} for e in exporter] +
                [row for row in rows if row["kind"] not in ("own", "sibling")
                 and row.get("coordinates", "").rsplit(":", 1)[0] not in names])
    paths, manifest = [], []
    for row in rows:
        k = row.get("key", key)
        name = Path(row["file"]).name
        if row["kind"] in ("own", "sibling"):
            choices = sorted((STORE / "work").glob(k[:16] + "-*/out-*/artifacts/" + row["file"]))
            choices += [STORE / "produced" / row["sha256"], STORE / "pool" / row["sha256"]]
        else:
            choices = []
        if row.get("bundle"):
            choices += [STORE / "bundles" / k / row["bundle"]]
            choices += sorted((STORE / "work").glob(k[:16] + "-*/view-*/" + row["bundle"]))
        holder=(auxiliary or {}).get(name)
        if holder:
            inventory=source_output(classpath.receipt_at(holder["holder"]), holder["inventory"])
            if not any(j["name"]==name and j["sha256"]==row["sha256"]==holder["sha256"] for j in inventory["jars"]):
                raise ValueError("the supplementary source does not attest the exact registered dependency "+name)
            choices+=sorted((STORE/"work").glob(holder["holder"][:16]+"-*/out-*/artifacts/"+holder["archive"]))
        path = checked(choices, row["sha256"], name)
        if path not in paths:
            paths.append(path)
            manifest.append({"file": name, "sha256": row["sha256"], "receipt": k, "kind": row["kind"],
                             **({"recoveredFrom":holder["holder"]} if holder else {})})
    if not paths:
        raise ValueError("the original deployment has an empty class path")
    return paths, manifest
