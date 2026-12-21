"""Read the bicycle rehearsals offline. Only check_rehearsals calls the supplied studio."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_review import Card, Catalog, Comparison, Source, directories, read, strict_json

LOOP = "pelican-swarm-benchmark"
RUNS = f"loops/{LOOP}/runs"
SPREADS = {f"spread-{n:02}" for n in range(1, 13)}
LIMIT = "Scripted editorial rehearsal only. No finished book, model call or audience judgment."


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def _observation(raw):
    """The two lists must partition the storyboard. Native equivalence is a separate check."""
    try:
        row = strict_json(raw)
    except ValueError:
        return None
    if not isinstance(row, dict) or (row.get("original"), row.get("alternate")) != ("bell", "moon"):
        return None
    if not all(_digest(row.get(key)) for key in ("history", "receipt")):
        return None
    reuse, reopen = row.get("reuse"), row.get("reconsider")
    if not all(isinstance(items, list) and all(isinstance(item, str) for item in items)
               for items in (reuse, reopen)):
        return None
    if (len(reuse) + len(reopen) != len(SPREADS) + 2 or not set(reuse) <= SPREADS or
            set(reopen) != (SPREADS - set(reuse)) | {"cover", "book"}):
        return None
    return row


@dataclass
class Rehearsal:
    id: str
    retitle: bool
    sources: list[Source]
    observation: dict | None

    def card(self):
        title = "Switch the cover and title" if self.retitle else "Switch the cover and keep the title"
        details = [LIMIT]
        summary = "Rehearsal output unavailable or inconsistent with the run record."
        if row := self.observation:
            summary = f"Switching from bell to moon keeps {len(row['reuse'])} of 12 spreads usable."
            details += ["Reopen " + ", ".join(row["reconsider"]) + ".",
                        "History SHA-256 " + row["history"], "Receipt SHA-256 " + row["receipt"]]
        if not any(source.role == "report" for source in self.sources):
            details.append("The pinned results page is unavailable.")
        return Card(self.id, title, "rehearsal", summary, self.sources, details)


def _records(root):
    result = {}
    for folder in directories(root, RUNS):
        base = f"{RUNS}/{folder}"
        record = read(root, base + "/run.json", "record")
        if not record:
            continue
        try:
            meta = strict_json(record[1])
        except ValueError:
            continue
        if (not isinstance(meta, dict) or meta.get("schema") != "pelican-rehearsal/v1" or
                meta.get("loop") != LOOP or type(meta.get("retitle")) is not bool or
                not isinstance(meta.get("id"), str) or not re.fullmatch("[a-z0-9][a-z0-9-]*", meta["id"]) or
                not all(_digest(meta.get(key)) for key in ("rehearsalSha256", "reportSha256"))):
            continue
        name = meta["id"]
        if name in result:
            raise ValueError("duplicate Pelican run ID")
        report = read(root, base + "/results.md", "report", expected=meta["reportSha256"])
        output = read(root, base + "/rehearsal.json", "rehearsal", expected=meta["rehearsalSha256"])
        observed = _observation(output[1]) if output else None
        sources = [item[0] for item in (report, record, output) if item]
        result[name] = Rehearsal(name, meta["retitle"], sources, observed)
    return result


def catalog(root: Path) -> Catalog:
    runs = sorted(_records(root).values(), key=lambda run: (run.retitle, run.id))
    observed = sum(run.observation is not None for run in runs)
    return Catalog([run.card() for run in runs],
                   [f"{observed} of {len(runs)} visible rehearsal records have matching outputs."],
                   {"records": len(runs), "observations": observed})


def compare(root: Path, left: str, right: str) -> Comparison:
    if left == right:
        raise ValueError("choose two different rehearsal IDs")
    runs = _records(root)
    selected = [runs[key] for key in (left, right) if key in runs]
    title = "Which spreads need another pass?"
    sources = [source for run in selected for source in run.sources]
    details = [f"{run.id} · {run.card().summary}" for run in selected]
    if len(selected) < 2 or any(run.observation is None for run in selected):
        return Comparison(title, details + ["Two recorded outputs are required for a comparison.", LIMIT],
                          sources, complete=False)
    before, after = (set(run.observation["reuse"]) for run in selected)
    if before - after:
        details.append("Newly reopened spreads · " + ", ".join(sorted(before - after)))
    if after - before:
        details.append("Newly reusable spreads · " + ", ".join(sorted(after - before)))
    if before == after:
        details.append("The same spreads remain usable.")
    details += ["Both changes reopen the cover and book assembly.", LIMIT]
    return Comparison(title, details, sources)


def check_rehearsals(root: Path, rehearse):
    """Explicit replay control with the installed client, separate from ordinary review."""
    runs = _records(root)
    outputs = []
    for name, retitle in (("cover-only", False), ("cover-and-title", True)):
        run = runs.get(name)
        if not run or run.retitle != retitle or len(run.sources) != 3 or not run.observation:
            raise ValueError(f"incomplete Pelican rehearsal {name}")
        fresh = rehearse(retitle=retitle)
        raw = (json.dumps(fresh, indent=2) + "\n").encode()
        if not any(s.role == "rehearsal" and s.sha256 == sha256(raw).hexdigest() for s in run.sources):
            raise ValueError(f"Pelican replay differs from {name}")
        outputs.append(fresh)
    return tuple(outputs)
