"""Trusted source check for the Java inventory, both questions and all single withdrawals."""
from pathlib import Path
import sys
import tomllib
from unittest.mock import patch

ITL = Path(__file__).resolve().parents[1]
ROOT = ITL.parent
JAVA = ITL / "projects/java"
sys.path[:0] = [str(JAVA / "python"), str(ROOT / "engine/python"),
                str(ROOT / "briefs/artifacts/getintheloop-questions-north-star/checks")]
import project_receipts
import reference
from itl_inference import decode, require
from itl_questions import QuestionIndex, crossed, evaluate
from itl_support import Study, compare, impact_breakdown


def check_corruption(path, expected):
    """Changing source bytes must fail projection before any view can use them."""
    original = Path.read_bytes

    def changed(file):
        raw = original(file)
        return raw + b" " if file == path else raw

    with patch.object(Path, "read_bytes", changed):
        try:
            project_receipts.project()
        except ValueError as exc:
            require(expected in str(exc), f"wrong failure for {path}: {exc}")
        else:
            raise ValueError(f"unchecked source at {path}")


def check_remaining(h, specs, jobs):
    """Keep the Codec setup missing and ask the historical reader about each additional loss."""
    import protection

    setup = "20261203-093000-verification-intake-commons-codec-455-la-71fbd946"
    receipt = protection.review_order.receipt

    def read(*missing):
        def visible(root, attempt):
            return None if attempt["job"] in missing else receipt(root, attempt)
        with patch.object(protection.review_order, "receipt", side_effect=visible):
            return protection.report(root=ROOT)["questions"]

    baseline = read(setup)
    answers = {v: Study(h, specs[v]).answer(without=[setup], withdraw_each=True) for v in reference.VIEWS}
    sweeps = {v: {t["without"]: t["cases"] for t in a["impact"]["trials"]} for v, a in answers.items()}
    joint = {r["without"]: r for r in compare(*answers.values())["impact"]["trials"]}
    require(set(joint) == set(jobs) - {setup}, "wrong population after setup withdrawal")
    for item, trial in joint.items():
        later = read(setup, item)
        only_item = read(item)
        lost = {}
        for v, trials in sweeps.items():
            expected = {}
            lost[v] = set()
            for key, row in baseline.items():
                if item not in row[v]["jobs"]:
                    require(row[v] == later[key][v], f"unrelated change at {key}")
                    continue
                if row[v]["state"] == "covered":
                    lost[v].add(key)
                after = later[key][v]
                expected[key] = dict(case=key, state=after["state"], reason=after["reason"],
                                     change="lost" if key in lost[v] else "unsupported")
            require({r["case"]: r for r in trials.get(item, [])} == expected, f"wrong effect of {item} on {v}")
            # With two records missing, returning either alone must reproduce
            # the historical reader with just the other record missing.
            returns = Study(h, specs[v]).restorations(without=[setup, item])
            for restored, target in zip(returns["trials"], (only_item, baseline), strict=True):
                key = restored["restore"]
                actual = {r["case"]: (r["after"]["state"], r["after"]["reason"]) for r in restored["cases"]}
                wanted = {k: (r[v]["state"], r[v]["reason"]) for k, r in target.items() if key in r[v]["jobs"]}
                require(actual == wanted, f"different reading after returning {key} under {v}")
        either = lost["budget"] | lost["attempt"]
        last = {k for k in either if all(r["state"] != "covered" for r in later[k].values())}
        require(set(trial["lost_either"]) == either and set(trial["lost_all"]) == last, "wrong remaining support")
    print("Codec setup still withheld ·", len(joint), "additional receipt losses and both returns match the historical reader")


def verify():
    config = tomllib.loads((ITL / "project.toml").read_text())["projects"]["java"]["inputs"]["receipts"]
    h = project_receipts.project()
    require(h.revision == config["sha256"] and h.export() == (JAVA / "fixtures" / config["fixture"]).read_bytes(),
            "receipt fixture differs from checked projection")
    specs = {v: decode((JAVA / f"questions/{v}.json").read_bytes()) for v in reference.VIEWS}
    jobs = [r["id"] for r in h.rows() if r["kind"] == "evidence"]
    check_corruption(ROOT / h[jobs[0]]["source"], "unbound receipt")
    case = next(r for r in h.rows() if r["kind"] == "case" and r["facts"]["citations"])
    review = ROOT / case["source"]
    check_corruption(review, "changed source")
    check_corruption(review.parent / case["facts"]["citations"][0]["path"], "unbound output")

    # reference.java calls the historical reader on intact evidence, then
    # repeats it with each receipt unavailable. No projected rows enter it.
    study = reference.java(ROOT)
    require(study["source"] == h["cohort"]["facts"]["revision"], "wrong source revision")
    require(jobs == [t["withheld"] for t in study["trials"]], "wrong receipt population")
    index = QuestionIndex(h)
    for view, spec in specs.items():
        index.add(view, spec)
        recovery = Study(h, spec).recovery(without=jobs)
        for name, ref in study["questions"].items():
            case = recovery["cases"][name]
            expected = ref[view]["jobs"] if ref[view]["state"] == "covered" else None
            require(case["restore"] == expected and case["intact"]["state"] == ref[view]["state"],
                    f"wrong restoration for {name} under {view}")
        require(spec["input"] == "receipts" and set(spec["examples"]) <= study["questions"].keys(),
                f"wrong source or example for {view}")
    for reader in index.lookup("cohort")["studies"].values():
        require(not reader["matches"] and reader["dependencies"] == [
            dict(id=key, role="case", cases=[key]) for key in sorted(study["questions"])],
            "the registration defines the roster without being a receipt")

    def answers(trial=None):
        supported = {}
        for view, spec in specs.items():
            args = {"without": [trial["withheld"]]} if trial else {}
            losses = {r["id"]: r["reason"] for r in trial["losses"][view]} if trial else {}
            result = evaluate(h, spec, args)
            cases = result["cases"]
            require(result["roster"] == sorted(study["questions"]) and cases.keys() == study["questions"].keys(),
                    f"different roster for {view}")
            for name, ref in study["questions"].items():
                expected = ref[view].copy()
                if name in losses:
                    expected.update(state="incomplete", reason=losses[name])
                row = cases[name]
                require(dict(state=row["state"], reason=row["reason"], jobs=row["inputs"]) == expected,
                        f"reader disagreement for {name} under {view} with {args}")
            supported[view] = {key for key, row in cases.items() if row["state"] == "covered"}
        return supported

    sweeps = [evaluate(h, specs[v], {"withdraw_each": True}) for v in ("budget", "attempt")]
    for view, sweep in zip(reference.VIEWS, sweeps, strict=True):
        table = impact_breakdown(h, sweep, group_by=["project"], by_link="cites")
        expected = {}
        for t in study["trials"]:
            job = t["withheld"]
            for hit in t["losses"][view]:
                key = hit["id"]
                labels = tuple(v for v in reference.VIEWS if job in study["questions"][key][v]["jobs"])
                expected.setdefault((key.split("/pull/")[0], labels), set()).add((key, job))
        for group in table["groups"]:
            project, labels = group["key"]
            losses = expected.pop((project, tuple(labels)))
            require(set(map(tuple, group["pairs"]["lost"])) == losses and group["counts"] == {"lost": len(losses)}
                    and group["records"] == len({job for _, job in losses}), "wrong losses by project or citation")
        require(not expected and len(table["untested"]) == 7, "wrong receipt breakdown roster")
    diff = compare(*sweeps)
    require(diff["both"] == study["shared"] and diff["neither"] == study["neither"],
            "wrong baseline answerability")
    joint = {t["without"]: t for t in diff["impact"]["trials"]}
    require(sorted(joint) == jobs, "withdrawal comparison missed a receipt")
    base = answers()
    some = set.union(*base.values())
    require(set(study["questions"]) - some == set(study["neither"]), "wrong excluded population")
    print("Java · 13 refutations · 6 covered per reader · 2 shared · 3 outside both")
    print("Receipt | lost budget | lost attempt | lost either | lost all previously available support")
    for trial in study["trials"]:
        current = answers(trial)
        lookup = index.lookup(trial["withheld"])
        for view in specs:
            hits = lookup["studies"][view]["matches"]
            actual = {hit["case"]: hit["without"]["reason"] for hit in hits}
            require(actual == {loss["id"]: loss["reason"] for loss in trial["losses"][view]}
                    and all(hit["change"] == "lost" for hit in hits), f"different receipt uses for {view}")
        lost = {v: base[v] - current[v] for v in base}
        affected = set.union(*lost.values())
        require(sorted(affected) == trial["affected"], "wrong affected questions")
        all_lost = some - set.union(*current.values())
        # Read the classifications directly from the historical reader.
        grid = crossed((h, specs["budget"], {}), (h, specs["attempt"], {"without": [trial["withheld"]]}))
        table, = grid["tables"]
        require([set(ids) for ids in table["by_evidence"]] == [lost["budget"], lost["attempt"]],
                "different losses with the reader held fixed")
        states = {key: p["states"] for p in table["patterns"] for key in p["ids"]}
        for key, reference_row in study["questions"].items():
            expected = [reference_row[v]["state"] for v in ("budget", "attempt")]
            expected.extend("incomplete" if key in lost[v] else reference_row[v]["state"]
                            for v in ("budget", "attempt"))
            require(states[key] == expected, f"unexpected reading for {key}")
        require(set(table["masked"]) == (lost["budget"] & current["attempt"]), "wrong hidden loss")
        row = joint[trial["withheld"]]
        require(set(row["lost_left"]) == lost["budget"] and set(row["lost_right"]) == lost["attempt"]
                and sorted(row["lost_either"]) == trial["affected"] and set(row["lost_all"]) == all_lost
                and not row["gained_either"], "wrong joint withdrawal impact")
        print(trial["withheld"], len(lost["budget"]), len(lost["attempt"]), len(affected), len(all_lost), sep=" | ")
    check_remaining(h, specs, jobs)
    require(answers() == base and h.revision == config["sha256"], "baseline did not recover")


if __name__ == "__main__":
    verify()
