"""Adapt the factory journal to the visible checkout. Never consult the watcher or Git."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / "llm-dlc/tools")]
from run_review import Card, Phase, Source, directories, files, read, strict_json
import brief_lifecycle
import durable_brief
import queue_state
from viewer_snapshot.watcher_history import journal


# Admit only public document shapes. A path in an event is never a general file request.
BRIEF = re.compile(
    r"(?:llm-dlc/loops|briefs/accepted|"
    r"verification/projects/[\w.-]+/[\w.-]+/\d+/(?:[0-9a-f]{40}-[0-9a-f]{40}|unresolved)(?:/assessments/[\w.-]+)?)"
    r"/[\w-]+\.md", re.ASCII)
NAME = brief_lifecycle.RUN
OBSERVED = {"done", "reported", "remove", "dead-letter", "round-abandoned", "review-skipped", "review-warning"}


class VisibleJournal:
    """The snapshot reader owns order, locators, per-line hashes and append validation."""

    def __init__(self, root):
        self.root = root

    def list_paths(self, flat, folder):
        if Path(flat).name in files(self.root, str(Path(flat).parent)):
            yield flat
        for day in directories(self.root, folder):
            for name in files(self.root, f"{folder}/{day}"):
                yield f"{folder}/{day}/{name}"

    def read_many(self, paths):
        blobs = {}
        for path in paths:
            item = read(self.root, path, "journal")
            if item:
                raw = item[1]
                for line in raw.splitlines() if path == queue_state.JOURNAL else [raw]:
                    if line.strip():
                        strict_json(line)
                blobs[path] = raw
        return blobs


def _source(event, role):
    return Source(role, event.locator, event.sha256)


def _phases(name, events):
    """Keep every occurrence, including repeated returns and transition-only evidence."""
    pairs = brief_lifecycle.runs({}, [e.row for e in events])
    result = []
    for phase, run in pairs:
        sources = []
        starts = returns = 0
        for e in events:
            row = e.row
            if row["action"] == "start" and row.get("run") == run:
                starts += 1
                if (row.get("round") or {}).get("returns") is not None:
                    returns += 1
                sources.append(_source(e, "start"))
            elif row["action"] == "transition" and any(
                    ((row.get(side) or {}).get("runs") or {}).get(phase) == run for side in ("before", "after")):
                sources.append(_source(e, "transition"))
        if sources:
            result.append(Phase(name, phase, run, starts, returns, sources))
    return result


def _delivery(raw, admission, phases):
    """A durable delivery is contextual. The definition digest alone cannot pin it."""
    if not admission.get("definitionSha256"):
        return []
    try:
        doc = durable_brief.parse(raw.decode())
        if (doc["definitionSha256"] != admission["definitionSha256"] or
                doc["definition"]["identity"]["queueName"] != admission["name"]):
            return ["The visible brief differs from the admitted definition."]
        bindings = {(p.phase, p.run) for p in phases}
        statuses = []
        for row in doc["delivery"]["runs"]:
            key = row.get("phase"), row.get("runId")
            status = row.get("status")
            if key in bindings and isinstance(status, str) and re.fullmatch("[a-z-]{1,40}", status):
                statuses.append(f"{key[0]} {status}")
        return ["Delivery observations in record order · " + ", ".join(statuses)] if statuses else []
    except (durable_brief.Problem, ValueError, KeyError, AttributeError, TypeError):
        return ["The admitted definition could not be checked."]


@dataclass
class Admitted:
    card: Card
    admission: Source


def _entry(root, name, events):
    adds = [e for e in events if e.row["action"] == "add"]
    if len(adds) != 1:
        return None
    add = adds[0]
    path = add.row.get("copy")
    if not isinstance(path, str) or not BRIEF.fullmatch(path):
        return None
    item = read(root, path, "brief")
    if not item:
        return None
    brief, raw = item
    admission = _source(add, "admission")
    sources = [brief, admission]
    phases = _phases(name, events)
    details = []
    at = add.row.get("time")
    if isinstance(at, str) and brief_lifecycle.DATE.fullmatch(at):
        details.append(f"Admitted {at}")
    if kind := add.row.get("kind"):
        if isinstance(kind, str) and re.fullmatch("[a-z-]{1,40}", kind):
            details.append(f"Queue kind · {kind}")
    preparations = defaultdict(list)
    observations = []
    for e in events:
        row = e.row
        action = row["action"]
        if action in OBSERVED:
            observations.append(action)
            sources.append(_source(e, action))
        if (action == "preparation" and row.get("state") in brief_lifecycle.PREPARATION_STATES
                and isinstance(row.get("run"), str) and NAME.fullmatch(row["run"])):
            preparations[row["run"]].append(row["state"])
            sources.append(_source(e, "preparation"))
    for run, states in preparations.items():
        details.append(f"Early setup · {run} · " + " → ".join(states))
    if observations:
        details.append("Queue observations · " + " → ".join(observations))
    else:
        details.append("No closing event visible.")
    details.extend(_delivery(raw, add.row, phases))
    group = "execution" if phases else "preparation" if preparations else "admission"
    phase_line = ", ".join(p.phase for p in phases) or "No phase binding visible"
    summary = f"{phase_line} · {details[-1]}"
    card = Card(name, name, group, summary, sources, details, phases)
    return Admitted(card, admission)


def history(root: Path, inventory: dict, notes: list[str], *, events=None) -> dict[str, Admitted]:
    """Return only unambiguous admissions with a visible public input."""
    try:
        if events is None:
            events = journal(VisibleJournal(root), allow_absent=True)
    except ValueError:
        notes.append("Invalid or unreadable journal evidence. Phase history is unavailable.")
        return {}
    groups = defaultdict(list)
    for event in events:
        name = event.row.get("name")
        if isinstance(name, str) and NAME.fullmatch(name):
            groups[name].append(event)
    entries = {}
    for name, group in groups.items():
        try:
            entry = _entry(root, name, group)
        except (AttributeError, TypeError, ValueError):
            entry = None
        if entry:
            entries[name] = entry
    # A repeated name in separate admissions or phases must not combine their starts.
    counts = Counter(p.run for e in entries.values() for p in e.card.phases)
    for entry in entries.values():
        if any(counts[p.run] > 1 for p in entry.card.phases):
            entry.card.phases = [p for p in entry.card.phases if counts[p.run] == 1]
            entry.card.details.append("Conflicting run names omitted.")
            entry.card.summary = "Only unambiguous phase bindings shown."
    phases = [p for e in entries.values() for p in e.card.phases]
    inventory.update(journalEvents=len(events), admissions=len(entries),
                     entriesWithPhases=sum(bool(e.card.phases) for e in entries.values()),
                     phaseRuns=len(phases), starts=sum(p.starts for p in phases),
                     roundReturns=sum(p.returns for p in phases))
    return entries
