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


def check_assignments(raw, h, answer, spec):
    """Reconstruct the panels from the public columns, independent of the projected links."""
    from itl_questions import QuestionIndex

    lines = list(csv.DictReader(raw.decode("ascii").splitlines()))
    pitch = next(iter(lines[0]))
    records = {int(row[pitch]): (n, row) for n, row in enumerate(lines, 2)}
    order = Random(594782).sample(range(1, 951), 380)
    assert sorted(order) == list(records)
    index = QuestionIndex(h)
    index.add("assignment", spec)
    selected = set()
    for desk in range(160):
        model = ("Haiku", "Luna")[desk % 2]
        candidates = order[desk * 380 // 160:(desk + 1) * 380 // 160]

        def differs(i):
            row = records[i][1]
            return row[model + ".bundled"].split(".")[1] != row[model + ".separate"].split(".")[1]

        chosen = next((i for i in candidates if differs(i)), candidates[0])
        selected.add(chosen)
        assert [i for i in candidates if records[i][1]["asked"] != "-"] == [chosen]
        assert [i for i in candidates if records[i][1]["chair"] != "-"] == [chosen]
        key = f"pitch-{chosen:03}"
        target = "chair/" + key
        source = f"desk/{desk}"
        line, _ = records[chosen]
        case = answer["cases"][target]
        record, = case["records"]
        assert case["value"] is True and record["observed"] == key
        assert record["source"] == f"access:{line}#{TABLE}"
        assert record["compared_to"] == source and answer["linked"][source]["value"] == key
        assert index.lookup(source)["studies"]["assignment"]["consulted_by"] == [target]
        for i in candidates:
            result = index.lookup(f"sample/pitch-{i:03}")
            assert result["occurrences"] == 10
            study = result["studies"]["assignment"]
            hit, = study["matches"]
            assert hit["case"] == target and hit["group"] == [model]
            assert not hit["direct"] and hit["path"] == "reached" and not study["consulted_by"]
            nodes = result["routes"]["nodes"]
            assert nodes[target]["bypass"]["link"][1] == source
            assert nodes[source]["bypass"]["link"][1] == f"access/pitch-{i:03}-{model}-bundled"
    assert len(selected) == len(answer["cases"]) == 160
    print("380 candidates reached 160 chair records · 220 candidates had no panel of their own")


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

    packet = ("--file", file.with_name("skip.json"), "--pin", narrow["saved"]["sha256"], "--inventory", inventory)
    lookup = run("questions", "where", "sample/pitch-782", *packet, cwd=home)["lookup"]
    hits = lookup["studies"]["readers/skip-closed"]["matches"]
    assert lookup["occurrences"] == 10 and len(hits) == 4
    for hit in hits:
        assert hit["eligibility"] == hit["pairs"][0]["state"] == "excluded"
        assert lookup["routes"]["nodes"][hit["record"]["id"]]["source"] == f"access:310#{TABLE}"
    assert [hit["record"]["context"]["request"] for hit in hits if hit["arm"] == "separate"] == ["invalid", "author"]

    label = "readers/assignment"
    draft = run(*fields, "--template", "chair", "case", "--matches", "uses", "panel assignment", "case",
                "--group-by", "model", "--draft", "assignment", "trial")
    saved = run("ask", label, "--draft", "trial", "--save", "assignments")
    Path(draft["created"]).unlink()
    packet = ("--file", file.with_name("assignments.json"), "--pin", saved["saved"]["sha256"], "--inventory", inventory)
    result = run("questions", "where", "sample/pitch-572", *packet, cwd=home)
    study = result["lookup"]["studies"][label]
    assert not study["consulted_by"] and [m["case"] for m in study["matches"]] == ["chair/pitch-782"]
    assert run("questions", "where", "sample/pitch-572", "--answer", "assignments")["lookup"] == result["lookup"]

    patch = (HERE / "assignment.patch").read_bytes()
    subprocess.run(["git", "apply", "-"], input=patch, env=env, cwd=repo, check=True)
    spec = json.loads((repo / draft["target"]).read_bytes())
    adopted = run("ask", label)["results"][0]
    assert adopted["cases"] == saved["results"][0]["cases"]
    check_assignments(raw, h, adopted, spec)

    # Change only the first mark on a later candidate at desk 111.
    # The header's parent scorecard, candidate order and first difference
    # still require pitch 782, so the public chair columns stay valid.
    lines = raw.splitlines(keepends=True)
    assert lines[227].startswith(b"572,")
    lines[227] = lines[227].replace(b"direct.YY.1,skip.YY.2,-,-", b"direct.NY.1,skip.YY.2,-,-")
    altered = b"".join(lines)
    assert sha256(altered).hexdigest() == "06330d8dcb0cb9791e54fb55123652752a988ed46a65bf7251f808e3a578099e"
    newer, _ = decode_rows(altered, (LOOP / "roundtable-study/scores.csv").read_bytes())
    second = home / "second.jsonl"
    second.write_bytes(newer.export())
    config = repo / ".itl/project.toml"
    config.write_bytes(manifest + (f'\n[projects.readers.inputs.simulation]\nsource="scenario"\n'
                                   f'sha256="{newer.revision}"\n').encode())
    run("questions", "bind", "readers", second, "--input", "simulation", data=False)
    run("ask", label, "--save", "original")
    run("ask", label, "--input", "simulation", "--save", "simulated")
    cmd = ("questions", "compare", "original", "simulated")
    plain = run(*cmd)["comparison"]
    assert len(plain["citation_only"]) == 160 and not plain["changed"]
    target = "chair/pitch-782"
    changed_id = "access/pitch-572-Luna-bundled"
    scan = run(*cmd, "--upstream")
    assert "details" not in scan["comparison"] and not scan["comparison"]["changed"]
    assert scan["upstream"]["changed"] == {target: dict(record=changed_id, distance=2)}
    assert scan["upstream"]["citation_only"] == [k for k in plain["citation_only"] if k != target]
    focused = run(*cmd, "--case", target, "--upstream")
    assert "details" not in focused["comparison"]
    for side in ("before", "after"):
        assert focused["case"][side]["value"] is True
    upstream = focused["case"]["upstream"]
    assert "values" not in upstream
    values = run(*cmd, "--case", target, "--upstream", "--values-for", changed_id)["case"]["upstream"]["values"]
    assert values == dict(record=changed_id, before=dict(facts=dict(action="Y", verdict="Y"), gaps={}),
                          after=dict(facts=dict(action="N", verdict="N"), gaps={}))
    assert upstream["changed"] == {changed_id: {"facts": ["action", "verdict"]}}
    assert not upstream["entered"] and not upstream["left"]
    for side, table in (("before", raw), ("after", altered)):
        nodes = upstream[side]["nodes"]
        assert len(nodes) == 11 and nodes[changed_id]["toward"]["id"] == "desk/111"
        assert nodes["desk/111"]["toward"]["id"] == target
        assert nodes[changed_id]["source"] == "access:228#" + sha256(table).hexdigest()
        assert nodes[target]["source"] == "access:310#" + sha256(table).hexdigest()
    assert not run(*cmd, "--case", "chair/pitch-001", "--upstream")["case"]["upstream"]["changed"]
    config.write_bytes(manifest)
    assert run("questions", "verify", "original")["result_sha256"] == adopted["result_sha256"]

    # A separate simulated projection crosses one link and loses another.
    changed = type(h)()
    for record in h.rows():
        if record["id"] == "chair/pitch-001":
            record["links"][0][1] = "desk/111"
        if record["id"] == "chair/pitch-782":
            record["links"].clear()
        changed.add(**record)
    simulation = home / "simulation.jsonl"
    simulation.write_bytes(changed.export())
    bad = subprocess.run([binary, "questions", "where", "desk/111", *packet[:-1], simulation],
                         cwd=home, env=env, capture_output=True)
    assert bad.returncode == 2 and b"pin mismatch" in bad.stderr and not bad.stdout
    config = repo / ".itl/project.toml"
    config.write_bytes(manifest.replace(h.revision.encode(), changed.revision.encode()))
    run("questions", "bind", "readers", simulation, "--replace", data=False)
    later = run("ask", label)["results"][0]
    assert later["unexpected_ids"] == ["chair/pitch-001"] and later["unresolved_ids"] == ["chair/pitch-782"]
    assert later["cases"]["chair/pitch-782"]["reason"] == "no matching link"
    then = run("questions", "where", "desk/111", "--answer", "assignments", "--inventory", inventory)
    assert then["lookup"]["studies"][label]["consulted_by"] == ["chair/pitch-782"]
    config.write_bytes(manifest)
    run("questions", "bind", "readers", inventory, "--replace", data=False)
    assert run("ask", label)["results"][0]["result_sha256"] == adopted["result_sha256"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    with TemporaryDirectory() as folder:
        verify(Path(sys.argv[1]).resolve(), Path(folder))
