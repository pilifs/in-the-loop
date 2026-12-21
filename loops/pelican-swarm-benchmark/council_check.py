"""Reopen a private council at its completion pin. No model access."""
import council
import press_history
import production
import room_check
from itl_inference import decode, pin, require


class Review(room_check.Review):
    """Replay the live schedule with checked contributions in place of clients."""
    assignment = "council/assignment"

    def __init__(self, directory, expected, parent):
        self.directory = directory
        require(not (directory / "calls").is_symlink(), "unexpected link")
        lock = decode(press_history._checked(directory / "lock.json", expected))

        def checked(name):
            return press_history._checked(directory / name, lock[name])

        c = self.contract = decode(checked("contract.json"))
        require(c["schema"] == "council/v1" and c["workflow"] == "council" and c["start"] == 6
                and c["profile"] == "mixed" and c["effort"] == "low" and c["research"] is False
                and c["vehicle"] == "bicycle" and c["agents"] in (10, 1000)
                and type(c["seed"]) is int, "council contract differs")
        self.agents = production.roster("mixed", "swarm", c["agents"])
        require(c["roster"] == [vars(a) for a in self.agents], "council roster differs")
        require(1 <= c["workers"] <= 192 and c["deadline"] > 0 and
                c["credits"] >= council.maximum(c["agents"]), "invalid council limits")
        self.card = press_history._checked(directory / "assignment.md", c["inputs"]["assignment"])
        self.lines = checked("events.jsonl").splitlines(keepends=True)
        stats = decode(checked("resources.json"))
        require(stats["calls"] == len(self.lines) <= c["credits"] and stats["exception"] is None
                and 1 <= stats["peak_calls"] <= c["workers"]
                and len(checked("samples.jsonl").splitlines()) == stats["samples"], "incomplete log")
        self.original = room_check.Review(parent, c["parent"])
        self.original.check()
        self.h, self.values = self.original.h, self.original.values
        require(self.h.revision == c["inventory"] and self.agents == self.original.agents,
                "wrong parent inventory")
        self.h.add(self.assignment, "assignment", "council/assignment.md", facts=dict(
            sha256=pin(self.card), contract_sha256=lock["contract.json"], lock=expected,
            parent=c["parent"], inventory=c["inventory"], seed=c["seed"],
            sources=c["sources"], versions=c["versions"]))
        self.answers = self.original.answers.copy()
        self.events, self.initial = {}, {}

    def check(self):
        self.plan = council.Council(self.agents, self.original.plan, self.contract["seed"], self.batch)
        self.plan.play()
        require(len(self.events) == len(self.lines), "extra attempts")
        for i in self.plan.stories:
            def same(a, b):
                return self.initial[f"{a}-{i}"] == self.initial[f"{b}-{i}"]
            require(same("bare","copy") and same("forward","same"), "control bytes differ")
            require(same("bare","recall") == (self.plan.requests[i] not in council.DEBATES),
                    "lookup path differs")
            require(same("forward","reverse") ==
                    (self.answers[f"bare-{i}"].value == self.answers[f"recall-{i}"].value),
                    "ballot reversal differs")
        return self.plan
