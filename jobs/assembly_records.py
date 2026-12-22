"""What a job of the retired assembly line says of itself (llm-dlc/retired.md). Read only.

The line took a pull request from its link to a published review in a chain of separate runs. Its jobs carry the case,
the generation and the run they belonged to as labels, and their registered identity includes them (batch.py). The
reviews of finished runs read them too (llm-dlc/tools/loop_review/).
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

from immutable import safe

CASE = re.compile(r"verification/projects/[a-z0-9_.-]+/[a-z0-9_.-]+/[0-9]+/[a-zA-Z0-9_-]+(?:/assessments/[a-z0-9][a-z0-9-]{0,47})?\Z")


def identity(job: dict) -> dict | None:
    """The case, generation, producer and, from 2026-12-05, family that JOB names, or None for any other job."""
    labels = job.get("labels", {})
    if not isinstance(labels, dict):
        raise ValueError("job labels must be an object")
    if "proof-line" not in labels:
        return None
    fields = []
    for label in ("proof-line", "proof-generation", "proof-producer"):
        values = labels.get(label)
        if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], str):
            raise ValueError(f"assembly job needs one {label}")
        fields.append(values[0])
    case, generation, producer = fields
    if (not CASE.fullmatch(case) or PurePosixPath(case).as_posix() != case or ".." in PurePosixPath(case).parts
            or not re.fullmatch(r"[0-9a-f]{64}", generation) or not safe(producer)):
        raise ValueError("invalid proof case, generation or producer")
    family = labels.get("proof-family")
    if family is not None and not (isinstance(family, list) and len(family) == 1 and safe(family[0])):
        raise ValueError("assembly job needs one proof-family, or none")
    return {"case": case, "generation": generation, "producer": producer, **({"family": family[0]} if family else {})}
