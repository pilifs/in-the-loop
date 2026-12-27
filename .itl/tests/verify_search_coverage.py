"""Offline checks for the two invented decisions. Reads only this exercise's four inputs."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "examples/search-coverage"
REGISTER = "4fe5579b3f2b6fb1c1f1b050c09c04c3d4f620baf56c7632116e6bb90a1b204b"
READING = "16fef7a1eb7798017fa63065254bf10f422c3c573e6fc8379dd1d72257484bf4"
HISTORY = "5c6d8fa3f9b8f08d8f21e403dcdf4f4c5d239952960dac1daef707c5592ff468"


def scheduled(version):
    if version <= 80:
        return f"pair-{(version + 1) // 2}"
    return "last" if version >= 6581 else f"single-{version}"


def coverage(register, rows):
    if not register:
        raise ValueError("need the independent register")
    excluded = set(register["calibration"])
    eligible = set(range(register["first"], register["last"] + 1)) - excluded
    counts = Counter(row["version"] for row in rows)
    colours = defaultdict(set)
    for row in rows:
        v = row["version"]
        if v in eligible and row.get("input") == scheduled(v) and row.get("colour") in ("red", "green", "amber"):
            colours[v].add(row["colour"])
    known = {v: next(iter(values)) for v, values in colours.items() if len(values) == 1}
    hits = {v for v, colour in known.items() if colour == "red"}
    matched, changed, missing, outside = set(), set(), set(), set()
    for pair, (a, b) in enumerate(register["pairs"], 1):
        if excluded.intersection((a, b)):
            outside.add(pair)
        elif a not in known or b not in known or scheduled(a) != scheduled(b):
            missing.add(pair)
        elif known[a] == known[b]:
            matched.add(pair)
        else:
            changed.add(pair)
    return dict(seen=set(counts), copies=sum(counts.values()) - len(counts),
                absent=eligible - counts.keys(), unreadable=(eligible & counts.keys()) - known.keys(),
                clear=known.keys() - hits, red=hits, excluded=excluded,
                same=matched, changed=changed, missing=missing, outside=outside)


def check_lamps():
    raw = (HERE / "register.json").read_bytes()
    assert sha256(raw).hexdigest() == REGISTER
    register = json.loads(raw)
    # The inventories are generated separately from the organizer's expected population.
    summaries = [dict(version=v, complete=True) for v in range(1, 110)]
    originals = [dict(version=v, input=scheduled(v), colour="amber" if 41 <= v <= 80 else "green")
                 for v in range(1, 6582)]
    groups = [originals[i::109] for i in range(109)]
    packs = [group + groups[i - 1][:2] for i, group in enumerate(groups)]
    rows = [row for pack in packs for row in pack]
    assert packs[0][0] == packs[1][-2] and packs[0][0]["version"] == 1
    assert len(summaries) == len(packs) == 109 and len(rows) == 6799
    counts = Counter(r["version"] for r in rows)
    assert {v for v, n in counts.items() if n == 2} == set(range(1, 219))
    assert Counter(r["colour"] for r in originals) == {"green": 6541, "amber": 40}
    a, b = (coverage(register, source) for source in (summaries, rows))
    assert not a["red"] and not b["red"] and len(a["seen"] & b["seen"]) == 109
    assert a["unreadable"] == set(range(1, 110)) and a["absent"] == set(range(110, 6583))
    assert not a["clear"] and a["missing"] == set(range(1, 42))
    assert b["seen"] == b["clear"] == set(range(1, 6582)) and b["copies"] == 218
    assert b["absent"] == {6582} and not b["unreadable"]
    assert b["same"] == set(range(1, 41)) and b["missing"] == {41} and not b["changed"]
    assert a["excluded"] == b["excluded"] == {6583} and a["outside"] == b["outside"] == {42}
    pooled = coverage(register, summaries + rows)
    assert pooled["clear"] == b["clear"] and pooled["missing"] == {41}
    rejects(lambda: coverage(None, rows))

    edited = [dict(r, colour="amber") if r["version"] == 2 else r for r in rows]
    shift = coverage(register, edited)
    assert shift["clear"] == b["clear"] and shift["changed"] == {1}
    assert shift["same"] == b["same"] - {1} and shift["missing"] == {41}
    # One conflicting copy cannot silently replace the original.
    conflict = coverage(register, rows + [dict(rows[0], colour="red")])
    assert conflict["unreadable"] == {1} and conflict["missing"] == {1, 41}

    hidden = dict(version=6582, input="last", colour="red")
    blind = coverage(register, summaries + [dict(version=6582, complete=True)])
    opened = coverage(register, rows + [hidden])
    assert not blind["red"] and 6582 in blind["unreadable"]
    assert opened["red"] == {6582} and opened["changed"] == {41} and not opened["missing"]
    print("Summaries clear", len(a["clear"]), "versions. Packs clear", len(b["clear"]), "and", len(b["same"]), "pairs.")
    print("After opening the control, red versions", sorted(opened["red"]), "changed pairs", sorted(opened["changed"]))


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def judge(raw, pin, binding, prediction, checker):
    if sha256(raw).hexdigest() != pin:
        raise ValueError("reading differs from pin")
    saved = json.loads(raw)
    if (digest(saved.get("input")) != digest(binding) or saved.get("complete") is not True
            or type(saved.get("display")) is not int):
        raise ValueError("different or incomplete observation")
    if checker["rule"] != "absolute difference":
        raise ValueError("unknown checker")
    return "match" if abs(saved["display"] - prediction["total"]) <= checker["maximum"] else "mismatch"


def check_counter():
    binding = dict(counter="A", procedure=1, trays=[3, 4])
    raw = (HERE / "reading.json").read_bytes()
    history = (HERE / "judgments.json").read_bytes()
    assert sha256(history).hexdigest() == HISTORY
    first, second = json.loads(history)
    assert first["previousSha256"] is None and second["previousSha256"] == digest(first)
    assert json.loads(raw)["time"] < first["time"] < second["time"]
    for row in (first, second):
        assert row["reason"] and row["observationSha256"] == READING
        assert row["inputSha256"] == digest(binding)
        for field in ("prediction", "checker"):
            assert row[field + "Sha256"] == digest(row[field])
        assert judge(raw, READING, binding, row["prediction"], row["checker"]) == row["judgment"]
    assert first["predictionSha256"] != second["predictionSha256"]
    assert first["checkerSha256"] == second["checkerSha256"]
    # The registration supplies the expected total independently of the display.
    assert second["prediction"]["total"] == sum(binding["trays"])
    assert (first["judgment"], second["judgment"]) == ("mismatch", "match")
    exact = first["checker"]
    assert judge(raw, READING, binding, {"total": 8}, exact) == "mismatch"
    tolerant = dict(exact, maximum=4)
    assert digest(tolerant) != first["checkerSha256"]
    assert judge(raw, READING, binding, first["prediction"], tolerant) == "match"
    for other in (dict(binding, trays=[4, 4]), dict(binding, counter="B"), dict(binding, procedure=2)):
        rejects(lambda: judge(raw, READING, other, second["prediction"], exact))
    rejects(lambda: judge(raw + b" ", READING, binding, second["prediction"], exact))
    for partial in (dict(input=binding, complete=True), dict(complete=True, display=7),
                    dict(input=binding, complete=False, display=7)):
        # Even a pin for this exact incomplete copy cannot supply the missing fact.
        incomplete = json.dumps(partial).encode()
        rejects(lambda: judge(incomplete, sha256(incomplete).hexdigest(), binding, second["prediction"], exact))
    print("One pinned display, two judgments", first["judgment"], "then", second["judgment"])


def rejects(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("accepted unsupported evidence")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable checks.")
    check_lamps()
    check_counter()
