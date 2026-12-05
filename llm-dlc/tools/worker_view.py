"""What a delegated case's worker may see (filled in below)."""
from __future__ import annotations


def inputs(view: dict) -> dict | None:
    if view["mode"] == "ordinary":
        return None
    return {"previousReport": any(a.get("role") == "previous-report" for a in view.get("assets") or []),
            "projectHints": [a["path"] for a in view.get("assets") or [] if a.get("role") == "hint"],
            "view": {k: view[k] for k in ("name", "mode", "sha256")}}


def exposures(q, root, declaration, records, outcomes, children) -> dict:
    return {}


def publish_sealed(root, parent, round_) -> list:
    return []
