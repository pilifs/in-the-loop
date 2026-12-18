"""Verify each completed attempt and its ordered handoffs in all four runs."""
import board
import clinic_check
import press_history
import production
import room_check
from itl_inference import decode, pin, require


class Review(room_check.Review):
    assignment = "board/assignment"

    def __init__(self, directory, expected, parent, council, original):
        self.directory = directory
        require(not (directory / "calls").is_symlink(), "unexpected link")
        lock = decode(press_history._checked(directory / "lock.json", expected))

        def checked(name):
            return press_history._checked(directory / name, lock[name])

        c = self.contract = decode(checked("contract.json"))
        require(c["schema"] == "board/v1" and c["workflow"] == "board" and c["start"] == 8
                and c["profile"] == "mixed" and c["effort"] == "low" and c["research"] is False
                and c["vehicle"] == "bicycle" and c["agents"] in (10, 1000)
                and type(c["seed"]) is int, "board contract differs")
        self.agents = production.roster("mixed", "swarm", c["agents"])
        require(c["roster"] == [vars(a) for a in self.agents], "board roster differs")
        require(1 <= c["workers"] <= 320 and c["deadline"] > 0 and
                c["credits"] >= board.maximum(c["agents"]), "invalid board limits")
        self.card = press_history._checked(directory / "assignment.md", c["inputs"]["assignment"])
        self.lines = checked("events.jsonl").splitlines(keepends=True)
        stats = decode(checked("resources.json"))
        require(stats["calls"] == len(self.lines) <= c["credits"] and stats["exception"] is None
                and 1 <= stats["peak_calls"] <= c["workers"]
                and len(checked("samples.jsonl").splitlines()) == stats["samples"], "incomplete log")
        self.parent = clinic_check.Review(parent, c["parent"], council, original)
        self.parent.check()
        self.h, self.values = self.parent.h, self.parent.values
        require(self.h.revision == c["inventory"] and self.agents == self.parent.agents,
                "wrong clinic inventory")
        self.h.add(self.assignment, "assignment", "board/assignment.md", facts=dict(
            sha256=pin(self.card), contract_sha256=lock["contract.json"], lock=expected,
            parent=c["parent"], inventory=c["inventory"], seed=c["seed"],
            sources=c["sources"], versions=c["versions"]))
        self.answers = self.parent.answers.copy()
        self.events, self.initial = {}, {}
        # The prior event lines and retry details are already in the ledger.
        # Retain only the attempt numbers needed to regenerate portable tables.
        for earlier in (self.parent, self.parent.parent, self.parent.parent.original):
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
