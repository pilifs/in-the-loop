"""Verify a second reader's question against the public Roundtable scorecard."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LOOP = HERE.parents[2] / "loops/pelican-swarm-benchmark"
TABLE = LOOP / "roundtable-study/scores.csv"
PIN = "ad54ac33a39a9b33ff00f489e7174ebed23b05ecb492a4123a2e1119dacd8f3f"
ARMS = ("real", "repeat", "neutral", "absent")


def control():
    """Decode both ratings directly, without using the projector or its classifications."""
    raw = TABLE.read_bytes()
    assert sha256(raw).hexdigest() == PIN
    rows = {}
    for line, row in enumerate(csv.DictReader(raw.decode("ascii").splitlines()), 2):
        assert int(row["pitch"]) == line - 1
        for arm in ARMS:
            key = f"reading/pitch-{line-1:03}-{arm}"
            first, second = row[arm][1:3]
            assert first in "YN?" and second in "YN?-"
            values, gaps = {}, {}
            for field, code in (("verdict", first), ("second", second)):
                if code in "YN":
                    values[field] = code
                else:
                    gaps[field] = "not selected" if code == "-" else "unresolved"
            state = "unresolved" if gaps else "expected" if first == second else "unexpected"
            rows[key] = (line, arm, values, gaps, state)
    return rows


def check(binary, home):
    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    inventory = home / "scores.jsonl"
    subprocess.run([sys.executable, "-B", LOOP / "scorecard.py", TABLE, "--pin", PIN,
                    "--history", inventory], cwd=home, env=env, check=True, stdout=subprocess.DEVNULL)

    def checkout(name):
        root = home / name
        subprocess.run(["git", "init", "-q", root], cwd=home, env=env, check=True)
        (root / ".itl").mkdir()
        (root / ".itl/project.toml").write_bytes((HERE / "project.toml").read_bytes())
        (root / "service").mkdir()
        return root / "service"

    def run(cwd, *args):
        return json.loads(subprocess.check_output([binary, *args, "--json"], cwd=cwd, env=env))

    producer = checkout("first")
    subprocess.run([binary, "questions", "bind", "desk", inventory], cwd=producer, env=env, check=True)
    run(producer, "questions", "fields", "--project", "desk", "--template", "reading", "verdict",
        "--same-as", "second", "--group-by", "arm", "--draft", "disagreement", "trial")
    saved = run(producer, "ask", "desk/disagreement", "--draft", "trial", "--save", "first")
    result, = saved["results"]
    rows = control()
    assert len(rows) == 3800 and result["roster"] == sorted(rows)
    assert not any(result[k] for k in ("unknown", "outside", "excluded"))
    for key, (line, arm, values, gaps, state) in rows.items():
        case = result["cases"][key]
        record, = case["records"]
        assert record["id"] == key and record["source"] == f"scorecard:{line}#{PIN}"
        assert record["values"] == values and record.get("gaps", {}) == gaps
        assert case["state"] == state and record["context"] == dict(arm=arm)
        assert case.get("value") is (None if gaps else state == "expected")
        if gaps:
            assert case["reason"] == " · ".join(f"{field} ({reason})" for field, reason in gaps.items())
    groups = result["breakdown"]["groups"]
    assert {tuple(g["key"]) for g in groups} == {(arm,) for arm in ARMS}
    for group in groups:
        arm, = group["key"]
        ids = sorted(k for k, row in rows.items() if row[1] == arm)
        assert group["ids"] == ids and Counter(group["counts"]) == Counter(rows[k][-1] for k in ids)
        print(arm, group["counts"])
    assert result["counts"] == dict(expected=117, unexpected=9, unresolved=3674)
    assert sum(r[3].get("second") == "not selected" for r in rows.values()) == 3640
    packet = home / "review.json"
    run(producer, "questions", "verify", "first", "--pin", saved["saved"]["sha256"], "--export", packet)
    source = ("--file", packet, "--pin", saved["saved"]["sha256"], "--inventory", inventory)
    for key in ("reading/pitch-156-repeat", "reading/pitch-048-absent", "reading/pitch-001-absent"):
        focused = run(home, "questions", "verify", *source, "--case", key)
        assert focused["readings"] == {key: {"case": result["cases"][key]}}
        assert focused["verification"]["result_sha256"] == result["result_sha256"]
    reviewer = checkout("second")
    assert not run(reviewer, "questions", "list")["catalog"]
    subprocess.run(["git", "apply", "-"], input=(HERE / "disagreement.patch").read_bytes(),
                   cwd=reviewer.parent, env=env, check=True)
    adopted = run(reviewer, "ask", "desk/disagreement", *source)["results"][0]
    for field in ("cases", "breakdown", "distribution", "unresolved_ids", "unexpected_ids"):
        assert result[field] == adopted[field]
    assert run(home, "questions", "verify", *source)["result_sha256"] == result["result_sha256"]
    print("Draft, adopted question and pinned replay agree with all", len(rows), "rewrite readings.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
