"""Build a public-observation packet and changed-method inventory on an original, ordered classpath."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from targets import blind_prediction, entry_discovery, runtime_jdk


def assemble(destination, pair, jdk, mirror, ordered):
    destination.mkdir(parents=True, exist_ok=True)
    revisions = {"old": pair["before"], "new": pair["after"]}
    index, views = entry_discovery.Index(), {}
    feature = int(runtime_jdk.feature(runtime_jdk.release(jdk)["JAVA_VERSION"]))
    packet = {"url": pair["url"], "title": pair["title"], "arm": "cold", "jdk": str(jdk),
              "jdkReleaseSha256": hashlib.sha256((jdk / "release").read_bytes()).hexdigest(),
              "productionDiff": "production.diff", "productionSources": []}
    for side, revision in revisions.items():
        rows, paths, hashes = [], [], []
        for position, (path, expected) in enumerate(ordered[side]):
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"{side} original artifact {position} differs from the setup-bound classpath")
            name = f"artifacts/{side}/{position}/{path.name}"
            dest = destination / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
            rows.append({"file": name, "sha256": expected, "deploymentPath": name})
            paths.append(dest)
            hashes.append(expected)
        if not rows:
            raise ValueError(f"missing original {side} classpath")
        packet[side] = {"revision": revision, "ordered": True, "layoutKnown": True, "classpath": rows}
        views[side] = index.view(paths, hashes, feature)
    cmd = ["git", "-C", mirror]
    names = subprocess.check_output([*cmd, "diff", "--name-only", "-z", *revisions.values(), "--",
                                     ":(glob)**/src/main/java/**/*.java", ":(glob)src/main/java/**/*.java"])
    names = [name.decode() for name in names.split(b"\0") if name]
    changes = subprocess.check_output([*cmd, "diff", "--no-ext-diff", "--no-textconv", *revisions.values(), "--", *names]) if names else b""
    (destination / "production.diff").write_bytes(changes)
    for name in names:
        for side, revision in revisions.items():
            read = subprocess.run([*cmd, "cat-file", "blob", f"{revision}:{name}"], capture_output=True)
            if read.returncode:
                continue
            local = Path("source", side, name)
            (destination / local).parent.mkdir(parents=True, exist_ok=True)
            (destination / local).write_bytes(read.stdout)
            packet["productionSources"].append({"side": side, "file": str(local),
                                                "visibleSha256": hashlib.sha256(read.stdout).hexdigest()})
    (destination / "packet.json").write_text(json.dumps(packet, indent=2) + "\n")
    groups, methods, class_only = entry_discovery.changes(views["old"], views["new"])
    entries = sorted(item["entry"] for group in groups for item in group["selectors"])
    unreadable = {s: v.unreadable for s, v in views.items() if v.unreadable}
    inventory = {"changedMethods": entries, "denominator": None if unreadable or class_only else len(methods),
                 "classLevelCandidates": sorted(class_only), "unreadable": unreadable,
                 "scope": "effective original class definitions on both registered classpaths"}
    return packet, inventory
