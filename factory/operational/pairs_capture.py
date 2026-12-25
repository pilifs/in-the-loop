"""Read-only source adapter. The containing process bounds the whole verification."""
from dataclasses import replace

from factory.rules import pairs as rules
from factory.services import pair_evidence as evidence


def capture(work, authority, repository):
    """Bracket the writer observation with the same work head, even without a new event."""
    for attempt in range(2):
        try:
            cut, consumers = evidence.history(work, repository, None)
            cut = replace(cut, bindings=tuple(evidence.bindings(work, cut, consumers)))
            line = evidence.writer(authority, rules.candidates(cut.events))
            _, _, (status,) = evidence.ask(work, [{"status": {}}], cut)
            evidence.require(status["events"] == cut.seq and status["paused"] is cut.paused)
            if not attempt and line.problem == "writer-moved":
                continue
            return cut, line
        except evidence.Moved:
            continue
    raise ValueError("unstable work position")
