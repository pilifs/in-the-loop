"""Repeat a cold campaign on the prepared deployments, check the fresh results, then compare to the committed score."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from evaluate import CASES, check
from targets import change_evidence

HERE=Path(__file__).resolve().parent


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="preservation-independent-") as folder:
        work=Path(folder)
        subprocess.run([sys.executable,HERE/"campaign.py",*CASES,"--output",work],check=True)
        score=check(work)
        baseline=json.loads((HERE/"scorecard.json").read_bytes())
        for name in CASES:
            if score["cases"][name]!=baseline["cases"][name]:
                raise ValueError(f"{name} raw receipt or finite assessment differs from the prior closed run")
        if score!=baseline:
            raise ValueError("independent controls, costs or scope disagree")
        for program,file in (("controls.py","controls.json"),("inventory_control.py","physical-inventory.json"),("route_audit.py","route-audit.json")):
            result=work/file
            subprocess.run([sys.executable,HERE/program,"--output",result],check=True)
            if json.loads(result.read_bytes())!=json.loads((HERE/file).read_bytes()):
                raise ValueError(f"{file} changed on independent replay")
        change_evidence.write_json(args.output,score)


if __name__=="__main__":
    main()
