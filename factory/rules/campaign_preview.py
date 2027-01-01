"""Presentation of a disposable campaign observation. No journal, grant or execution path."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from factory.rules.campaign_dispatch import EXCHANGE

NOW = "available now"
WAIT = "waiting"
DECIDE = "requires a new decision"
UNKNOWN = "unknown"


@dataclass
class Report:
    """Only fixed categories and counts leave the private operator view."""
    campaign: str = UNKNOWN
    parent: str = UNKNOWN
    permission: str = UNKNOWN
    details: list[str] = field(default_factory=list)
    tasks: list[tuple[str, str, str]] = field(default_factory=list)
    headroom: int | None = None
    conditional: int = 0

    def task(self, name, status, reason):
        self.tasks.append((name, status, reason))

    def capacity(self, limits, earlier, teams):
        """Show arithmetic headroom. The dispatcher separately checks each assignment and the shared budget."""
        starts = Counter(m["assignment"]["team"] for m in earlier if m["operation"] in ("start", "follow-up"))
        counts = Counter(m["operation"] for m in earlier)
        exchange = sum(counts[k] for k in EXCHANGE)
        messages = len(earlier) - counts["close"] - exchange
        left = {team: max(0, limits["starts"] - starts[team]) for team in teams}
        self.headroom = min(max(0, limits["messages"] - messages), sum(left.values()))
        self.details.append("Remaining · " + " · ".join(
            f"{field} {max(0, limits[field]-used)}/{limits[field]}"
            for field, used in (("messages", messages), ("discoveries", counts["follow-up"]),
                                ("closes", counts["close"]), ("exchange", exchange))))
        self.details.append("Starts left · " + " · ".join(f"{team} {n}/{limits['starts']}" for team, n in left.items()))

    def render(self, *, private=False):
        counts = Counter(status for _, status, _ in self.tasks)
        isolated = counts[NOW]
        selected = next((s for s in (self.campaign, self.parent, self.permission) if s != NOW), NOW)
        linked = isolated if selected == NOW else 0
        lines = [
            "Campaign preview · supplied rehearsal snapshot only · no authority to send",
            f"Selected campaign · {selected}",
            f"Membership · {self.campaign}    Selected parent and queue · {self.parent}    Grant · {self.permission}",
            f"Theoretical starts left {self.headroom if self.headroom is not None else UNKNOWN} · "
            f"fit unsigned terms {self.conditional} · dispatchable in this fixture {isolated} · verified for selected parent {linked}",
            "Queue · " + " · ".join(f"{s} {counts[s]}" for s in (NOW, WAIT, DECIDE, UNKNOWN)),
        ]
        if private:
            lines.extend(self.details)
            lines.extend(f"{name} · {status} · {why}" for name, status, why in self.tasks)
        lines.append("Refresh after any journal, selection, receipt, roster, grant or clock change and before every send.")
        return "\n".join(lines)
