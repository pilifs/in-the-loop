"""Check every single-vote withdrawal against the independent completion calculation."""
import csv
from itertools import combinations, product
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / ".itl/projects/pelican"
sys.path[:0] = [str(ROOT / "engine/python"), str(PROJECT / "python"),
                str(ROOT / "briefs/artifacts/getintheloop-questions-north-star/checks")]
import project_votes
import reference
from itl_inference import Ledger, decode, require
from itl_questions import QuestionIndex, challenge, crossed
from itl_support import Study, compare_thresholds, impact_breakdown, threshold_bounds


def check_gap(spec):
    # A malformed code must not count as TAKE or as a known vote.
    h = Ledger()
    for i, code in enumerate(("KEEP", "TAKE", "?")):
        project_votes.vote(h, i, {"id": f"sample-{i}", "code": code})
    key = "story-0423/repeat"
    h.add(key, "case", "synthetic", facts={"groups": {"votes": ["0", "1", "2"]}}, mode="derived")
    case = Study(h, spec).answer()["cases"][key]
    require(case["state"] == "unresolved" and case["visible"] == ["0", "1"]
            and case["reason"] and case["possible"] == ["critic", "defender"],
            "unrecognized vote disappeared or decided the ballot")


def check_roles(h, plans, rows, study, minimum):
    # Identify the role from the original CSV ID, independently of link
    # labels and of the order chosen for each inventory's requirements.
    groups = {}
    for key, ids in plans.items():
        for line in ids:
            arm, role, story = re.fullmatch(
                r"areserve(plain|repeat|swap)(left|right|chair)0-([0-9]+)", rows[line]["id"]).groups()
            require(key == f"story-{int(story) + 1:04d}/{arm}", f"wrong voter at {line}")
            visible = sum(rows[n]["code"] == "KEEP" for n in ids if n != line)
            possible = {visible + fill >= minimum for fill in (0, 1)}
            effect = "lost" if len(possible) == 2 else "retained"
            before = visible + (rows[line]["code"] == "KEEP") >= minimum
            groups.setdefault((arm, role), {})[key, line] = (effect, before)
    table = impact_breakdown(h, study.answer(withdraw_each=True), group_by=["arm"], by_link="uses")
    require(not table["untested"] and not table["gaps"], "missing opening or arm")
    for group in table["groups"]:
        arm, (role,) = group["key"]
        expected = groups.pop((arm, role))
        lost = [met for effect, met in expected.values() if effect == "lost"]
        require(group["records"] == len(expected) == 54 and sum(group["counts"].values()) == len(expected)
                and group["lost_threshold"] == {"met": sum(lost), "below": len(lost) - sum(lost)}
                and {tuple(pair): change for change, pairs in group["pairs"].items() for pair in pairs}
                == {pair: result[0] for pair, result in expected.items()}, f"different trials at {arm}/{role}")
    require(not groups, "missed voter roles")


def check_thresholds(h, openings, winner):
    # Read the vote codes again from the CSV checked by reference.pelican.
    # Do not use the reported slot to decide either test.
    with (ROOT / "loops/pelican-swarm-benchmark/reserve-study/reserve.csv").open() as stream:
        next(stream)
        rows = {str(n): row for n, row in enumerate(csv.DictReader(stream), 3)}
        codes = {n: row["code"] for n, row in rows.items()}
    plans = {r["id"]: list(map(str, r["facts"]["vote_lines"])) for r in openings.rows()}
    strict = dict(winner, title="Unanimous?", assumptions="All three must say KEEP.",
                  rule=dict(winner["rule"], minimum=3, outcomes=["met", "below"]))
    studies = [Study(h, spec) for spec in (winner, strict)]
    for minimum, study in enumerate(studies, 2):
        check_roles(h, plans, rows, study, minimum)
    cross = crossed((h, winner, {}), (h, strict, dict(without=["1326"])))
    require(cross["thresholds"]["masked"] == ["story-0423/repeat"], "missed the effect of the withdrawal")
    # The openings share no vote lines. Hide the same position on each
    # ballot at once to check all 486 single omissions in three passes.
    views = [[], ["1326"], *[[ids[i] for ids in plans.values()] for i in range(3)]]
    for i, hidden in enumerate(views):
        answers = [study.answer(without=hidden) for study in studies]
        delta = compare_thresholds(*answers)
        if i < 2:
            require(delta == cross["thresholds"]["by_question"][i], "wrong fixed evidence comparison")
        expected = {key: [] for key in ("met_only_left", "determined_only_left", "determined_only_right",
                                        "same_result_new_label")}
        for key, ids in plans.items():
            visible = [codes[n] for n in ids if n not in hidden]
            totals = {visible.count("KEEP") + rest.count("KEEP")
                      for rest in product(("KEEP", "TAKE"), repeat=3 - len(visible))}
            results = []
            for answer, minimum in zip(answers, (2, 3)):
                possible = {total >= minimum for total in totals}
                met = possible.pop() if len(possible) == 1 else None
                results.append(met)
                require(threshold_bounds(answer, key) == dict(choice="KEEP", minimum=minimum,
                        lower=min(totals), upper=max(totals), met=met), f"wrong count range for {key}")
                value = None if met is None else answer["rule"]["outcomes"][0 if met else 1]
                require(answer["cases"][key].get("value") == value, f"wrong outcome at {key}")
            left, right = results
            if left is not None and right is not None:
                expected["same_result_new_label" if left == right else "met_only_left"].append(key)
            elif left is not right:
                expected["determined_only_left" if right is None else "determined_only_right"].append(key)
        require(all(delta[k] == v for k, v in expected.items()) and not delta["met_only_right"]
                and not delta["same_label_new_result"], f"wrong threshold changes in view {i}")
    print("Reserve · two votes vs unanimity checked on both views and all single omissions")


def verify():
    settings = tomllib.loads((ROOT / ".itl/project.toml").read_text())["projects"]["pelican"]["inputs"]["votes"]
    h = project_votes.project()
    require(h.revision == settings["sha256"]
            and h.export() == (PROJECT / "fixtures" / settings["fixture"]).read_bytes(),
            "votes differ from the original ballots")
    winner_spec = decode((PROJECT / "questions/winner.json").read_bytes())
    winner = Study(h, winner_spec)
    tally_spec = decode((PROJECT / "questions/tally.json").read_bytes())
    tally = Study(h, tally_spec)
    index = QuestionIndex(h)
    index.add("tally", tally_spec)
    index.add("winner", winner_spec)
    control = reference.pelican(ROOT)
    with (PROJECT / "fixtures/reserve.jsonl").open("rb") as stream:
        openings = Ledger.read(stream, expected=control["openings"])
    baseline, complete = winner.answer(), tally.answer()
    # A winning pair is exactly the complement of a single omission
    # that settled the result under both possible completions.
    hidden = [str(t["withheld"]) for t in control["trials"]]
    partial = winner.recovery(without=hidden)
    full = tally.recovery(without=hidden)
    pairs = {key: set() for key in baseline["roster"]}
    for trial in control["trials"]:
        if trial["state"] == "determined":
            pairs[trial["opening"]].add(tuple(map(str, trial["visible_lines"])))
    require(baseline["roster"] == complete["roster"] == [r["id"] for r in openings.rows()],
            "changed opening population")
    for row in openings.rows():
        key, facts = row["id"], row["facts"]
        case = baseline["cases"][key]
        result = partial["cases"][key]
        choices = [item for item, in result["options"]]
        require(result["minimum"] == 2 and set(combinations(choices, 2)) == pairs[key]
                and tuple(result["restore"]) in pairs[key] and result["after"]["value"] == facts["slot"]
                and full["cases"][key]["restore"] == case["inputs"], f"wrong minimum at {key}")
        require(case["inputs"] == [str(n) for n in facts["vote_lines"]]
                and case["state"] == "determined" and case["possible"] == [facts["slot"]]
                and complete["cases"][key]["state"] == "covered", f"wrong full ballot at {key}")

    sweep = winner.answer(withdraw_each=True)["impact"]
    require(sweep["memberships"] == len(control["trials"]), "wrong number of opening and line pairs")
    for trial, check in zip(sweep["trials"], control["trials"], strict=True):
        result, = trial["cases"]
        lookup = index.lookup(str(check["withheld"]))
        vote, = lookup["studies"]["winner"]["matches"]
        ballot, = lookup["studies"]["tally"]["matches"]
        require(vote["case"] == ballot["case"] == check["opening"]
                and vote["view_sha256"] == ballot["view_sha256"] == trial["view_sha256"]
                and vote["without"]["possible"] == check["possible"]
                and vote["without"]["state"] == check["state"] and ballot["without"]["state"] == check["record"],
                "different question or effect for a hidden vote")
        require(trial["without"] == str(check["withheld"]) and result["case"] == check["opening"]
                and result["possible"] == check["possible"] and result["state"] == check["state"]
                and result["change"] == ("retained" if check["state"] == "determined" else "lost"),
                "withdrawal disagrees with the two possible completions")
    expected = {str(t["withheld"]): t for t in control["trials"]}
    # Leave one position visible per opening. Each individual return
    # gives one of the independently checked two-vote completions.
    for position in range(3):
        missing = [key for case in baseline["cases"].values()
                   for i, key in enumerate(case["inputs"]) if i != position]
        result = winner.restorations(without=missing)
        for trial, line in zip(result["trials"], missing, strict=True):
            hit, = trial["cases"]
            other, = set(result["cases"][hit["case"]]["current"]["gaps"]) - {line}
            ref = expected[other]
            require(trial["restore"] == line and ref["opening"] == hit["case"]
                    and hit["after"]["possible"] == ref["possible"] and hit["after"]["state"] == ref["state"]
                    and hit["change"] == ("restored" if ref["state"] == "determined" else "unsupported"),
                    f"wrong restoration of line {line} while hiding {other}")
    for (line, outcomes), (missing, ballots) in zip(winner.trials(), tally.trials(), strict=True):
        trial = expected.pop(line)
        key = trial["opening"]
        require(line == missing and outcomes.keys() == ballots.keys() == {key}, f"wrong trial for {line}")
        choice, ballot = outcomes[key], ballots[key]
        visible = [str(i) for i in trial["visible_lines"]]
        require(ballot["state"] == trial["record"] and ballot["reason"]
                and choice["visible"] == ballot["visible"] == visible
                and choice["possible"] == trial["possible"] and choice["state"] == trial["state"]
                and (choice["state"] == "determined" or choice["reason"]),
                f"incorrect completions or lost gap at {key} without {line}")
        if key == "story-0423/repeat":
            require(winner.answer(without=[line])["cases"][key] == choice, "trial differs from direct answer")
            result = challenge(h, tally_spec, {"without": [line]}, winner_spec)
            revised = result["proposal"]
            require(result["original"]["cases"][key] == ballot and revised["cases"][key] == choice
                    and result["comparison"]["gained"] == ([key] if choice["state"] == "determined" else [])
                    and line not in revised["citations"], "changing the rule changed the evidence")
            codes = {"1325": "KEEP", "1326": "TAKE", "1564": "TAKE"}
            require(all(revised["citations"][k] == dict(value=codes[k], source="reserve.csv#" + control["votes"])
                        for k in visible), "different visible vote codes or sources")
    require(not expected and winner.answer() == baseline and tally.answer() == complete,
            "missing trial or failed restoration")
    check_gap(winner_spec)
    check_thresholds(h, openings, winner_spec)
    print("Reserve · all 486 withdrawals match the independent reader", control["by_arm"])


if __name__ == "__main__":
    verify()
