"""Reopen the prepared original ThreeTen archives, recording their member digests."""
import hashlib
import json
import os
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[3]
archive = json.loads((ROOT / "verification/organic-composition/threeten/all-long-remainder.json").read_bytes())
observed = {}
for label, side in (("parent", "old"), ("fix", "new")):
    path = Path.home() / f".cache/in-the-loop/organic-composition-ff/artifacts/A-threetenbp-{label}.jar"
    with zipfile.ZipFile(path) as jar:
        member = jar.read("org/threeten/bp/jdk8/Jdk8Methods.class")
    row = {"jar": hashlib.sha256(path.read_bytes()).hexdigest(), "class": hashlib.sha256(member).hexdigest()}
    if any(archive["sides"][side][k] != v for k, v in row.items()):
        raise ValueError(f"{label}: recover the original JAR and helper at the registered digests")
    observed[label] = row
(Path(os.environ["ITL_READINESS_OUT"]) / "helpers.json").write_text(json.dumps(observed, indent=2) + "\n")
