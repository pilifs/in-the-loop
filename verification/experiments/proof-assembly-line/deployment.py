"""A readiness task: check the captured classpath and compile a public caller against each original."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

asset, output = Path(sys.argv[1]), Path(os.environ["ITL_READINESS_OUT"])
target = json.loads((asset / "target.json").read_text())
source = {"eclipse-collections": "class Probe { boolean read(org.eclipse.collections.impl.list.mutable.primitive.BooleanArrayList l) { return l.addAllAtIndex(0, new boolean[]{true}); } }",
          "commons-lang": "class Probe { Number read(String s) { return org.apache.commons.lang3.math.NumberUtils.createNumber(s); } }"}
family = "eclipse-collections" if asset.name.startswith("359-") else "commons-lang"
output.mkdir(parents=True, exist_ok=True)
sides = {}
with tempfile.TemporaryDirectory() as tmp:
    temp = Path(tmp)
    for alias, name in target["preparation"]["capturedBuilds"].items():
        side = "parent" if alias == "parent" else "fix"
        manifest = json.loads((asset / name).read_text())
        workspace = temp / side
        workspace.mkdir()
        original = []
        for art in manifest["artifacts"]:
            sha = art["sha256"]
            held = Path(sys.argv[2]) / sha[:2] / sha
            if hashlib.sha256(held.read_bytes()).hexdigest() != sha:
                raise ValueError("original JAR failed its captured digest")
            jar = workspace / Path(art["path"]).name
            shutil.copyfile(held, jar)
            if "CASE_JARS_TO" in os.environ:
                dest = Path(os.environ["CASE_JARS_TO"]) / side / jar.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(jar, dest)
            original.append({"name": jar.name, "sha256": sha, "role": art["role"]})
        probe = workspace / "Probe.java"
        probe.write_text(source[family])
        subprocess.run([sys.argv[3] + "/bin/javac", "-cp", os.pathsep.join(str(workspace / r["name"]) for r in original),
                        str(probe)], check=True)
        if not (workspace / "Probe.class").is_file():
            raise ValueError("the declared caller did not compile")
        sides[side] = {"revision": manifest["recipe"]["commit"], "classpath": original}
(output / "deployment.json").write_text(json.dumps({"sides": sides}, sort_keys=True) + "\n")
