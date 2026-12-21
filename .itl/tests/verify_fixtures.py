"""Rebuild both public samples in memory and check every comparison against its source."""
from pathlib import Path
import sys
import tomllib

ITL = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ITL.parent / "engine/python"), str(ITL / "projects/java/python"),
                str(ITL / "projects/pelican/python")]
import project_pool
import project_reserve
from itl_inference import decode, require
from itl_questions import case_groups, case_readings, evaluate


def verify(name, source, settings):
    folder = ITL / "projects" / name
    h = source.project()
    fixture = folder / "fixtures" / settings["fixture"]
    require(h.revision == settings["sha256"] and h.export() == fixture.read_bytes(),
            f"{name} fixture differs from public sources")
    spec = decode((folder / "questions/review.json").read_bytes())
    expected = source.check(h, spec)
    default = spec["question"]["measure"]
    cases = list(next(iter(expected.values())))
    original = evaluate(h, spec, {})
    for measure in spec["measures"]:
        if measure == default:
            continue
        groups = case_groups(original, evaluate(h, spec, {"measure": measure}))["groups"]
        members = [k for g in groups for k in g["ids"]]
        require(len(members) == len(cases) and set(members) == set(cases), "missing or duplicate roster member")
        for g in groups:
            for key in g["ids"]:
                for field, cell in zip((default, measure), g["readings"], strict=True):
                    require(cell["pairs"] == [[x, y, expected[x, y, field][key]] for x, y in spec["compare"]],
                            f"{name} joint reading differs at {key}")
                    if name == "java":
                        lookup = h[key]["facts"]
                        why = lookup["error"] or "no valid choice"
                        gaps = {} if lookup["answer"] else {a: dict(state="gap", reason=why) for a in spec["question"]["arms"]}
                        require(cell["problems"] == gaps, f"different missing readings for {key}")
        focused = case_readings(h, spec, {"measure": measure}, cases)
        require(list(focused["readings"]) == cases, "missing or reordered readings")
        for key, reading in focused["readings"].items():
            for field, cell in ((measure, reading), (default, reading["default"])):
                for pair, (left, right) in zip(cell["pairs"], spec["compare"], strict=True):
                    require(pair == dict(left=left, right=right, state=expected[left, right, field][key]),
                            f"{name} case {key} differs on {field}")
    for measure in spec["measures"]:
        result = evaluate(h, spec, {"measure": measure})
        require(not result["missing_examples"], f"missing {name} examples")
        for pair in result["pairs"]:
            left, right = pair["left"], pair["right"]
            cases = [(key, state) for state in ("changed", "same", "unresolved")
                     for key in pair[state + "_ids"]]
            require(len(cases) == len(dict(cases)) and dict(cases) == expected.pop((left, right, measure)),
                    f"{name} membership differs for {left} vs {right} on {measure}")
    require(not expected, f"missing {name} comparison")


if __name__ == "__main__":
    projects = tomllib.loads((ITL / "project.toml").read_text())["projects"]
    verify("java", project_pool, projects["java"])
    verify("pelican", project_reserve, projects["pelican"])
