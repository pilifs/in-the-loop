"""Keep the resolved runtime in order and attest each original project artifact."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    case, side, revision, tree, output, order = sys.argv[1:]
    tree, output = Path(tree), Path(output)
    dest = output / ("runtime-" + side) / "jars"
    dest.mkdir(parents=True, exist_ok=True)
    if case == "guava-8919":
        paths = [next(j for j in (tree / module / "target").glob(module + "-*.jar")
                      if j.name.endswith("HEAD-jre-SNAPSHOT.jar")) for module in ("guava-testlib", "guava")]
    else:
        paths = [Path(s) for s in json.loads(Path(order).read_text())]
    jars, dependencies, names = [], [], {}
    for path in paths:
        if path.suffix != ".jar" or not path.is_file():
            raise ValueError("expected a resolved runtime archive at " + str(path))
        checksum = sha(path.read_bytes())
        if path.name in names:
            if checksum != names[path.name]:
                raise ValueError("two different archives named " + path.name)
            continue
        names[path.name] = checksum
        shutil.copyfile(path, dest / path.name)
        row = {"name": path.name, "sha256": checksum, "bytes": path.stat().st_size, "changedClasses": {}}
        (jars if path.is_relative_to(tree) else dependencies).append(row)
    sources = {}
    if case == "kafka-24444":
        file = "tools/src/test/java/org/apache/kafka/tools/LeaderElectionCommandTest.java"
        payload = (tree / file).read_bytes()
        archive = dest / "election-test-resource.jar"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr(zipfile.ZipInfo(file), payload)
        checksum = sha(archive.read_bytes())
        names[archive.name] = checksum
        jars.append({"name": archive.name, "sha256": checksum, "bytes": archive.stat().st_size, "changedClasses": {}})
        sources[file] = sha(payload)
    (output / ("artifacts-" + side + ".json")).write_text(json.dumps({
        "case": case, "step": side, "revision": revision, "jars": jars, "dependencies": dependencies,
        "classpath": list(names), "gitResources": sources}, indent=2) + "\n")


if __name__ == "__main__":
    main()
