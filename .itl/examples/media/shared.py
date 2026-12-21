"""Private alternative for the label example. Run explicitly after reviewing the inputs."""
import json
from pathlib import Path
import sys
import tomllib


def shared_label(rule, visible, gaps):
    """Is there exactly one label offered by both registries? Extras are allowed."""
    if not visible and not gaps:
        return dict(state="incomplete", reason="no observations")
    offered = {origin: set() for origin in ("Python", "media-types")}
    for item in visible.values():
        offered[item["origin"]].add(item["value"])
    common = offered["Python"] & offered["media-types"]
    if len(common) == 1:
        return dict(state="determined", value=common.pop(), reason=None)
    return dict(state="unresolved", reason="no unique shared label")


def compare_labels(root, modules, slot, path):
    sys.path.insert(0, str(modules.resolve()))
    from itl_inference import Ledger
    from itl_support import Study, compare

    project = tomllib.loads((root / "project.toml").read_text())["projects"]["labels"]
    config = project if slot == "default" else project["inputs"][slot]
    question = json.loads((root / "projects/labels/questions/consensus.json").read_bytes())
    with path.open("rb") as stream:
        ledger = Ledger.read(stream, expected=config["sha256"])
    study = Study(ledger, question)
    clean = study.answer()
    trial = study.answer(policy=shared_label, implementation=Path(__file__).read_bytes())
    delta = compare(clean, trial)
    print(slot, trial["calculation"], trial["custom_sha256"], trial["counts"])
    for key in delta["gained"]:
        print("Extra shared label", key, trial["cases"][key]["value"])
    return trial


if __name__ == "__main__":
    root, modules, slot, path = sys.argv[1:]
    compare_labels(Path(root), Path(modules), slot, Path(path))
