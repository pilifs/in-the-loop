"""Check the received calculation and adopted question against the Edition CSV."""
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
TABLE = LOOP / "edition-study/lines.csv"
PIN = "c6f7f8f2eefbbe2f45c0b52a23cb0c39aabd0e1d989eb3adcdf0e117a5e9e9dd"


def control():
    """Read just the public cells. Recompute both passes from the word counts."""
    raw = TABLE.read_bytes()
    assert sha256(raw).hexdigest() == PIN
    header, *rows = csv.reader(raw.decode("ascii").splitlines())
    assert len(rows) == 190 and len(header) == 11
    records = {}
    for line, (pitch, *cells) in enumerate(rows, 2):
        for label, cell in zip(header[1:], cells, strict=True):
            model, arm = label.split(".")
            key = f"edition/pitch-{int(pitch):03}-{model}-{arm}"
            lookup, a, b, review, x, y, attempts, asked, verdict = cell.split(".")
            assert key not in records
            records[key] = dict(line=line, model=model, initial=int(a) > 0 and int(b) == 0,
                                final=int(x) > 0 and int(y) == 0, review=review, required=int(a))
    return records


def check(binary, home):
    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    inventory = home / "edition.jsonl"
    subprocess.run([sys.executable, "-B", LOOP / "edition_review.py", TABLE, "--pin", PIN,
                    "--history", inventory], cwd=home, env=env, check=True)

    def checkout(name):
        root = home / name
        subprocess.run(["git", "init", "-q", root], cwd=home, env=env, check=True)
        (root / ".itl").mkdir()
        (root / ".itl/project.toml").write_bytes((HERE / "project.toml").read_bytes())
        (root / "service").mkdir()
        return root / "service"

    def run(cwd, *args):
        return json.loads(subprocess.check_output([binary, *args, "--json"], cwd=cwd, env=env))

    def bind(cwd):
        subprocess.run([binary, "questions", "bind", "lines", inventory], cwd=cwd, env=env, check=True)

    rows = control()
    producer = checkout("publisher")
    bind(producer)
    run(producer, "questions", "fields", "--project", "lines", "--template", "edition", "final",
        "--expect", "true", "--draft", "word", "trial")
    saved = run(producer, "ask", "lines/word", "--draft", "trial", "--save", "first")
    answer = saved["results"][0]
    assert answer["roster"] == sorted(rows)
    assert all(answer["cases"][k]["value"] is row["final"] for k, row in rows.items())
    assert len(answer["unexpected_ids"]) == 27 and not answer["unresolved_ids"]
    packet = home / "prior.json"
    verified = run(producer, "questions", "verify", "first", "--pin", saved["saved"]["sha256"], "--export", packet)
    assert verified["exported"]["bytes"] == packet.stat().st_size
    source = ["--file", packet, "--pin", saved["saved"]["sha256"], "--inventory", inventory]
    inspect = ["questions", "fields", *source]
    failures = run(home, "questions", "verify", *source, "--members", "2")["roster"]["groups"][0]["ids"]
    assert failures == sorted(k for k, r in rows.items() if not r["final"])
    assert failures[-1] == "edition/pitch-947-Luna-plain"
    initial = home / "initial.json"
    initial.write_bytes(subprocess.check_output([binary, *inspect, "--template", "edition", "initial", "--expect", "true"],
                                               cwd=home, env=env))
    table = run(home, "questions", "challenge", *source, "--with", initial, "--roster")["roster"]
    expected = {}
    for k, row in sorted(rows.items()):
        expected.setdefault((row["final"], row["initial"]), []).append(k)
    assert table["size"] == len(rows)
    assert [(tuple(r["value"] for r in g["readings"]), g["ids"]) for g in table["groups"]] == list(expected.items())
    print("Final and initial", {pair: len(ids) for pair, ids in expected.items()})
    key = answer["unexpected_ids"][0]
    detail = run(home, *inspect, "--id", key)["detail"]
    assert key == "edition/pitch-029-Luna-named"
    assert detail["record"]["facts"]["after_required"] == 0
    assert detail["sources"]["repair/" + key]["source"] == f'edition:{rows[key]["line"]}#{PIN}'
    discovery = run(home, *inspect, "--values", "edition", "review", "--where", "initial", "true")
    counts = Counter(row["review"] for row in rows.values() if row["initial"])
    assert {v["value"]: v["count"] for v in discovery["discovery"]["values"]} == counts

    reader = checkout("reviewer")
    for name, extra in (("returned", []), ("single", ["--where", "required", "1"])):
        draft = ["--draft", "lines/" + name, "trial"]
        run(reader, *inspect, "--template", "edition", "review", "--where", "initial", "true",
            *extra, "--expect", '"return"', "--group-by", "model", *draft)
        result = run(reader, "questions", "challenge", *source, *draft, "--save", name, "--case",
                     "edition/pitch-011-Haiku-named")
        verified = run(reader, "questions", "verify", name, "--inventory", inventory,
                       "--pin", result["saved"]["sha256"], "--show")
        proposal = verified["report"]["results"][0]
        assert proposal["result_sha256"] == result["proposal"]["result_sha256"]
        selected = {k: r for k, r in rows.items() if r["initial"] and (not extra or r["required"] == 1)}
        assert proposal["roster"] == sorted(selected)
        assert set(proposal["excluded"]) == rows.keys() - selected.keys() and not proposal["unknown"]
        for k, row in selected.items():
            case = proposal["cases"][k]
            assert case["value"] == row["review"]
            assert case["state"] == ("expected" if row["review"] == "return" else "unexpected")
        groups = proposal["breakdown"]["groups"]
        assert {tuple(g["key"]) for g in groups} == {("Haiku",), ("Luna",)}
        for group in groups:
            model, = group["key"]
            ids = [k for k, row in selected.items() if row["model"] == model]
            assert group["ids"] == sorted(ids)
            n = sum(rows[k]["review"] == "return" for k in ids)
            assert group["counts"] == dict(expected=n, unexpected=len(ids)-n, unresolved=0)
            print(name, model, n, "returns among", len(ids), "passing drafts")
        if name == "returned":
            original = proposal
    assert not run(reader, "questions", "list")["catalog"]
    subprocess.run(["git", "apply", "-"], input=(HERE / "returns.patch").read_bytes(),
                   cwd=reader.parent, env=env, check=True)
    bind(reader)
    adopted = run(reader, "ask", "lines/returned")["results"][0]
    for field in ("cases", "roster", "excluded", "breakdown", "distribution"):
        assert adopted[field] == original[field]
    assert run(home, "questions", "verify", *source)["result_sha256"] == answer["result_sha256"]
    print("All", len(rows), "final tests checked. Adoption preserved every review and group.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
