"""Check selected evidence, counts and classifications against Pelican's independent jury reader."""
from collections import Counter
from pathlib import Path
import sys
import tomllib
from unittest.mock import patch

ITL = Path(__file__).resolve().parents[1]
PROJECT = ITL / "projects/pelican"
LOOP = ITL.parent / "loops/pelican-swarm-benchmark"
sys.path[:0] = [str(ITL.parent / "engine/python"), str(PROJECT / "python"), str(LOOP)]
import jury_card
import project_jury
from itl_inference import decode, pin, require
from itl_questions import case_groups
from itl_support import Study, agreement_evidence, compare


def check(answer, cases, arms, removed, minimum):
    require(answer["roster"] == [c["id"] for c in cases], "different jury population or order")
    ids = []
    for line, case in enumerate(cases, 2):
        key = case["id"]
        row = answer["cases"][key]
        observations, gaps = {}, {}
        for model in jury_card.MODELS:
            for arm in arms:
                vote = case["votes"][model][arm]
                ref = key + "/" + model + "." + arm
                mark = vote["condition"]
                if model == removed:
                    ids.append(ref)
                    gaps[ref] = "withheld"
                    require(ref not in answer["citations"] and ref not in answer["gap_sources"],
                            f"withheld observation visible at {ref}")
                elif mark == "?":
                    gaps[ref] = "condition unknown"
                    require(answer["gap_sources"][ref] == f"votes.csv#L{line}/{model}.{arm}",
                            f"wrong gap source at {ref}")
                else:
                    observations[ref] = (model, mark)
                    require(answer["citations"][ref] == dict(value=mark, origin=model,
                            source=f"votes.csv#L{line}/{model}.{arm}"), f"wrong condition mark at {ref}")
        require(row["gaps"] == gaps and row["visible"] == list(observations), f"wrong gaps at {key}")
        values = {v for _, v in observations.values()}
        origins = {m for m, _ in observations.values()}
        if len(values) > 1:
            require(row["state"] == "unresolved" and row["reason"] == "conflicting observations",
                    f"missed disagreement at {key}")
        elif len(origins) < minimum:
            require(row["state"] == "unresolved" and row["reason"].startswith(f"{len(origins)} independent"),
                    f"wrong reader count at {key}")
        else:
            require(row["state"] == "determined" and values == {row["value"]}, f"wrong result at {key}")
    require(ids == answer["view"]["without"], "wrong withdrawal membership")


def check_sweep(study, baseline, cases, arms, removed, minimum):
    sweep = study.answer(without_origin=[removed] if removed else [], withdraw_each=True)
    require({k: v for k, v in sweep.items() if k != "impact"} == baseline, "wrong sweep baseline")
    expected, counts = {}, Counter()
    for case in cases:
        key = case["id"]
        marks = [(key + "/" + model + "." + arm, model, case["votes"][model][arm]["condition"])
                 for model in jury_card.MODELS if model != removed for arm in arms
                 if case["votes"][model][arm]["condition"] != "?"]

        def verdict(items):
            values = {mark for _, _, mark in items}
            origins = len({model for _, model, _ in items})
            if len(values) > 1:
                return dict(state="unresolved", reason="conflicting observations")
            if origins < minimum:
                noun = "source" if origins == 1 else "sources"
                return dict(state="unresolved", reason=f"{origins} independent {noun}, need {minimum}")
            return dict(state="determined", value=next(iter(values)), reason=None)

        before = verdict(marks)
        for ref, _, _ in marks:
            after = verdict([item for item in marks if item[0] != ref])
            supported = before["state"] == "determined"
            now = after["state"] == "determined"
            change = ("gained" if now else "unsupported") if not supported else (
                "lost" if not now else "retained" if before["value"] == after["value"] else "revised")
            counts[change] += 1
            expected[ref] = [dict(case=key, change=change, **after)]
    impact = sweep["impact"]
    require({t["without"]: t["cases"] for t in impact["trials"]} == expected
            and len(impact["trials"]) == len(expected), "wrong withdrawal trials")
    require(impact["counts"] == dict(counts) and impact["memberships"] == sum(counts.values()),
            "wrong withdrawal counts")
    return expected


def check_origins(study, full, outages, singles):
    table = study.origin_impact()
    require(table["view_sha256"] == full["view_sha256"], "different starting view")
    for origin, answer, trial in zip(jury_card.MODELS, outages, table["trials"], strict=True):
        require(origin == trial["origin"] and trial["records"] == len(answer["view"]["without"]),
                "wrong model or withdrawal count")
        counts, together = Counter(), Counter()
        for hit, key in zip(trial["cases"], full["roster"], strict=True):
            before, after = full["cases"][key], answer["cases"][key]
            ids = [ref for ref in before["inputs"] if after["gaps"].get(ref) == "withheld"]
            require(hit["case"] == key and hit["withdrawn"] == ids, f"different group at {key}")
            require(hit["after"] == {k: after[k] for k in ("state", "value", "reason") if k in after},
                    f"different judgment at {key}")
            was = before["state"] == "determined"
            now = after["state"] == "determined"
            change = ("retained" if now else "lost") if was else ("gained" if now else "unsupported")
            require(hit["change"] == change, f"different transition at {key}")
            counts[change] += 1
            if was != now:
                alone = [i for i in ids if i in singles and singles[i][0]["change"] == change]
                require(alone == hit["alone"], f"different single mark at {key}")
                if not alone:
                    together[change] += 1
        require(trial["counts"] == counts and trial["only_together"] == together, "different effects")
        print(origin, dict(counts), "missed by single withdrawals", dict(together))


def check_rereads(first, later, cases, minimum):
    """Enumerate disagreeing pairs directly from the public marks."""
    from itertools import combinations

    def classify(key, case, arms, answer):
        marks, gaps = {}, set()
        for model in jury_card.MODELS:
            for arm in arms:
                ref = key + "/" + model + "." + arm
                value = case["votes"][model][arm]["condition"]
                if value == "?":
                    gaps.add(ref)
                else:
                    marks[ref] = (model, value)
        within, between = {}, set()
        for a, b in combinations(marks, 2):
            (x, m), (y, n) = marks[a], marks[b]
            if m != n:
                if x == y:
                    within[x] = {a, b}
                else:
                    between.add(frozenset([a, b]))
        evidence = agreement_evidence(answer, key)
        origins = len({x for x, _ in marks.values()})
        require(evidence["origins"] == origins and evidence["minimum"] == minimum
                and evidence["unidentified"] is None and
                {x: set(pair) for x, pair in evidence["within"].items()} == within
                and (frozenset(evidence["between"]) in between if between else evidence["between"] is None),
                f"wrong conflicting pair at {key}")
        kinds = tuple(k for k, pairs in (("within", within), ("between", between)) if pairs)
        return ("conflict" if kinds else origins if origins < minimum else None), gaps, kinds

    total, reasons, gaps, changes = 0, [], [], {}
    for case in cases:
        key = case["id"]
        x, earlier, a = classify(key, case, ["real"], first)
        y, latest, b = classify(key, case, ["real", "duplicate"], later)
        if x is None or y is None:
            continue
        total += 1
        if x != y:
            reasons.append(key)
        if earlier != latest:
            gaps.append(key)
        if a != b:
            changes.setdefault((a, b), []).append(key)
    actual = compare(first, later)["uncertainty"]["unresolved"]
    require(actual == dict(both=total, reason_changed=reasons, gaps_changed=gaps, conflicts=[
        dict(before=list(a), after=list(b), ids=ids) for (a, b), ids in changes.items()]),
        "different diagnosis of unresolved pitches")
    print("Still unresolved", total, "changed reasons", len(reasons), "changed gaps", len(gaps),
          "conflict changes", {k: len(v) for k, v in changes.items()})


def check_work_lists(early, late, cases):
    """Distinguish another reading from dropping the second model requirement."""
    def mark(case, arms, minimum):
        observations = [(model, case["votes"][model][arm]["condition"])
                        for model in jury_card.MODELS for arm in arms]
        marks = {v for _, v in observations} - {"?"}
        if len(marks) > 1:
            return "conflicting observations"
        origins = len({m for m, v in observations if v != "?"})
        if origins < minimum:
            return f"{origins} independent source{'s' if origins != 1 else ''}, need {minimum}"
        return marks.pop()

    def check(left, right, before, after):
        expected = {}
        for case in cases:
            pair = (mark(case, *before), mark(case, *after))
            expected.setdefault(pair, []).append(case["id"])
        groups = case_groups(left, right)["groups"]
        actual = [(tuple(r.get("value", r.get("reason")) for r in g["readings"]), g["ids"]) for g in groups]
        require(actual == list(expected.items()), "jury work list differs from the marks")
        return dict(actual)

    first, both = ["real"], ["real", "duplicate"]
    gain = ("1 independent source, need 2", "Y")
    start = check(early[2], early[1], (first, 2), (first, 1))
    reread = check(early[2], late[2], (first, 2), (both, 2))
    relax = check(late[2], late[1], (both, 2), (both, 1))
    follow = check(early[1], late[1], (first, 1), (both, 1))
    # The guide's --members numbers refer to these exact comparisons.
    for groups, number in ((start, 4), (reread, 5), (relax, 3)):
        require(list(groups)[number - 1] == gain, "different Jury group number")

    require(len(start["Y", "Y"]) == 369 and len(start["Y", "Y"]) + len(start[gain]) == 411,
            "first-reading Y totals differ")
    provisional = set(start[gain])
    conflict = set(follow["Y", "conflicting observations"])
    result = {"Cite both": reread[gain], "Keep one": relax[gain],
              "Withdraw": sorted(provisional & conflict)}
    # Classify from the marks alone, including the unknowns of both models.
    direct = {name: [] for name in result}
    for case in cases:
        a, b = case["votes"]["Haiku"], case["votes"]["Luna"]
        if {a["real"]["condition"], b["real"]["condition"]} != {"Y", "?"}:
            continue
        marks = {votes[arm]["condition"] for votes in (a, b) for arm in both}
        if marks & {"N", "X"}:
            decision = "Withdraw"
        elif all(any(v[arm]["condition"] == "Y" for arm in both) for v in (a, b)):
            decision = "Cite both"
        else:
            decision = "Keep one"
        direct[decision].append(case["id"])
    require(result == direct and provisional == set().union(*direct.values()), "different provisional citations")
    require([len(ids) for ids in result.values()] == [12, 12, 18] and len(provisional) == 42,
            "changed provisional counts")
    require(reread[gain][0] == "pitch-013" and relax[gain][-1] == "pitch-935"
            and "pitch-048" not in provisional, "changed work lists")
    return result


def check_guide(lists, cases):
    guide = (PROJECT / "jury.md").read_text(encoding="utf-8")
    exercise = guide.split("## Which provisional citations survive a second reading?")[1]
    before, answer = exercise.split("<details>")
    require("Haiku.duplicate" not in before and "Luna.duplicate" not in before,
            "follow-up visible before the exercise")

    def link(key):
        number = int(key.removeprefix("pitch-"))
        return f"[{number:03}](../../../{project_jury.SOURCE.as_posix()}#L{number+1})"

    for decision, ids in lists.items():
        links = " · ".join(map(link, ids))
        require(f"| {decision} | {len(ids)} | {links} |" in answer, f"wrong list for {decision}")
    columns = "Haiku.real", "Luna.real", "Haiku.duplicate", "Luna.duplicate"
    require("| Pitch | " + " | ".join(columns) + " | Decision |" in answer, "wrong condition columns")
    for n, decision in [(20, "Cite both"), (17, "Keep one"), (75, "Withdraw")]:
        case = cases[n-1]
        marks = []
        for column in columns:
            model, arm = column.split(".")
            vote = case["votes"][model][arm]
            marks.append(vote["action"] + vote["condition"])
        label = "Keep only Luna" if decision == "Keep one" else decision
        require(case["id"] in lists[decision] and marks[:2] == ["Y?", "YY"] and marks[-1] == "YY"
                and f"| {link(case['id'])} | {' | '.join(marks)} | {label} |" in answer,
                f"wrong example or source at {n}")


def check_rotation(raw, scores, spec, early, original):
    """Only a test copy has a different pin. No real input bypasses the projector."""
    lines = [line.split(",") for line in raw.decode("ascii").splitlines()]
    column = lines[0].index("Haiku.duplicate")
    lines[17][column], lines[20][column], lines[75][column] = (
        lines[20][column], lines[75][column], lines[17][column])
    changed = ("\n".join(",".join(row) for row in lines) + "\n").encode("ascii")
    try:
        project_jury.project(changed)
    except ValueError as exc:
        require(str(exc) == "jury evidence changed", "unexpected pin refusal")
    else:
        raise ValueError("projector accepted changed votes")
    with patch.object(project_jury, "PIN", pin(changed)):
        h = project_jury.project(changed)
    _, data = jury_card.decode_rows(changed, scores)
    late = {}
    for minimum in (1, 2):
        late[minimum] = Study(h, dict(spec, rule=dict(type="agreement", minimum=minimum))).answer()
        check(late[minimum], data["cases"], ["real", "duplicate"], None, minimum)
    rotated = check_work_lists(early, late, data["cases"])
    moved = {"pitch-020": "pitch-017", "pitch-075": "pitch-020", "pitch-017": "pitch-075"}
    for name, ids in original.items():
        require(rotated[name] == sorted(moved.get(k, k) for k in ids), f"wrong rotation in {name}")


def verify():
    raw = (ITL.parent / project_jury.SOURCE).read_bytes()
    scores = (LOOP / "roundtable-study/scores.csv").read_bytes()
    _, control = jury_card.decode_rows(raw, scores)
    require(len(control["cases"]) == 950 and control["revision"] ==
            "713c317307b59919835e29a7b167187a53594a564e81f8e69bcaca6c8c41a898", "jury has changed")
    inputs = tomllib.loads((ITL / "project.toml").read_text())["projects"]["pelican"]["inputs"]
    spec = decode((PROJECT / "questions/condition.json").read_bytes())
    require(spec["rule"] == dict(type="agreement", minimum=1), "different catalog rule")
    early, late = {}, {}
    for name, size, arms in (("jury-sample", 20, ["real", "duplicate"]), ("jury-first", 950, ["real"]),
                             ("jury", 950, ["real", "duplicate"])):
        h = project_jury.project(raw, reread="duplicate" in arms, limit=size)
        require(h.revision == inputs[name]["sha256"], f"different {name} inventory")
        if name == "jury-sample":
            fixture = PROJECT / "fixtures" / inputs[name]["fixture"]
            require(h.export() == fixture.read_bytes() and spec["input"] == name, "wrong offline example")
        for minimum in (1, 2):
            study = Study(h, dict(spec, rule=dict(type="agreement", minimum=minimum)))
            require(study.origins() == dict.fromkeys(jury_card.MODELS, size * len(arms)), "wrong attribution")
            full = study.answer()
            if name == "jury-first":
                early[minimum] = full
            if name == "jury":
                late[minimum] = full
                check_rereads(early[minimum], full, control["cases"], minimum)
            outages = [study.answer(without_origin=[m]) for m in jury_card.MODELS]
            for answer, origin in zip([full, *outages], [None, *jury_card.MODELS], strict=True):
                check(answer, control["cases"][:size], arms, origin, minimum)
                if origin:
                    check_sweep(study, answer, control["cases"][:size], arms, origin, minimum)
                    recovery = study.recovery(without_origin=[origin])
                    for key, row in recovery["cases"].items():
                        target = full["cases"][key]
                        before = answer["cases"][key]
                        require(row["current"] == before and row["intact"] == target, f"different view at {key}")
                        if target["state"] == "determined":
                            need = int(before["state"] != "determined")
                            ids = [k for k in target["visible"] if k not in before["visible"]]
                            require(row["minimum"] == need and row["restore"] == ids[:need]
                                    and row["options"] == ([ids] if need else []), f"wrong options at {key}")
                        else:
                            require(row["restore"] is None and (row["status"] == "masked_conflict") ==
                                    (before["state"] == "determined"), f"missed intact conflict at {key}")
            singles = check_sweep(study, full, control["cases"][:size], arms, None, minimum)
            check_origins(study, full, outages, singles)
            require(study.answer() == full, "withdrawal persisted")
            print(name, minimum, "intact, without Haiku, without Luna",
                  [a["counts"].get("determined", 0) for a in (full, *outages)])
            if name == "jury-sample" and minimum == 1:
                luna, haiku = outages
                delta = compare(haiku, luna)
                require(len(delta["both"]) == 13 and len(delta["different_values"]) == 7
                        and haiku["cases"]["pitch-002"]["value"] == "X"
                        and luna["cases"]["pitch-002"]["value"] == "Y"
                        and compare(full, haiku)["lost"] == ["pitch-017"], "changed counterexamples")
    lists = check_work_lists(early, late, control["cases"])
    check_guide(lists, control["cases"])
    check_rotation(raw, scores, spec, early, lists)
    extra, fewer = lists["Cite both"], lists["Keep one"]
    print("New Y from another reading", len(extra), "from accepting one model", len(fewer), "in common", 0)
    for name, keys in lists.items():
        print(name, len(keys), *keys)


if __name__ == "__main__":
    verify()
