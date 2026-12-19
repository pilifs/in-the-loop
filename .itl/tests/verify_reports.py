"""Compare a reader's alternative against the actual attempt receipts for each pair."""
from pathlib import Path
import sys

ITL = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ITL.parent / "engine/python"), str(ITL / "projects/java/python")]
import project_pool
from itl_inference import decode, require
from itl_questions import compare_patterns, evaluate


def verify():
    folder = ITL / "projects/java/questions"
    h = project_pool.project()
    spec = decode((folder / "reports.json").read_bytes())
    original = decode((folder / "review.json").read_bytes())
    expected = project_pool.check(h, original)
    require(original["roster"] == spec["roster"] and spec["question"]["measure"] == "seen",
            "different planned lookups or default")
    delta = compare_patterns(evaluate(h, original, {}), evaluate(h, spec, {}), left_spec=original, right_spec=spec)
    for pair in delta["pairs"][:2]:
        left, right = pair["left"], pair["right"]
        a, b = (expected[left, right, field] for field in ("parent", "seen"))
        require(pair["became_different"] == [k for k in a if a[k] == "same" and b[k] == "changed"]
                and pair["became_equal"] == [k for k in a if a[k] == "changed" and b[k] == "same"]
                and not pair["gained"] and not pair["lost"], "wrong agreement or coverage transitions")
    require(delta["pairs"][-1]["before"] is None
            and delta["pairs"][-1]["after"]["changed_ids"] == ["0-3-ask", "1-3-ask"], "wrong added pair")
    for field in ("seen", "parent"):
        states = expected["repeat", "status", field] = {}
        for case in spec["roster"]:
            ids = [case.removesuffix("ask") + arm for arm in ("repeat", "status")]
            try:
                left, right = (h[key]["facts"]["answer"] for key in ids)
            except KeyError:
                states[case] = "unresolved"
                continue
            states[case] = ("unresolved" if not left or not right else
                            "same" if left[field] == right[field] else "changed")
        result = evaluate(h, spec, {"measure": field})
        for pair in result["pairs"]:
            observed = {k: status for status in ("changed", "same", "unresolved") for k in pair[status + "_ids"]}
            require(observed == expected.pop((pair["left"], pair["right"], field)), "unexpected membership")
        if field == "seen":
            require(result["pairs"][-1]["changed_ids"] == ["0-3-ask", "1-3-ask"]
                    and "0-5-ask" in result["pairs"][-1]["unresolved_ids"], "wrong report or abstention")
    require(not expected, "missing pair or measure")
    print("Repeat vs status · reported violation changed at 0-3-ask and 1-3-ask")


if __name__ == "__main__":
    verify()
