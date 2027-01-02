"""Compare one pair of invented post-commit histories. No host repository, journal or store input."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CASES = ("readback", "explicit", "automatic", "ordinary", "partial", "satisfied", "missing", "failure", "rewrite",
         "merge", "replace", "interrupts", "originals", "providers", "siblings")


def run(case):
    """Create every root before importing any reader or session code in the child."""
    root = Path(__file__).resolve().parents[3]
    parent = Path(os.environ.get("TMPDIR", Path.home() / ".cache/in-the-loop")).resolve()
    if parent.is_relative_to("/tmp") or parent.is_relative_to(root):
        raise ValueError("use a cache outside the checkout")
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="effects-", dir=parent) as tmp:
        top = Path(tmp)
        tools = top / "bin"
        tools.mkdir()
        for tool in ("jj", "itl"):
            path = shutil.which(tool)
            if not path:
                raise ValueError("fixture tool unavailable")
            (tools / tool).symlink_to(Path(path).resolve())
        env = dict(PATH=str(tools) + os.pathsep + os.defpath, LANG="C.UTF-8",
                   HOME=top / "home", TMPDIR=top, PYTHONPATH=root, ITL=tools / "itl",
                   ITL_WORK_HOME=top / "journals", ITL_DEFAULT_CHECKOUT=top / "default",
                   XDG_CONFIG_HOME=top / "config", XDG_STATE_HOME=top / "state",
                   XDG_DATA_HOME=top / "data", XDG_CACHE_HOME=top / "cache",
                   ITL_ORIGINALS_HOME=top / "archive", ITL_ORIGINALS_CACHE=top / "list-cache",
                   ITL_ORIGINALS_STORE="dir:" + str(top / "store"), ITL_TRANSFERS_HOME=top / "transfers",
                   ITL_UNDER_TEST="1", ITL_HOOKS="off", ITL_LANDING_RELAY="off", ITL_ORIGINALS_UPLOAD="manual",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_ALLOW_PROTOCOL="file",
                   GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
        code = "import sys; from factory.session_effects_example import child; child(sys.argv[1])"
        result = subprocess.run([sys.executable, "-B", "-c", code, case], cwd=top, env=env,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=50)
        if result.returncode:
            raise ValueError("disposable comparison stopped")
        return json.loads(result.stdout)


def child(case):
    if case not in CASES or os.environ.get("ITL_UNDER_TEST") != "1":
        raise ValueError("only the disposable exercise is supported")
    top = Path.cwd()
    for name in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "ITL_WORK_HOME",
                 "ITL_ORIGINALS_HOME", "ITL_ORIGINALS_CACHE", "ITL_TRANSFERS_HOME"):
        if Path(os.environ[name]).parent.resolve() != top or top != Path(os.environ["TMPDIR"]):
            raise ValueError("unexpected fixture root")
    if os.environ["ITL_ORIGINALS_STORE"] != "dir:" + str(top / "store"):
        raise ValueError("unexpected fixture store")
    from factory import ROOT
    listing = subprocess.check_output([sys.executable, "-B", ROOT / "llm-dlc/tools/artifacts.py",
                                       "list", "--json"], timeout=5)
    if json.loads(listing) != []:
        raise ValueError("expected empty list")
    from factory.services.session_effects import matrix
    from factory.session_effects_lab import lab, check, commit_case, failure, readback_control

    if case == "readback":
        print(json.dumps(readback_control()))
        return
    from factory import session_effects_cases as cases

    other = {"interrupts":cases.interrupts, "originals":cases.originals, "merge":cases.merge,
             "replace":cases.replace_commit, "siblings":cases.siblings}
    columns = {}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        for side in (True, False):
            with lab(side) as trial:
                if case == "providers":
                    # Both inventories must use the same invented workspace in the helper metadata.
                    if side:
                        workspace = trial.root
                    result = cases.providers(trial, workspace)
                elif case in other:
                    result = other[case](trial)
                elif case in ("failure", "rewrite"):
                    result = failure(trial, case == "rewrite")
                else:
                    result = commit_case(trial, case)
                columns[side] = result
    left, right = columns[False], columns[True]
    check(left.keys() == right.keys(), "inconsistent scenario")
    print(json.dumps(dict(case=case, stages={k:matrix(left[k], right[k]) for k in left},
                          expectedOutcomes=all(r["expectedOutcomes"] for col in columns.values() for r in col.values()),
                          remoteVerified=False, authorized=False), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    try:
        result = run(parser.parse_args().case)
        print(json.dumps(result, sort_keys=True))
        if not result.get("expectedOutcomes", result.get("verified")):
            raise SystemExit(1)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise SystemExit("Comparison stopped. Keep the obligation open and verify the disposable setup.") from None
