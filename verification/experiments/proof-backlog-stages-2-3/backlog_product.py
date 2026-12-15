"""Reject measurements on a different verifier or qualification path."""
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def check(*, induction=False):
    frozen = json.loads((HERE / "product.json").read_bytes())
    if os.environ["JVMCONTRACT_LIB_TREE"] != frozen["tree"]:
        raise ValueError("wrong verifier tree")
    files = {ROOT / k: v for k, v in frozen["readers"].items()}
    files[Path(os.environ["JVMCONTRACT"])] = frozen["binary"]
    if induction:
        files[Path(frozen["z3"]["path"]).expanduser()] = frozen["z3"]["sha256"]
    for path, expected in files.items():
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError("product drift at " + path.name)
    return frozen["binary"]
