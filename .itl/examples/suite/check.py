"""Verify the policy question using historical Rust annotations, without executing the tests."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from project import PINS, project


def markers(revision):
    # Only these frozen files use this exact annotation and function layout.
    paths = ("alignment", "application_core", "application_core_joint", "compare", "conformance", "heap",
             "integration", "object_strings", "observations", "preparation", "summaries", "value_parameters")
    result = {}
    for path in paths:
        file = "lib/tests/" + path + ".rs"
        blob = subprocess.check_output(["git", "cat-file", "blob", PINS[revision][0] + ":" + file], cwd=HERE)
        for match in re.finditer(r'#\[test\]\s*(#\[ignore\s*=\s*"cost:proof:.*?"\]\s*)?fn (\w+)\(\)\s*\{\s*'
                                 r'(jvmcontract::tool_tier!\(pending\);)?', blob.decode(), re.S):
            ignore, name, pending = match.groups()
            if not (ignore or pending):
                continue
            key = json.dumps([file, name], separators=(",", ":"))
            assert key not in result and not (ignore and pending)
            result[key] = bool(ignore)
    assert len(result) == 75
    return result


def verify(binary, home):
    modules = home / "modules"
    modules.mkdir()
    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
    repo = home / "checkout"
    subprocess.run(["git", "init", "-q", repo], cwd=home, env=env, check=True)
    folder = repo / ".itl"
    folder.mkdir()
    (folder / "project.toml").write_bytes((HERE / "project.toml").read_bytes())

    def run(*args, data=True):
        wire = subprocess.check_output([binary, *args, *(["--json"] if data else [])], cwd=repo, env=env)
        return json.loads(wire) if data else wire

    run("python", "--inference", modules, data=False)
    sys.path.insert(0, str(modules))
    from itl_inference import Ledger
    for revision in ("change", "later"):
        path = home / (revision + ".jsonl")
        path.write_bytes(project(Ledger, revision).export())
        run("questions", "bind", "suite", path, "--input", "default" if revision == "change" else revision, data=False)
    proposed = (HERE / "pending-ignore.patch").read_bytes()
    subprocess.run(["git", "apply", "-"], cwd=repo, env=env, input=proposed, check=True)
    before = markers("before")
    eligible = {k for k in before if not before[k]}
    assert len(eligible) == 63
    for revision, unknown in (("change", 1), ("later", 480)):
        after = markers(revision)
        assert before.keys() == after.keys()
        changed = sorted(k for k in eligible if after[k])
        assert len(changed) == 7
        command = ("ask", "suite/pending-ignore", "--input", "default" if revision == "change" else revision)
        answer = run(*command, "--save", revision)["results"][0]
        assert answer["eligibility"]["counts"] == dict(eligible=63, excluded=639, unknown=unknown)
        for key, slots in answer["cases"].items():
            expected = "eligible" if key in eligible else "excluded" if slots["before"] else "unknown"
            assert answer["eligibility"]["states"][key] == expected
        for key in before:
            slots = answer["cases"][key]
            assert [slots[s][0]["value"] for s in ("before", "after")] == [before[key], after[key]]
        pair, = answer["pairs"]
        assert pair["changed_ids"] == changed and pair["same_ids"] == sorted(eligible - set(changed))
        tier = run(*command, "--measure", "tier")["results"][0]
        assert tier["pairs"][0]["same_ids"] == sorted(eligible)
        for key in eligible:
            assert all(tier["cases"][key][s][0]["value"] == "proof" for s in ("before", "after"))
        print(revision, answer["eligibility"]["counts"], len(changed), "newly ignored, all annotations matched")
    delta = run("questions", "compare", "change", "later")["comparison"]
    assert len(delta["added"]) == 479 and not delta["removed"] and not delta["eligibility"]["transitions"]
    assert delta["pairs"][0]["both_different"] == changed


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as folder:
        verify(Path(sys.argv[1]).resolve(), Path(folder))
