"""A disposable stand-in for a person signing a rehearsal. Never opens a user key.

Keep a single temporary key inside this child for one walkthrough. The driver
receives the public line, then one signature per canonical, single-line request.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from factory.services.dispatch_signing import KEYGEN, TRIAL
from factory.rules.pair_dispatch import FORMAT, canonical, decode, require


def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as folder:
        key = str(Path(folder) / "trial")
        command = [KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", "", "-f", key]
        subprocess.run(command, check=True, env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL)
        print(Path(key + ".pub").read_text().strip(), flush=True)
        for raw in sys.stdin.buffer:
            payload = raw.removesuffix(b"\n")
            doc = decode(payload)
            require(doc["format"] in (FORMAT, "pairs.dispatch.permission/1", "pairs.dispatch.standing/1",
                                     "pairs.dispatch.blanket/1", "pairs.dispatch.blanket/2", "pairs.dispatch.blanket/3",
                                     "pairs.dispatch.lift/1", "pairs.dispatch.campaign/1", "pairs.dispatch.settings/1")
                    and payload == canonical(doc), "expected a rehearsal message")
            result = subprocess.run([KEYGEN, "-Y", "sign", "-n", TRIAL, "-f", key], input=payload,
                                    capture_output=True, check=True, env={"LC_ALL": "C"})
            print(result.stdout.hex(), flush=True)


if __name__ == "__main__":
    main()
