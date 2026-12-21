"""Compare the installed reader with both completions of every omitted duration."""
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def archive(directory):
    # Use column names and actual dates again, without the adapter's
    # categories or its links. The independent roster is sorted by date.
    sources, plans = {}, {}
    for name in ("ubuntu", "debian"):
        filename = name + ".csv"
        with (directory / filename).open(newline="") as stream:
            released = sorted((row["release"], row["series"], row["eol"], line)
                              for line, row in enumerate(csv.DictReader(stream), 2)
                              if row["release"] and row["release"] < "2026-01-01")
        ids = []
        for start, series, end, line in released:
            key = f"{name}/{series}"
            long = date.fromisoformat(start) + timedelta(days=365) <= date.fromisoformat(end)
            sources[key] = dict(value="long" if long else "short", source=f"{filename}#L{line}")
            ids.append(key)
        for a, b, c in zip(ids, ids[1:], ids[2:]):
            plans["through/" + c] = [a, b, c]
    return sources, plans


def check_trials(report, sources, plans, minimum):
    assert report["citations"] == sources and list(report["cases"]) == list(plans)
    effects = {}
    by_role = defaultdict(dict)
    losses = Counter()
    for case, ids in plans.items():
        row = report["cases"][case]
        assert row["visible"] == row["inputs"] == ids and not row["gaps"]
        durations = [sources[item]["value"] == "long" for item in ids]
        before = "met" if sum(durations) >= minimum else "below"
        assert row["state"] == "determined" and row["value"] == before
        for i, role in enumerate(("oldest", "middle", "newest")):
            key = ids[i]
            possible = {"met" if sum(durations[:i] + [value] + durations[i+1:]) >= minimum else "below"
                        for value in (True, False)}
            change = "lost" if len(possible) > 1 else "retained"
            if change == "lost":
                losses[key] += 1
            effects[key, case] = (change, sorted(possible))
            by_role[key.split("/")[0], role][case, key] = (change, before)
    for trial in report["impact"]["trials"]:
        for hit in trial["cases"]:
            assert effects.pop((trial["without"], hit["case"])) == (hit["change"], hit["possible"])
    assert not effects
    for group in report["breakdown"]["groups"]:
        name, (role,) = group["key"]
        expected = by_role.pop((name, role))
        assert group["records"] == sum(group["counts"].values()) == len(expected)
        assert group["counts"] == Counter(change for change, _ in expected.values())
        assert Counter(group["lost_threshold"]) == Counter(v for change, v in expected.values() if change == "lost")
        for change, pairs in group["pairs"].items():
            for pair in pairs:
                assert expected.pop(tuple(pair))[0] == change
        assert not expected
    assert not by_role
    best = max(losses.values())
    leaders = [k for k in sources if losses[k] == best]
    assert report["leaders"]["lost"] == dict(maximum=best, records=leaders)
    print(minimum, "long required,", sum(losses.values()), "lost pairs,", best, "losses each for", leaders)


def check(binary, directory, work):
    env = dict(HOME=str(work), TMPDIR=str(work), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    repo, modules = work / "repo", work / "modules"
    modules.mkdir()

    def call(*args):
        return subprocess.check_output(args, cwd=work, env=env)

    def ask(*args):
        return json.loads(subprocess.check_output([binary, *args, "--json"], cwd=repo, env=env))

    call(binary, "python", "--inference", modules)
    rebuilt = work / "rebuilt.jsonl"
    call(sys.executable, "-I", "-S", "-B", HERE / "project.py", modules, directory, rebuilt)
    source, plans = archive(directory)
    assert len(source) == 61 and len(plans) == 57
    call("git", "init", "-q", repo)
    root = repo / ".itl"
    fixture = Path("projects/archive/fixtures/spans.jsonl")
    (root / fixture.parent).mkdir(parents=True)
    assert rebuilt.read_bytes() == (HERE / fixture).read_bytes()
    shutil.copyfile(rebuilt, root / fixture)
    shutil.copyfile(HERE / "project.toml", root / "project.toml")
    call("git", "-C", repo, "apply", HERE / "windows.patch")
    ask("questions", "check", "archive/windows")
    ask("ask", "archive/windows", "--save", "two")
    ask("questions", "fields", "--answer", "two", "--support", "spans",
        "--threshold", "1", "long", "short", "--draft", "archive/one", "trial")
    ask("questions", "challenge", "two", "--draft", "archive/one", "trial", "--save", "one")
    for minimum, name in enumerate(("one", "two"), 1):
        report = ask("questions", "impact", name, "--by-link", "uses", "--group-by", "distribution")
        check_trials(report, source, plans, minimum)
    ask("ask", "archive/windows", "--without", "ubuntu/saucy", "--save", "partial")
    delta = ask("questions", "compare", "two", "partial")["comparison"]
    assert delta["lost"] == [case for case, ids in plans.items() if "ubuntu/saucy" in ids]
    ask("questions", "verify", "two")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(folder))
