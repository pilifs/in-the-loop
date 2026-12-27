"""Exercise one isolated owner recovery. No path, snapshot, approval or service argument."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run(case):
    programs = {name:shutil.which(name) for name in ("itl", "jj")}
    if not all(programs.values()):
        raise ValueError("missing fixture programs")
    root = Path(__file__).resolve().parents[1]
    parent = Path(os.environ.get("TMPDIR", Path.home() / ".cache/in-the-loop")).resolve()
    if not parent.is_absolute() or parent.is_relative_to("/tmp") or parent.is_relative_to(root):
        raise ValueError("choose private scratch outside the checkout")
    parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix="stream-repair-") as folder:
        top = Path(folder)
        env = dict(HOME=top / "home", TMPDIR=top, XDG_CACHE_HOME=top / "cache",
                   XDG_CONFIG_HOME=top / "config", XDG_DATA_HOME=top / "data", XDG_STATE_HOME=top / "state",
                   PATH=os.pathsep.join([os.defpath, *(str(Path(tool).parent) for tool in programs.values())]),
                   ITL=programs["itl"], ITL_UNDER_TEST="1", ITL_HOOKS="off", ITL_LANDING_RELAY="off",
                   ITL_WORK_HOME=top / "journals", ITL_TRANSFERS_HOME=top / "transfers",
                   ITL_ORIGINALS_HOME=top / "archive", ITL_ORIGINALS_CACHE=top / "list-cache",
                   ITL_ORIGINALS_STORE="dir:" + str(top / "store"), ITL_ORIGINALS_UPLOAD="manual",
                   GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_LAZY_FETCH="1",
                   GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file", PYTHONPATH=root, LANG="C.UTF-8")
        def child(*args):
            done = subprocess.run([sys.executable, "-B", *args], cwd=top, env=env, umask=0o077,
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=50)
            if done.returncode:
                raise ValueError("exercise stopped")
            return json.loads(done.stdout)
        if child(root / "llm-dlc/tools/artifacts.py", "list", "--json") != []:
            raise ValueError("nonempty fixture")
        return child("-c", "import sys, json; from pathlib import Path; "
                     "from factory.session_stream_repair_lab import exercise; "
                     "print(json.dumps(exercise(Path.cwd(), sys.argv[1])))", case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("verified", "interrupt", "fence", "refusals", "siblings"))
    try:
        print(json.dumps(run(parser.parse_args().case), sort_keys=True))
    except (OSError, subprocess.SubprocessError, ValueError):
        raise SystemExit("Recovery not verified. Keep the stream incomplete and check the protected evidence.") from None
