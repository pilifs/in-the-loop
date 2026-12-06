"""Grade Example 650's mutations against this comparison's own completed TLC dump."""
import json
import os
from pathlib import Path
import sys
import shutil
import tempfile

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import case_helpers
import project_protocol
from project_evidence import load, write


def main():
    registration = HERE / "protocol-question.json"
    model = case_helpers.load(ROOT / "verification/experiments/pr-intake-routing/protocol_model.py")
    req = load(registration)
    job = os.environ["VERIFY_JOB_ID"]
    folder = HERE / "runs" / job / "protocol"
    folder.parent.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in (registration.name, req["config"], req["module"]):
            shutil.copyfile(HERE / name, stage / name)
        try:
            jdk = Path(load(HERE / "handoff.json")["jdk"]["path"]).expanduser()
            model.main(stage, sys.argv[1], jdk=jdk)
        finally:
            produced = stage / "model-runs" / job
            if produced.exists():
                shutil.copytree(produced, folder)
    trial = case_helpers.load(ROOT / req["negativeControls"]["source"])
    result = load(folder / "result.json")
    if result["exploration"]["status"] != "established":
        raise ValueError("TLC or the complete labelled successor check stopped")
    rows = project_protocol.scalar_states((folder / "states.txt").read_text())
    controls = trial.check_controls(rows)
    write(folder / "controls.json", controls)
    print(json.dumps(controls["rejected"], indent=2))


if __name__ == "__main__":
    main()
