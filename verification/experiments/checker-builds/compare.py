"""An offline experiment using Git objects. Never opens an executable, runs Cargo or consults a tool cache."""
from argparse import ArgumentParser
from decimal import Decimal
from functools import cache
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TRIAL = "ffe23750de76185b22dee0ae4c3c1d71dee4c82e"
PORTION = "93f934a892f7a7c933c1d4b31ab5bb720fed867f"
M0 = "ef378de5ff67c9d374bbcc8707dd5f506d6ab1f2"
SOURCES = {197: TRIAL, 312: PORTION, 313: M0, 310: M0}

# Conservative even for packaging metadata. Directory IDs include modes and every descendant.
OUTSIDE = (".cargo", ".gitattributes", ".gitmodules", "rust-toolchain", "rust-toolchain.toml",
           "Cargo.toml", "Cargo.lock", "jobs/workloads/verification.py", "jobs/pipeline.py")
CONTEXT = ("toolchain", "flags", "dependencies", "environment", "input closure")
REQUIRED = ("lib/src", "lib/models", "lib/solvers", "lib/Cargo.toml", "lib/Cargo.lock",
            "lib/README.md", "jobs/workloads/verification.py")


def git(*args):
    return subprocess.run(["git", "--no-lazy-fetch", "--no-replace-objects", "--no-optional-locks",
                           "-c", "protocol.allow=never", *args], cwd=ROOT, stdout=subprocess.PIPE, check=True).stdout


def entries(tree, *paths):
    result = {}
    for line in git("ls-tree", "-z", tree, *paths).split(b"\0"):
        if line:
            entry, path = line.decode().split("\t", 1)
            result[path] = entry
    return result


@cache
def snapshot(rev):
    outer = entries(rev, "--", "lib", *OUTSIDE)
    tree = outer.pop("lib").split()[2]
    return tree, {**outer, **{"lib/" + path: value for path, value in entries(tree).items()}}


def decision(before, after, fresh=None):
    """Compare recorded inputs. Freshness and complete context are assumptions only in controls."""
    if fresh is False:
        return "rebuild", ["stale executable"]
    changed = sorted(k for k in before.keys() | after.keys()
                     if k not in ("lib/tests", "lib/tools") and before.get(k) != after.get(k))
    missing = [k for k in (*REQUIRED, *CONTEXT) if not before.get(k) or not after.get(k)]
    if fresh is not True:
        missing.append("freshness")
    if changed:
        return "rebuild", changed
    if missing:
        return "unknown", missing
    return "candidate", []


def predict():
    """Only source revisions enter the predictions. No results, binary IDs, times or verdicts."""
    predictions, seen = [], set()
    previous = None
    for row, rev in SOURCES.items():
        tree, inputs = snapshot(rev)
        item = dict(row=row, source=rev, libTree=tree)
        if previous is None:
            item.update(current="baseline", candidate="baseline")
        else:
            earlier = snapshot(previous)[1]
            changes = git("diff-tree", "--no-commit-id", "-r", "--name-only", "--no-renames",
                          "--no-ext-diff", "--no-textconv", previous, rev, "--", "lib", *OUTSIDE).decode().splitlines()
            state, why = decision(earlier, inputs)
            item.update(current="seen key" if tree in seen else "new key", changed=changes,
                        candidate=state, reasons=why, missingContext=[*CONTEXT, "freshness"])
        predictions.append(item)
        seen.add(tree)
        previous = rev
    return predictions


def require(ok, why):
    if not ok:
        raise ValueError(why)


def controls():
    # This real revision touched class_tables.rs alongside tests. No proof or checker is executed.
    parent = "87ca7b6b559add431f4ad6e62443eba8ceab055d"
    source = "2060e9fafb723c5c6164397f57e19cf71c4ccf6e"
    state, why = decision(snapshot(parent)[1], snapshot(source)[1])
    require(state == "rebuild" and "lib/src" in why, "missed production source change")
    print("class_tables.rs", state)
    # Complete *invented* context. A changed file changes its containing tree ID.
    old = {k: "original" for k in (*REQUIRED, *CONTEXT, "lib/tests", "lib/tools")}
    for name, key in (("checker source", "lib/src"), ("embedded models/observer.zip", "lib/models"),
                      ("dependency lock", "lib/Cargo.lock"), ("toolchain", "toolchain"), ("flags", "flags"),
                      ("irrelevant test", "lib/tests"), ("irrelevant tool", "lib/tools")):
        state, _ = decision(old, {**old, key: "changed"}, True)
        expected = "candidate" if key in ("lib/tests", "lib/tools") else "rebuild"
        require(state == expected, name)
        print(name, state)
    for label, values, fresh, expected in (
        ("missing closure evidence", {**old, "input closure": None}, True, "unknown"),
        ("unknown executable freshness", old, None, "unknown"),
        ("stale executable", old, False, "rebuild"),
    ):
        state, _ = decision(values, values, fresh)
        require(state == expected, label)
        print(label, state)


# Retrospective evidence only. Only observe() reads these blobs.
COLLECTED = "5ed53a9c2085d1505e96343756ee61034e8f57d4"
TRIAL_REPORT = "ee3fcdd54ddc4ad3942111a9f5de97564379e8cf"
JOBS = {
    197: "20261227-000822-trial-of-the-declared-inputs-decide-3-ol-b42320703566.001.2ac048",
    312: "20261223-225600-older-example-proofs-312-294b26d2.001.f20b17",
    313: "20261223-225600-older-example-proofs-313-64251139.001.c0f2b7",
    310: "20261223-225600-older-example-proofs-310-3d5542ef.001.809962",
}


def blob(rev, path):
    return git("cat-file", "blob", f"{rev}:{path}")


def observation(item):
    row, source, tree = item["row"], item["source"], item["libTree"]
    attempt = JOBS[row]
    job = attempt.split(".")[0]
    result = f"verification/results/{job[:4]}/{job[4:6]}/{job[6:8]}/{job}/result.json"
    receipt = json.loads(blob(COLLECTED, result), parse_float=Decimal)
    spec, tool = receipt["job"]["spec"], receipt["jvmcontract"]
    require(receipt["schema"] == "itl-job-result/v2" and receipt["status"] == "passed"
            and receipt["id"] == spec["id"] == job and receipt["attempt"]["id"] == attempt, "wrong job or attempt")
    require(source == receipt["sourceCommit"] == spec["source"]["revision"] and tool["libTree"] == tree
            and "jvmcontract" in spec["requires"], "different checker origin")
    require(row == 197 or spec["batch"]["row"] == str(row), "wrong batch row")

    path = f"verification/experiments/older-proofs-again/results/{row}.json"
    output, = (o for o in receipt["outputs"] if o["path"] == path)
    report = blob(TRIAL_REPORT if row == 197 else COLLECTED, path)
    require(len(report) == output["bytes"] and hashlib.sha256(report).hexdigest() == output["sha256"], "wrong report edition")
    if row == 197:
        require(hashlib.sha256(blob(COLLECTED, path)).hexdigest() != output["sha256"], "replacement control failed")
    doc = json.loads(report)
    require(doc["example"].startswith(f"{row}-") and doc["tasks"], "wrong or empty report")
    identities = set()
    for task in doc["tasks"].values():
        digest = task["after"]["checker"]
        require(re.fullmatch("[0-9a-f]{64}", digest) and task["statistics"], "missing checker identity")
        for sample in task["statistics"]:
            checker = sample["checker"]
            require((checker["commit"], checker["libTree"], checker["jvmcontract"]) == (source, tree, digest),
                    "checker identity disagrees with receipt or task")
        identities.add(digest)
    identity, = identities

    builds = [step for step in receipt["steps"] if step["name"] == "build jvmcontract"]
    require(len(builds) <= 1 and tool["built"] is bool(builds), "uncertain build count")
    following, = (s for s in receipt["steps"] if s["name"] == "run and compare")
    require(following["status"] == "passed", "missing comparison")
    spent = Decimal(0)
    if builds:
        build, = builds
        require(build["index"] == 0 and build["status"] == "passed" and following["index"] == 1, "wrong build step")
        require(build["run"].endswith("cargo build --release --manifest-path lib/Cargo.toml"), "build command changed")
        spent = build["wallSeconds"]
    tools = receipt["environment"]["tools"]
    runner = receipt["runner"]["code"]
    adapter = "jobs/workloads/verification.py"
    require(entries(runner["commit"], "--", adapter)[adapter] == snapshot(source)[1][adapter], "different build adapter")
    print(row, "runner", runner["digest"][:12], tools["rustc"], tools["cargo"], receipt["environment"]["machine"])
    return identity, tool["built"], spent, following["wallSeconds"], len(doc["tasks"])


def observe():
    predicted = predict()
    require(predicted == json.loads((HERE / "predictions.json").read_bytes()), "prediction changed")
    seen, previous = set(), None
    candidates = mismatches = 0
    total = Decimal(0)
    for item in predicted:
        row = item["row"]
        identity, built, spent, following, count = observation(item)
        if built:
            require(JOBS[row] not in seen, "duplicate build")
            seen.add(JOBS[row])
            total += spent
        print(row, "built" if built else "cached", spent, "following", following, "tasks", count, "checker", identity)
        if built and item["candidate"] == "candidate":
            candidates += 1
            mismatches += identity != previous
        previous = identity
    print(len(seen), "builds ·", total, "build-step wall seconds · upper bound only")
    print(candidates, "new reuse candidates ·", mismatches, "observed digest mismatches among them")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("predict", "controls", "observe"))
    mode = parser.parse_args().mode
    if mode == "predict":
        print(json.dumps(predict(), indent=2))
    elif mode == "controls":
        controls()
    else:
        observe()
