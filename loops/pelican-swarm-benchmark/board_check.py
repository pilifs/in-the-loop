"""Verify each completed attempt and its ordered handoffs in all four runs."""
import board
import clinic_check
import press_history
import production
import room_check
from itl_inference import decode, pin, require


class Continuation(room_check.Review):
    """Bind one more writing stage to its verified predecessor."""

    def receipt(self, directory, expected):
        return decode(press_history._checked(directory / "lock.json", expected))

    def __init__(self, directory, expected, parent, *earlier):
        workflow = self.workflow
        self.assignment = workflow + "/assignment"
        self.directory = directory
        require(not (directory / "calls").is_symlink(), "unexpected link")
        lock = self.receipt(directory, expected)

        def checked(name):
            return press_history._checked(directory / name, lock[name])

        c = self.contract = decode(checked("contract.json"))
        require(c["schema"] == workflow+"/v1" and c["workflow"] == workflow and c["start"] == self.start
                and c["profile"] == "mixed" and c["effort"] == "low" and c["research"] is False
                and c["vehicle"] == "bicycle" and c["agents"] in (10, 1000)
                and type(c["seed"]) is int, "continuation contract differs")
        self.agents = production.roster("mixed", "swarm", c["agents"])
        require(c["roster"] == [vars(a) for a in self.agents], "continuation roster differs")
        require(1 <= c["workers"] <= 320 and c["deadline"] > 0 and
                c["credits"] >= self.scheduler.maximum(c["agents"]), "invalid continuation limits")
        self.card = press_history._checked(directory / "assignment.md", c["inputs"]["assignment"])
        self.lines = checked("events.jsonl").splitlines(keepends=True)
        stats = decode(checked("resources.json"))
        require(stats["calls"] == len(self.lines) <= c["credits"] and (stats["exception"] == "RuntimeError" if self.interrupted else stats["exception"] is None)
                and 1 <= stats["peak_calls"] <= c["workers"]
                and len(checked("samples.jsonl").splitlines()) == stats["samples"], "incomplete log")
        self.parent = self.predecessor(parent, c["parent"], *earlier)
        self.parent.check()
        self.h, self.values = self.parent.h, self.parent.values
        require(self.h.revision == c["inventory"] and self.agents == self.parent.agents,
                "wrong parent inventory")
        self.h.add(self.assignment, "assignment", self.assignment+".md", facts=dict(
            sha256=pin(self.card), contract_sha256=lock["contract.json"],
            **({"interrupted_snapshot":expected} if self.interrupted else {"lock":expected}),
            parent=c["parent"], inventory=c["inventory"], seed=c["seed"],
            sources=c["sources"], versions=c["versions"]))
        self.answers = self.parent.answers.copy()
        self.events, self.initial = {}, {}
        # The prior event lines and retry details are already in the ledger.
        # Retain only the attempt numbers needed to regenerate portable tables.
        self.parent.lines.clear()
        self.parent.initial.clear()
        self.parent.events = {k:dict(attempt=v["attempt"]) for k,v in self.parent.events.items()}


class Review(Continuation):
    workflow, start, scheduler, predecessor = "board", 8, board, clinic_check.Review

    def __init__(self, directory, expected, parent, council, original):
        super().__init__(directory, expected, parent, council, original)
        for earlier in (self.parent.parent, self.parent.parent.original):
            earlier.lines.clear()
            earlier.initial.clear()
            earlier.events = {k:dict(attempt=v["attempt"]) for k,v in earlier.events.items()}

    def check(self):
        p = self.plan = board.Board(self.agents, self.parent.plan, self.contract["seed"], self.batch)
        p.play()
        require(len(self.events) == len(self.lines), "extra board turns")
        for i in p.active:
            for n in range(1, p.rounds[i]+1):
                brief, echo, file = (self.initial[f"{s}{n}-{i}"] for s in board.EDITS)
                require(brief == echo != file, "control inputs differ")
        return p
