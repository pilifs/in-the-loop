"""Check selected evidence, counts and classifications against Pelican's independent jury reader."""
from collections import Counter
from pathlib import Path
import sys
import tomllib

ITL = Path(__file__).resolve().parents[1]
PROJECT = ITL / "projects/pelican"
LOOP = ITL.parent / "loops/pelican-swarm-benchmark"
sys.path[:0] = [str(ITL.parent / "engine/python"), str(PROJECT / "python"), str(LOOP)]
import jury_card
import project_jury
from itl_inference import decode, require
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


def check_work_lists(first, twice, relaxed, cases):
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
        return expected["1 independent source, need 2", "Y"]

    once = (["real"], 2)
    both = (["real", "duplicate"], 2)
    extra = check(first, twice, once, both)
    fewer = check(twice, relaxed, both, (both[0], 1))
    require(len(extra) == len(fewer) == 12 and set(extra).isdisjoint(fewer)
            and extra[0] == "pitch-013" and fewer[-1] == "pitch-935", "changed work lists")
    print("New Y from another reading", len(extra), "from accepting one model", len(fewer), "in common", 0)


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
    check_work_lists(early[2], late[2], late[1], control["cases"])


if __name__ == "__main__":
    verify()
