"""Check shared linked-field costs and saved replay with an installed itl."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from resource import getrusage, RUSAGE_CHILDREN, RUSAGE_SELF
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_history import Ledger, encode, require, timed
from itl_questions import challenge, evaluate, fields


def measure(binary, base):
    h = Ledger()
    h.add("plan", "design", "plan", facts=dict(code={"Exit": 0}, description="." * 65536))
    for i in range(8192):
        code = {} if i % 64 == 0 else dict(outcome={"Exit": int(i % 8 == 0)})
        h.add(str(i), "check", f"log/{i}", facts=dict(batch=i // 64, **code),
              links=[("references", "plan", "plan"), ("uses", "plan", "target")])
    raw = h.export()
    print("inventory bytes", len(raw), h.revision)
    h = timed("read and verify", Ledger.read, BytesIO(raw), expected=h.revision)
    q = dict(kind="check", by="observation", measure="outcome", where={},
             matches=dict(relation="uses", label="target", field="code"))
    spec = dict(schema="itl-frequency/v1", operation="frequency", title="Did the check match the target?",
                assumptions="One recorded outcome per check.", expected=[True], examples=[], input="default",
                context=["batch"], group_by=["batch"], question=q)
    alt = dict(spec, expected=[False], assumptions="Expect disagreement.")
    timed("discover fields", fields, h)
    first = timed("answer", evaluate, h, spec, {})
    require(first["counts"] == dict(expected=7168, unexpected=896, unresolved=128), "wrong totals")
    require(list(first["linked"]) == ["plan"], "wrong citation set")
    for key, row in first["cases"].items():
        i = int(key)
        state = "unresolved" if i % 64 == 0 else "unexpected" if i % 8 == 0 else "expected"
        require(row["state"] == state and row["records"][0]["links"] == [dict(id="plan", position=1)],
                "wrong linked observation")
    encoded = timed("export result", encode, first)
    digest = sha256(encoded).hexdigest()
    print(len(encoded), "result bytes", digest)
    changed = timed("challenge", challenge, h, spec, {}, alt)
    require(changed["original"] == first and changed["proposal"] == evaluate(h, alt, {}), "question changed")
    require(changed["comparison"]["flagged"] == first["distribution"][0]["ids"], "different movement")

    env = dict(HOME=str(base), PATH="/usr/bin:/bin", XDG_STATE_HOME=str(base / "state"),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", TMPDIR=os.environ["TMPDIR"])
    repo = base / "repo"
    subprocess.run(["git", "init", "-q", repo], cwd=base, env=env, check=True)
    itl = repo / ".itl"
    itl.mkdir()
    (itl / "project.toml").write_text(f'schema="itl-project/v1"\n[projects.jobs]\nfixture="checks.jsonl"\nsha256="{h.revision}"\n')
    project = itl / "projects/jobs"
    evidence = project / "fixtures/checks.jsonl"
    evidence.parent.mkdir(parents=True)
    evidence.write_bytes(raw)
    question = project / "questions/target.json"
    question.parent.mkdir()
    question.write_bytes(encode(spec))

    def run(*args, cwd=repo):
        return subprocess.check_output([binary, *args], cwd=cwd, env=env)

    text = timed("cold CLI citation, pin and save", run, "ask", "jobs/target", "--case", "8", "--save", "first")
    require(b"Link 1" in text and b"unexpected false" in text, "missing citation")
    answer = Path(json.loads(run("questions", "inspect", "--json"))["paths"]["answers"]) / "first.json"
    print(answer.stat().st_size, "packet bytes")
    pin = sha256(answer.read_bytes()).hexdigest()
    require(pin.encode() in text, "wrong packet pin")
    replay = timed("cold detached replay", run, "questions", "verify", "--file", answer, "--pin", pin,
                   "--inventory", evidence, "--json", cwd=base)
    require(json.loads(replay)["result_sha256"] == digest, "different CLI result")
    print("peak RSS (KiB on Linux), parent and largest child", getrusage(RUSAGE_SELF).ru_maxrss,
          getrusage(RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        measure(Path(sys.argv[1]).resolve(), Path(directory))
