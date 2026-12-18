"""Reopen a private writing room at its completion pin. No model access."""
import desk
import press_history
import production
import rooms
from itl_inference import Ledger, decode, pin, require


class Review(desk.Review):
    """Replay the live schedule with checked contributions in place of clients."""
    combine_fields = True

    def __init__(self, directory, expected):
        self.directory = directory
        require(not (directory / "calls").is_symlink(), "unexpected link")
        lock = decode(press_history._checked(directory / "lock.json", expected))

        def checked(name):
            return press_history._checked(directory / name, lock[name])

        c = self.contract = decode(checked("contract.json"))
        require(c["schema"] == "rooms/v1" and c["workflow"] == "rooms" and c["start"] == 5
                and c["profile"] == "mixed" and c["effort"] == "low" and c["research"] is False
                and c["vehicle"] == "bicycle" and c["agents"] in (10, 1000)
                and type(c["seed"]) is int, "writing room contract differs")
        self.agents = production.roster("mixed", "swarm", c["agents"])
        require(c["roster"] == [vars(a) for a in self.agents], "writing room roster differs")
        require(1 <= c["workers"] <= 192 and c["deadline"] > 0 and
                c["credits"] >= rooms.maximum(c["agents"]), "invalid writing room limits")
        self.card = press_history._checked(directory / "assignment.md", c["inputs"]["assignment"])
        self.lines = checked("events.jsonl").splitlines(keepends=True)
        stats = decode(checked("resources.json"))
        require(stats["calls"] == len(self.lines) <= c["credits"] and stats["exception"] is None
                and 1 <= stats["peak_calls"] <= c["workers"]
                and len(checked("samples.jsonl").splitlines()) == stats["samples"], "incomplete log")
        self.h = Ledger()
        self.h.add(self.assignment, "assignment", "assignment.md", facts=dict(
            sha256=pin(self.card), contract_sha256=lock["contract.json"], lock=expected,
            seed=c["seed"], sources=c["sources"], versions=c["versions"]))
        self.events, self.answers, self.values, self.initial = {}, {}, {}, {}

    def controls(self, job, t):
        # Prompt spans record only the fields supplied to the client. A vote
        # can determine whose story advances without being sent to the reader.
        for key in self.plan.posts[job].controls:
            yield ("uses", f"field/{self.answers[key].id}/choice", "dispatch control")

    def check(self):
        self.plan = rooms.Rooms(self.agents, self.contract["seed"], self.batch)
        self.plan.play()
        require(len(self.events) == len(self.lines), "extra attempts")
        for i in self.plan.stories:
            # Retries may add a corrective instruction on only one arm.
            require(self.initial[f"full-{i}"] == self.initial[f"repeat-{i}"], "control prompt differs")
        return self.plan
