"""Run the normal submit, worker and collector twice in disposable queues."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def step():
    assert not any(Path.home().iterdir()), "the effective home is populated"
    binary = shutil.which("rg")
    match = subprocess.run(["rg", "-x", "proof search ready", "known.txt"], capture_output=True, text=True)
    row = {"resolved": binary, "exit": match.returncode, "line": match.stdout.rstrip("\n"), "homeEntries": 0}
    assert row == {"resolved": "/run/itl-tools/rg", "exit": 0, "line": "proof search ready", "homeEntries": 0}
    Path("match.json").write_text(json.dumps(row))


def exercise(folder, missing):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "storage/two-drives"))
    from faults import Queue, shell
    folder.mkdir()
    queue = Queue(folder, folder)
    (queue.repo / "known.txt").write_text("proof search ready\n")
    shutil.copyfile(__file__, queue.repo / "worker.py")
    # Exercise the non-login machine path in both cases. For the negative control provide the same
    # host utilities except rg and an empty machine tool directory, even on hosts with distro ripgrep.
    queue.env["PATH"] = os.defpath
    if missing:
        tools = folder / "host-bin"
        tools.mkdir()
        for part in os.defpath.split(os.pathsep):
            for source in Path(part).iterdir():
                dest = tools / source.name
                if source.name != "rg" and not dest.is_symlink() and source.is_file():
                    dest.symlink_to(source)
        queue.env.update(PATH=str(tools), XDG_DATA_HOME=str(folder / "empty-data"))
    queue.cmd("submit", "--title", "Isolated search prerequisite", "--description", "Read one registered line with ripgrep in an empty home.",
              "--purpose", "test", "--requires", "rg", "--step", "Search the fixture", "python3 worker.py --step",
              "--output", "match.json", "--network", "none", "--cpus", "1", "--memory", "256M", "--disk", "512K",
              "--duration", "1m", "--timeout", "2m")
    job, = [json.loads(p.read_bytes())["id"] for p in queue.repo.glob("verification/jobs/**/*.json")]
    shell(["git", "add", "."], cwd=queue.repo)
    tree = shell(["git", "write-tree"], cwd=queue.repo)
    commit = shell(["git", "-c", "user.name=Search fixture", "-c", "user.email=fixture@localhost", "commit-tree", tree,
                    "-m", "Test the runner search prerequisite"], cwd=queue.repo)
    shell(["git", "update-ref", "HEAD", commit], cwd=queue.repo)
    queue.cmd("run")
    queue.cmd("collect")
    receipt, = queue.repo.glob(f"verification/results/**/{job}/result.json")
    raw = receipt.read_bytes()
    result = json.loads(raw)
    row = {"job": job, "status": result["status"], "resultSha256": hashlib.sha256(raw).hexdigest()}
    if missing:
        assert result["status"] == "error" and "missing on this machine: rg" in result["attention"] and not result["steps"]
        return {**row, "missing": "rg", "executedSteps": 0}
    if result["status"] != "passed":
        raise RuntimeError((result["attention"], [(s["name"], s["status"], s.get("tail", [])[-6:]) for s in result["steps"]]))
    return {**row, **json.loads((queue.repo / "match.json").read_bytes())}


if __name__ == "__main__":
    if sys.argv[1:] == ["--step"]:
        step()
    else:
        scratch = Path.home() / ".cache/in-the-loop"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="runner-search-", dir=scratch) as tmp:
            observations = {name: exercise(Path(tmp) / name, name == "missing") for name in ("present", "missing")}
        out = Path(__file__).with_name("search-result.json")
        out.write_text(json.dumps(observations, indent=2) + "\n")
