"""Rehearse draft parsing, pin selection and competing edits without a queue."""
from factory.base import brief_paths
from factory.briefs import brief_authoring

WATCH = [brief_paths, brief_authoring]


def history():
    return iter(())


def answer(given):
    selected = []
    for present, pinned in given["lookups"]:
        try:
            selected.append(brief_paths.select("sample", present, pinned=pinned))
        except ValueError as exc:
            selected.append(str(exc))
    return {"authored": list(brief_authoring.parse(given["draft"])),
            "selected": selected,
            "conflicts": brief_paths.conflicts(given["left"], given["right"])}
