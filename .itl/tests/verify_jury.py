"""Check selected evidence, counts and classifications against Pelican's independent jury reader."""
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
from itl_support import Study, compare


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


def verify():
    raw = (ITL.parent / project_jury.SOURCE).read_bytes()
    scores = (LOOP / "roundtable-study/scores.csv").read_bytes()
    _, control = jury_card.decode_rows(raw, scores)
    require(len(control["cases"]) == 950 and control["revision"] ==
            "713c317307b59919835e29a7b167187a53594a564e81f8e69bcaca6c8c41a898", "jury has changed")
    inputs = tomllib.loads((ITL / "project.toml").read_text())["projects"]["pelican"]["inputs"]
    spec = decode((PROJECT / "questions/condition.json").read_bytes())
    require(spec["rule"] == dict(type="agreement", minimum=1), "different catalog rule")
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
            outages = [study.answer(without_origin=[m]) for m in jury_card.MODELS]
            for answer, origin in zip([full, *outages], [None, *jury_card.MODELS], strict=True):
                check(answer, control["cases"][:size], arms, origin, minimum)
                if origin:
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


if __name__ == "__main__":
    verify()
