"""Opt-in regression control for the visible December 17 cohort. No Git or watcher fallback."""
from hashlib import sha256
from pathlib import Path

import java_runs
import phase_history
import queue_reader
import sweeps


# Measured independently with GitPinned and brief_lifecycle at the revision in links.json.
EVENTS = 2546
OCCURRENCES = "a5874a595e8a3d5fc7c68fa3a3e05b082e561c7e9c32e119db09b2c365262b40"
PHASES = "da3e906704889e135d7c6a8328c45c18f4accfa71f9b25aaa6c7a0d83b978bf1"


def check(root):
    events = phase_history.journal(phase_history.VisibleJournal(root))[:EVENTS]
    if sha256("".join(e.sha256 for e in events).encode()).hexdigest() != OCCURRENCES:
        raise ValueError("the visible journal lacks the December prefix")
    counts = {}
    entries = phase_history.history(root, counts, [], events=events)
    phases = sorted((p.entry, p.phase, p.run, p.starts, p.returns)
                    for e in entries.values() for p in e.card.phases)
    data = "".join(" ".join(map(str, row)) + "\n" for row in phases)
    if sha256(data.encode()).hexdigest() != PHASES or counts["admissions"] != 285:
        raise ValueError("the admitted briefs, phase identities or start counts differ")
    index = java_runs.catalog(root, queue=queue_reader.history)
    if index.inventory["linkedEntries"] < 10 or index.inventory["readableReports"] < 97:
        raise ValueError("historical reports or admission links need review")
    if not java_runs.compare(root, sweeps.EARLIER, sweeps.FOLLOWUP).complete:
        raise ValueError("assignment coverage changed")
    print(f"Java · {EVENTS} events, {len(phases)} phase runs, {counts['roundReturns']} returns and both sweeps checked")


if __name__ == "__main__":
    check(Path(__file__).resolve().parents[3])
