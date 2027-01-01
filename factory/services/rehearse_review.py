"""Compare a Pelican call across a source-only move, keeping the scripted records at their pins."""
import json
from pathlib import Path
import subprocess
import sys

from factory.base import layout
from factory.base.git_pinned import GitPinned
from factory.base.places import scratch

OLD = "loops/pelican-swarm-benchmark/runs"
NEW = layout.planned(OLD)
HOST = "loops/plugin_review.py"
PAIR = ("cover-only", "cover-and-title")
SOURCES = ("component.toml", "pelican_runs.py")
PLUGINS = layout.places("engine/python/itl_plugins.py")    # the second only once the engine has moved. The first then forwards to it
INPUTS = tuple(f"{OLD}/{key}/{name}" for key in PAIR for name in ("run.json", "results.md", "rehearsal.json"))


def _files(pin, folder):
    paths = [HOST, ".itl/plugins.toml", ".itl/project.toml", PLUGINS[0], *pin.list_paths(PLUGINS[1]),
             "loops/run_review.py", "loops/loop-review.toml", "loops/review-types.toml", *INPUTS,
             *(f"{folder}/{name}" for name in SOURCES), f"{OLD}/review.py"]
    if folder == NEW:
        paths += [f"{NEW}/review.py", f"{OLD}/pelican_runs.py"]
    if set(paths) != pin.regular_paths(paths):
        raise ValueError(f"incomplete or linked review inputs at {pin.sha}")
    return pin.read_many(paths)


def _ask(root, *args, script=HOST, expected=0, diagnostics=None):
    result = subprocess.run([sys.executable, "-ISB", script, *args], cwd=root, capture_output=True,
                            stdin=subprocess.DEVNULL, timeout=10)
    if result.returncode != expected:
        raise ValueError(f"{script} {args[0]} returned {result.returncode}, expected {expected}")
    if diagnostics is not None:
        diagnostics.extend(result.stderr.decode().splitlines())
    return result.stdout


def complete_comparison(answer, inputs):
    """Two equal replies could both be partial or compare the wrong pair."""
    return (answer.get("schema") == "loop-review/v1" and answer.get("loop") == "pelican-swarm-benchmark"
            and answer.get("command") == "compare" and (answer.get("left"), answer.get("right")) == PAIR
            and answer.get("comparison", {}).get("complete") is True
            and set(inputs) == {f"folders:{OLD}", *(f"file:{path}" for path in INPUTS)} and all(inputs.values()))


def rehearse(repo, rev, before_rev=None):
    """Use a trusted local revision, either before the move or the moving commit itself."""
    selected = GitPinned(repo, rev)
    candidate = bool(selected.list_paths(NEW))
    if before_rev and not candidate:
        raise ValueError("--before needs a revision containing the moved reader")
    base = GitPinned(repo, before_rev or selected.sha + "^") if candidate else selected
    if base.list_paths(NEW):
        raise ValueError("select the moving commit itself or give its unmoved base with --before")
    old = _files(base, OLD)
    if candidate:
        new = _files(selected, NEW)
    else:
        # Trial the current host on relocated bytes, before changing the catalog or moving any file.
        new = old.copy()
        for program in (HOST, *PLUGINS):
            new.pop(program, None)
            if program != PLUGINS[1] or (repo / program).is_file():
                new[program] = (repo / program).read_bytes()
        new[".itl/plugins.toml"] = old[".itl/plugins.toml"].replace(f"{OLD}/component.toml".encode(),
                                                                  f"{NEW}/component.toml".encode())
        for name in SOURCES:
            new[f"{NEW}/{name}"] = new.pop(f"{OLD}/{name}")
    checks = {
        "identical implementation and manifest": all(old[f"{OLD}/{s}"] == new[f"{NEW}/{s}"] for s in SOURCES),
        "unchanged input files": all(old[p] == new[p] for p in INPUTS),
    }
    with scratch("rehearse-pelican-") as tmp:
        before, after = Path(tmp) / "before", Path(tmp) / "after"
        for root, files in ((before, old), (after, new)):
            for path, data in files.items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        compare = ("compare", *PAIR, "--json")
        saved = Path(tmp).resolve() / "call.json"
        saved.write_bytes(_ask(before, "--project", "pelican", "--record", *compare))
        prior = json.loads(saved.read_bytes())
        current = json.loads(_ask(after, "--project", "pelican", "--record", *compare))
        checks["same project and provider"] = all(
            call["selection"][key] == value for call in (prior, current)
            for key, value in (("project", "pelican"), ("id", "pelican.run-review"), ("interface", "loop-review/v1")))
        checks["same observed inputs"] = prior["inputs"] == current["inputs"]
        answer = _ask(before, *compare, script=f"{OLD}/review.py")
        checks["complete scripted comparison"] = complete_comparison(json.loads(answer), prior["inputs"])
        checks["same recorded answer"] = prior["result"] == current["result"]
        checks["pins at the declared locations"] = all(
            selection["manifest"]["path"] == f"{folder}/component.toml" and
            [row["path"] for row in selection["code"]] == ["loops/run_review.py", f"{folder}/pelican_runs.py"]
            for folder, selection in ((OLD, prior["selection"]), (NEW, current["selection"])))
        checks["exact inspection"] = json.loads(_ask(after, "--inspect", str(saved)))["exact"]
        checks["exact replay"] = _ask(after, "--replay", str(saved)) == answer
        notes = []
        checks["new comparison"] = _ask(after, "--compare", str(saved), diagnostics=notes) == answer
        checks["no false changes"] = notes == ["Answer · the same as the recorded one"]
        if candidate:
            for folder in (OLD, NEW):
                checks[f"launcher at {folder}"] = _ask(after, *compare, script=f"{folder}/review.py") == answer
            probe = (f"import sys, pathlib; sys.path.insert(0, '{OLD}'); import pelican_runs as reader; "
                     "print(pathlib.Path(reader.__file__).resolve().relative_to(pathlib.Path.cwd()).as_posix())")
            checks["old import loads the new file"] = _ask(after, probe, script="-c").decode().strip() == f"{NEW}/pelican_runs.py"
        # Prove that a drifted provider cannot be imported on exact replay.
        (after / NEW / "pelican_runs.py").write_text("raise SystemExit(73)\n")
        found = json.loads(_ask(after, "--inspect", str(saved), expected=1))
        checks["changed code refused before load"] = (
            any(row["kind"] == "code" for row in found["gaps"]) and not _ask(after, "--replay", str(saved), expected=2))
    return dict(folder=OLD, place=NEW, rev=selected.sha, base=base.sha, candidate=candidate,
                files=len(SOURCES), names=1, result=prior["result"], checks=checks, ok=all(checks.values()),
                byHand=[HOST, ".itl/plugins.toml", "engine/python/itl_plugins.py", "engine/python/test_plugins.py",
                        "engine/cli/README.md", f"{OLD}/pelican_runs.py", f"{OLD}/review.py", f"{NEW}/review.py",
                        "loops/check.sh", "loops/test_plugin_review.py", "loops/README.md", f"{OLD}/README.md"])
