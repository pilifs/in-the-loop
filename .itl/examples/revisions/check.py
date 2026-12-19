"""Check installed questions with an independent enumeration of the public lock entries."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from project import CUTS, ROOT, project

SPRING = "ef3426f033060917e38d519c43dc47f30c036774"


def control(cut):
    revision = CUTS[cut][0]

    def read(path):
        return json.loads(subprocess.check_output(["git", "show", revision + ":" + str(path)], cwd=ROOT))

    # Recover the commit from the revision ID. Check against the separate pin list where possible.
    names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", revision, "verification/setups"],
                                    cwd=ROOT, text=True)
    groups = defaultdict(list)
    corroborated = 0
    # Order by the complete file name, including the slash after the batch.
    for path in map(Path, sorted(names.splitlines())):
        if not path.match("verification/setups/*/input-lock.json"):
            continue
        batch = path.parent.name
        pins = {e["id"]: e for e in read(path.with_name("pins.json"))["entries"]}
        for i, entry in enumerate(read(path)["entries"]):
            key = entry["id"]
            if not key.startswith("revision:"):
                continue
            commit = key.rsplit("@", 1)[1]
            assert commit == entry["commit"]
            if key in pins:
                assert all(pins[key][k] == entry[k] for k in ("tree", "signature", "commit", "source"))
                corroborated += 1
            groups[commit].append((f"{batch}/{commit}", f"{revision}:{path}#/entries/{i}", entry))
    assert corroborated == {"early": 567, "later": 739}[cut]
    assert all(len({e["tree"] for _, _, e in rows}) == 1 for rows in groups.values())
    return groups


def check_cases(groups, reading, measure):
    assert reading["roster"] == sorted(groups)
    pairs, classes = Counter(), {}
    for key, rows in groups.items():
        case = reading["cases"][key]
        counts, witness = Counter(), None
        for record, (name, source, entry) in zip(case["records"], rows, strict=True):
            assert (record["id"], record["source"]) == (name, source), (record["id"], name)
            signature = entry["signature"]
            if measure == "finding" and signature["state"] == "not-checked":
                assert record["value"] is None and record["gap"] == signature["why"]
            else:
                assert record["value"] == signature["state"]
        # At most four records here. Enumerate pairs in order of their second member.
        for j, (right_id, _, b) in enumerate(rows):
            for left_id, _, a in rows[:j]:
                left, right = a["signature"]["state"], b["signature"]["state"]
                if measure == "finding" and "not-checked" in (left, right):
                    counts["unresolved"] += 1
                elif left == right:
                    counts["same"] += 1
                else:
                    counts["changed"] += 1
                    witness = witness or [left_id, right_id]
        pairs.update(counts)
        assert Counter(case["repeats"]["pairs"]) == counts and case["repeats"]["first_change"] == witness
        expected = ("unexpected" if counts["changed"] else
                    "unresolved" if counts["unresolved"] or not counts else "expected")
        assert case["state"] == expected
        classes[key] = expected
    assert Counter(reading["repeats"]["pairs"]) == pairs
    print(measure, len(groups), dict(Counter(classes.values())), "pairs", dict(pairs))
    return classes


def check(binary, home):
    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    repo = home / "repo"
    subprocess.run(["git", "init", "-q", repo], cwd=home, env=env, check=True)
    (repo / ".itl").mkdir()
    (repo / ".itl/project.toml").write_bytes((HERE / "project.toml").read_bytes())
    subprocess.run(["git", "apply", "-"], input=(HERE / "review.patch").read_bytes(), cwd=repo, env=env, check=True)
    modules = home / "modules"
    modules.mkdir()
    for flag in ("--inference", "--questions"):
        subprocess.run([binary, "python", flag, modules], cwd=repo, env=env, check=True)
    sys.path.insert(0, str(modules))
    from itl_inference import Ledger
    from itl_questions import evaluate

    def run(*args):
        return json.loads(subprocess.check_output([binary, *args, "--json"], cwd=repo, env=env))

    answers = {}
    for cut, slot in (("early", "early"), ("later", "default")):
        h = project(Ledger, cut)
        path = home / (cut + ".jsonl")
        path.write_bytes(h.export())
        subprocess.run([binary, "questions", "bind", "locks", path, "--input", slot], cwd=repo, env=env, check=True)
        groups = control(cut)
        for name, field in (("signatures", "state"), ("findings", "finding")):
            spec = json.loads((repo / ".itl/projects/locks/questions" / (name + ".json")).read_bytes())
            label = cut + "-" + name
            saved = run("ask", "locks/" + name, "--input", slot, "--save", label)
            row, = saved["results"]
            assert evaluate(h, spec, {})["cases"] == row["cases"]
            answers[label] = check_cases(groups, row, field)
            assert run("questions", "verify", label, "--pin", saved["saved"]["sha256"])["pinned"]

    cmd = ("questions", "compare", "early-signatures", "later-findings", "--cross")
    grid = run(*cmd, "--case", SPRING)["crossed"]
    table, = grid["tables"]
    actual = {k: p["states"] for p in table["patterns"] for k in p["ids"]}
    assert actual == {k: [a.get(k) for a in answers.values()] for k in set().union(*answers.values())}
    assert actual[SPRING] == ["expected", "expected", "unexpected", "unresolved"]
    assert [c["repeats"]["pairs"]["unresolved"] for c in grid["cells"]] == [0, 21, 0, 53]
    assert [c["case"]["repeats"]["pairs"]["changed"] for c in grid["cells"]] == [0, 0, 2, 0]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
