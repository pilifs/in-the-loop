"""Use exported modules to dispute a winner on fixed inputs. Read this file before running it."""
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from itl_inference import Ledger, decode, require
from itl_support import Study, compare

ITL = Path(__file__).resolve().parents[1]


def insist_on_every_vote(rule, visible, gaps):
    if gaps:
        return dict(state="unresolved", reason="incomplete ballot")
    count = sum(row["value"] == rule["choices"][0] for row in visible.values())
    winner = rule["outcomes"][0 if count >= rule["minimum"] else 1]
    return dict(state="determined", reason=None, value=winner, possible=[winner])


def check():
    config = tomllib.loads((ITL / "project.toml").read_text())["projects"]["pelican"]["inputs"]["votes"]
    project = ITL / "projects/pelican"
    with (project / "fixtures" / config["fixture"]).open("rb") as stream:
        ledger = Ledger.read(stream, expected=config["sha256"])
    spec = decode((project / "questions/winner.json").read_bytes())
    study = Study(ledger, spec)
    original = study.answer(without=["1325"])
    strict = study.answer(without=["1325"], policy=insist_on_every_vote, implementation=Path(__file__).read_bytes())
    diff = compare(original, strict)
    key = "story-0423/repeat"
    require(diff["lost"] == diff["changed"] == [key] and diff["same"]["inventory"]
            and diff["same"]["question"] and diff["same"]["withdrawal"]
            and diff["same"]["implementation"] is False, "expected one counterexample")
    before = diff["details"][key]["before"]
    require(before["visible"] == ["1326", "1564"] and before["value"] == "defender"
            and all(original["citations"][k]["value"] == "TAKE" for k in before["visible"]),
            "the two remaining votes must establish the winner")
    require(study.answer(without=["1325"]) == original, "custom policy changed the original")
    print(key, original["view_sha256"], "declared winner", before["value"])
    print(strict["calculation"], strict["custom_sha256"], diff["details"][key]["after"]["reason"])


if __name__ == "__main__":
    check()
