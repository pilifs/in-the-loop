"""Bind each already built Guava archive to the separately pinned observation runtime."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

case = "guava-8921"
side = sys.argv[1]
request = json.loads(Path(__file__).with_name("request.json").read_bytes())
row = request["cases"][0]
task = row["tasks"][0]["describes"]
jdk = Path(request["tools"][0]["path"]).expanduser()
version = subprocess.check_output([jdk / "bin/java", "-version"], stderr=subprocess.STDOUT, text=True)
if "Temurin-17.0.10+7" not in version:
    raise ValueError("wrong observation runtime")
manifest = Path(task["originalInventories"][side]).expanduser()
src = json.loads(manifest.read_bytes())
if src["case"] != case or src["revision"] != row["revisions"][side] or src["step"] != side:
    raise ValueError("upstream inventory belongs to a different revision")
out = Path(os.environ["ITL_READINESS_OUT"])
dest = out / "artifacts" / side
dest.mkdir(parents=True, exist_ok=True)
for item in src["jars"]:
    p = manifest.parent / "artifacts" / side / item["name"]
    if hashlib.sha256(p.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError("upstream artifact differs from its sealed inventory")
    shutil.copyfile(p, dest / p.name)
(out / manifest.name).write_bytes(manifest.read_bytes())
