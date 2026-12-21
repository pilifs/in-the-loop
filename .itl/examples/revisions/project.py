"""Read public setup lock metadata from two local Git trees. No repository or signature checks."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
CUTS = {
    "early": ("979da07596655e90f96cd1226045af996e089ca5", "2b2269851bfc0983fe2ae277a0348eef994b409bddf317cfd9f46bdd9d4e42dc"),
    "later": ("970785e0e054bdafb9366d28efcc34f7bc2bc0d7", "5ed583a1102a3d0c677da85ff668988cb66e614f69983bf81b3ff53c02b6a21b"),
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def project(ledger, cut):
    revision, expected = CUTS[cut]
    files = git("ls-tree", "-r", "--name-only", revision, "verification/setups")
    digest = sha256()
    h = ledger()
    for path in sorted(files.decode().splitlines()):
        if not path.endswith("/input-lock.json") or path.count("/") != 3:
            continue
        raw = git("cat-file", "blob", revision + ":" + path)
        digest.update(f"{path} {sha256(raw).hexdigest()}\n".encode())
        lock = json.loads(raw)
        batch = lock["batch"]
        if lock["schema"] != "itl-input-lock/v1" or lock["state"] != "pinned" or batch != Path(path).parent.name:
            raise ValueError("unexpected lock " + path)
        for i, entry in enumerate(lock["entries"]):
            if entry["kind"] != "revision":
                continue
            state = entry["signature"]["state"]
            commit = entry["commit"]
            facts = dict(batch=batch, commit=commit, alias=entry["source"], tree=entry["tree"], state=state)
            gaps = {}
            if state == "not-checked":
                gaps["finding"] = entry["signature"]["why"]
            elif state in ("verified", "missing"):
                facts["finding"] = state
            else:
                raise ValueError("unrecognized signature state " + state)
            h.add(batch + "/" + commit, "revision", f"{revision}:{path}#/entries/{i}", facts=facts, gaps=gaps)
    if digest.hexdigest() != expected:
        raise ValueError("changed set of locks at " + revision)
    return h


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from itl_inference import Ledger
    for cut in CUTS:
        result = project(Ledger, cut)
        with (Path(sys.argv[2]) / (cut + ".jsonl")).open("xb") as stream:
            stream.write(result.export())
        print(cut, len(result), result.revision)
