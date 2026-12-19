"""Check every reported result against Witness's portable reader and the Duet table."""
from collections import Counter
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from project import ROOT, project

sys.path.insert(0, str(ROOT / "witness-study"))
import quick


def control():
    # Derive membership from the published selection, independently of parsing report IDs.
    index, reports = quick.load()
    with (ROOT / "duet-study/duet.csv").open() as stream:
        votes = list(csv.reader(stream))
    cases = {}
    states = {"exact": ("expected", "expected"), "substitution": ("expected", "unexpected"),
              "different count": ("unexpected", "unexpected"), "unclear": ("unresolved", "unresolved")}
    for story in index["cases"]:
        for i, (line, code) in enumerate(story["votes"], 1):
            assert votes[line-1][0] == f'duetbefore{i}-{int(story["id"][-4:])-1}'
            assert votes[line-1][2] == code
        truth = quick.ballot(story)
        panel = "duet.csv lines " + ",".join(str(line) for line, _ in story["votes"])
        for display, peer, copy, name in quick.reports(story):
            key = json.dumps([story["id"], peer, display], separators=(",", ":"))
            line, report = reports[name]
            code = report["code"]
            pair = cases.setdefault(key, [])
            assert len(pair) + 1 == copy
            pair.append((states[quick.result(truth, code)], name, f"witness.csv line {line}",
                         code, truth, panel, int(report["attempts"])))
    assert len(cases) == 216 and all(len(pair) == 2 for pair in cases.values())
    return cases


def check(binary, home):
    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    repo = home / "repo"
    subprocess.run(["git", "init", "-q", repo], cwd=home, env=env, check=True)
    service = repo / "service"
    service.mkdir()
    (repo / ".itl").mkdir()
    (repo / ".itl/project.toml").write_bytes((HERE / "project.toml").read_bytes())

    def run(*args, data=True):
        start = perf_counter()
        raw = subprocess.check_output([binary, *args, *(["--json"] if data else [])], cwd=service, env=env)
        print(*args[:2], round(1000 * (perf_counter() - start)), "ms", len(raw), "bytes")
        return json.loads(raw) if data else raw

    modules = home / "modules"
    modules.mkdir()
    for flag in ("--inference", "--questions"):
        run("python", flag, modules, data=False)
    sys.path.insert(0, str(modules))
    from itl_inference import Ledger
    from itl_questions import crossed, evaluate

    first, second = project(Ledger)
    cases = control()
    for h, slot in ((first, "default"), (second, "second")):
        path = home / (slot + ".jsonl")
        path.write_bytes(h.export())
        run("questions", "bind", "audit", path, "--input", slot, data=False)
    keys = ("--by", "story", "--by", "peer", "--by", "display")
    run("questions", "fields", "--project", "audit", "--template", "report", "total",
        "--matches", "references", "ballots", "total", *keys, "--draft", "totals", "trial")
    draft = run("ask", "audit/totals", "--draft", "trial", "--save", "private")
    subprocess.run(["git", "apply", "-"], input=(HERE / "review.patch").read_bytes(), cwd=repo, env=env, check=True)
    specs = [json.loads((repo / ".itl/projects/audit/questions" / (name + ".json")).read_bytes())
             for name in ("totals", "ballots")]
    for copy, h in enumerate((first, second)):
        for rule, spec in enumerate(specs):
            answer = evaluate(h, spec, {})
            assert answer["roster"] == sorted(cases)
            if copy == rule == 0:
                assert answer["cases"] == draft["results"][0]["cases"]
            for key, pair in cases.items():
                expected, name, source, code, truth, panel, _ = pair[copy]
                row = answer["cases"][key]
                assert row["state"] == expected[rule]
                record, = row["records"]
                assert (record["id"], record["source"]) == (name, source)
                assert record["compared_to"] == json.loads(key)[0]
                linked = answer["linked"][record["compared_to"]]
                assert linked["source"] == panel and linked["value"] == (truth if rule else truth.count("B"))
                if code == "?":
                    assert row["reason"] == "unclear report" and record["observed"] is None
                else:
                    assert record["observed"] == (code if rule else code.count("B"))
                assert h[name]["facts"]["sameInput"] == (pair[0][-1] == pair[1][-1])

    run("ask", "audit/totals", "--save", "counts")
    run("ask", "audit/ballots", "--input", "second", "--save", "choices")
    cmd = ("questions", "compare", "counts", "choices", "--cross")
    grid = run(*cmd)["crossed"]
    assert grid == crossed((first, specs[0], {}), (second, specs[1], {}))
    table, = grid["tables"]
    expected = {k: list(a[0] + b[0]) for k, (a, b) in cases.items()}
    assert {k: p["states"] for p in table["patterns"] for k in p["ids"]} == expected
    assert Counter(s.count("unresolved") for s in expected.values()) == {0: 202, 2: 12, 4: 2}
    summary = grid["expected_on_both"]
    assert (summary["left"], summary["right"]) == (41, 13)
    assert summary["among_left"] == dict(both=13, one=13, neither=15, unresolved=0, outside=0)
    focus = summary["examples"]["neither"]
    assert focus == '["story-0029","critic","late"]'
    cells = run(*cmd, "--case", focus)["crossed"]["cells"]
    assert [cell["case"]["records"][0]["observed"] for cell in cells] == [3, "BFFBBFFF"] * 2
    assert run("questions", "verify", "private", "--pin", draft["saved"]["sha256"])["pinned"]
    narrowed = [dict(s, question=dict(s["question"], where={"sameInput": True})) for s in specs]
    filtered = crossed((first, narrowed[0], {}), (second, narrowed[1], {}))
    assert all(c["size"] == 215 and c["excluded"] == 1 for c in filtered["cells"])
    assert filtered["expected_on_both"] == summary
    print("216 cases, 202 fully observed, 41 correct totals twice, 13 exact twice")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
