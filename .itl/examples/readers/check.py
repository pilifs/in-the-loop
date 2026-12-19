"""Exercise the installed question against the public Access table and its original reader."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import tomllib

HERE = Path(__file__).resolve().parent
LOOP = HERE.parents[2] / "loops/pelican-swarm-benchmark"
TABLE = "95168211d0485541f5e85ecea089d274097669c092d5f17b72873310d1526e4a"
ARMS = ("bundled", "separate")


def expected(raw, arms=ARMS):
    # Independent of the projected fields, pairs and sample membership.
    header, *rows = csv.reader(raw.decode("ascii").splitlines())
    ranks = {i+1: j for j, i in enumerate(Random(594782).sample(range(950), 380))}
    assert [int(row[0]) for row in rows] == sorted(ranks)
    for line, row in enumerate(rows, 2):
        pitch = int(row[0])
        for k, model in enumerate(("Haiku", "Luna")):
            first = ("peer", "author")[(ranks[pitch] + k) % 2]
            case = f"pitch-{pitch:03}"
            key = json.dumps([case, model], separators=(",", ":"))
            for arm in arms:
                request, marks, _ = row[header.index(model + "." + arm)].split(".")
                verdict = "N" if "N" in marks else "Y" if marks in ("YY", "YX") else None
                shown = request if request in ("peer", "author") else "none"
                yield key, arm, first, f"access/{case}-{model}-{arm}", line, dict(
                    verdict=verdict, shown=shown, request=request)


def check(rows, answer, menu=None, condition=None):
    measure = answer["measure"]
    cases = {}
    membership = {}
    for key, arm, first, obs, line, values in rows:
        if menu and menu != first:
            continue
        record, = answer["cases"][key][arm]
        assert record["id"] == obs and record["value"] == values[measure], (key, line, measure)
        if values[measure] is None:
            assert record["gap"] == "unclear or unreadable"
        if condition and arm == "separate":
            field, value = condition
            assert record["context"] == {field: values[field]}
            membership[key] = "eligible" if values[field] == value else "excluded"
        cases.setdefault(key, []).append(values[measure])
    assert answer["roster"] == sorted(cases) and not answer["unknown"]
    pair, = answer["pairs"]
    assert (pair["left"], pair["right"]) == (("separate", "closed") if condition else ARMS)
    if condition:
        assert answer["eligibility"]["states"] == membership
        assert Counter(answer["eligibility"]["counts"]) == Counter(membership.values())
    totals = Counter()
    for key, values in cases.items():
        if membership.get(key) == "excluded":
            continue
        a, b = values
        state = "unresolved" if None in values else "same" if a == b else "changed"
        assert key in pair[state + "_ids"]
        totals[state] += 1
    assert all(totals[s] == pair[s] for s in ("same", "changed", "unresolved"))
    print(measure, condition or menu or "both orders", dict(totals))
    return set(pair["changed_ids"])


def verify(binary, home):
    sys.path.insert(0, str(LOOP))
    from access_review import decode_rows
    raw = (LOOP / "access-study/ratings.csv").read_bytes()
    assert sha256(raw).hexdigest() == TABLE
    h, _ = decode_rows(raw, (LOOP / "roundtable-study/scores.csv").read_bytes())
    manifest = (HERE / "project.toml").read_bytes()
    assert h.revision == tomllib.loads(manifest.decode())["projects"]["readers"]["sha256"]
    rows = list(expected(raw))
    for _, _, _, obs, line, _ in rows:
        assert h[obs]["source"] == f"access:{line}#{TABLE}"
    inventory = home / "ratings.jsonl"
    inventory.write_bytes(h.export())
    print(len(h), "records", inventory.stat().st_size, "bytes", h.revision)

    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL="/dev/null")
    repo = home / "project"
    service = repo / "service"
    service.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", repo], cwd=home, env=env, check=True)
    (repo / ".itl").mkdir()
    (repo / ".itl/project.toml").write_bytes(manifest)

    def run(*args, cwd=service, data=True):
        start = perf_counter()
        wire = subprocess.check_output([binary, *args, *(["--json"] if data else [])], cwd=cwd, env=env)
        print(args[:2], round(1000*(perf_counter()-start)), "ms", len(wire), "bytes")
        return json.loads(wire) if data else wire

    run("questions", "bind", "readers", inventory, data=False)
    fields = ("questions", "fields", "--project", "readers")
    counts = run(*fields, "--values", "access", "arm", "--where", "first", '"peer"')["discovery"]
    assert [v["value"] for v in counts["values"]] == list(ARMS)
    assert [v["count"] for v in counts["values"]] == [380, 380] and counts["unknown"] == 2280
    label = "readers/access-pair"
    options = (*fields, "--template", "access", "verdict", "--by", "case", "--pair", "arm", *ARMS, "--also", "shown")
    mixed = run(*options, "--draft", "mixed", "trial")
    assert mixed["preview"]["duplicates"] == mixed["preview"]["cases"] == 380
    assert "model" in mixed["preview"]["distinct_fields"]
    template = (*options, "--by", "model")
    draft = run(*template, "--draft", "access-pair", "trial")
    assert draft["preview"]["cases"] == 760 and not draft["preview"]["duplicates"]
    original = run("ask", label, "--draft", "trial", "--save", "verdict")
    before = check(rows, original["results"][0])
    patch = run("questions", "diff", label, "trial", data=False)
    assert patch == (HERE / "access-pair.patch").read_bytes()
    subprocess.run(["git", "apply", "-"], input=patch, env=env, cwd=repo, check=True)
    Path(draft["created"]).unlink()
    after = check(rows, run("ask", label, "--measure", "shown", "--save", "shown")["results"][0])
    pair, = run("questions", "compare", "verdict", "shown")["comparison"]["pairs"]
    assert set(pair["both_different"]) == before & after and len(before & after) == 26
    assert len(pair["became_equal"]) == 91 and len(pair["became_different"]) == 73
    for menu in ("peer", "author"):
        proposal = home / (menu + ".json")
        proposal.write_bytes(run(*template, "--where", "first", json.dumps(menu), data=False))
        response = run("questions", "challenge", "verdict", "--with", proposal)
        check(rows, response["proposal"], menu)
        assert len(response["comparison"]["removed"]) == 380
    file = Path(run("questions", "inspect")["paths"]["answers"]) / "verdict.json"
    result = run("questions", "verify", "--file", file, "--pin", original["saved"]["sha256"],
                 "--inventory", inventory, cwd=home)
    assert result["result_sha256"] == original["results"][0]["result_sha256"]
    print(file.stat().st_size, "answer bytes · 26 common disagreements · detached replay matched")

    arms = ("separate", "closed")
    rows = list(expected(raw, arms))
    for _, _, _, obs, line, _ in rows:
        assert h[obs]["source"] == f"access:{line}#{TABLE}"
    template = (*fields, "--template", "access", "verdict", "--by", "case", "--by", "model",
                "--pair", "arm", *arms, "--when", "separate")
    draft = run(*template, "request", '"skip"', "--draft", "skip-closed", "trial")
    assert draft["preview"]["eligibility"] == dict(eligible=632, excluded=128, unknown=0)
    patch = run("questions", "diff", "readers/skip-closed", "trial", data=False)
    assert patch == (HERE / "skip-closed.patch").read_bytes()
    subprocess.run(["git", "apply", "-"], input=patch, env=env, cwd=repo, check=True)
    Path(draft["created"]).unlink()
    narrow = run("ask", "readers/skip-closed", "--save", "skip")
    before = check(rows, narrow["results"][0], condition=("request", "skip"))
    proposal = home / "none.json"
    proposal.write_bytes(run(*template, "shown", '"none"', data=False))
    result = run("questions", "challenge", "skip", "--with", proposal)
    after = check(rows, result["proposal"], condition=("shown", "none"))
    pair, = result["comparison"]["pairs"]
    assert pair["entered"]["changed"] == sorted(after - before) == [
        f'["pitch-{n}","Haiku"]' for n in (782, 827, 847)]
    assert (len(before), len(after), len(pair["entered"]["unresolved"])) == (59, 62, 2)
    assert not any(pair[k] for k in ("gained", "lost", "became_different", "became_equal"))
    verified = run("questions", "verify", "--file", file.with_name("skip.json"), "--pin", narrow["saved"]["sha256"],
                   "--inventory", inventory, cwd=home)
    assert verified["result_sha256"] == narrow["results"][0]["result_sha256"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as folder:
        verify(Path(sys.argv[1]).resolve(), Path(folder))
