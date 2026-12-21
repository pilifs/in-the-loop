"""Recompute the check on the version sent. No client access."""
import clinic
import council_check
import press_history
import production
import room_check
from itl_inference import decode, pin, require


def gates(plan, job):
    post = plan.posts[job]
    if post.turn.stage in ("attack5", "advance"):
        for i in post.stories:
            yield f"{plan.picks[i]}-{i}"


class Review(room_check.Review):
    assignment = "clinic/assignment"

    def __init__(self, directory, expected, parent, original):
        self.directory = directory
        require(not (directory / "calls").is_symlink(), "unexpected link")
        lock = decode(press_history._checked(directory / "lock.json", expected))

        def checked(name):
            return press_history._checked(directory / name, lock[name])

        c = self.contract = decode(checked("contract.json"))
        require(c["schema"] == "clinic/v1" and c["workflow"] == "clinic" and c["start"] == 7
                and c["profile"] == "mixed" and c["effort"] == "low" and c["research"] is False
                and c["vehicle"] == "bicycle" and c["agents"] in (10, 1000)
                and type(c["seed"]) is int, "clinic contract differs")
        self.agents = production.roster("mixed", "swarm", c["agents"])
        require(c["roster"] == [vars(a) for a in self.agents], "clinic roster differs")
        require(1 <= c["workers"] <= 192 and c["deadline"] > 0 and
                c["credits"] >= clinic.maximum(c["agents"]), "invalid clinic limits")
        self.card = press_history._checked(directory / "assignment.md", c["inputs"]["assignment"])
        self.lines = checked("events.jsonl").splitlines(keepends=True)
        stats = decode(checked("resources.json"))
        require(stats["calls"] == len(self.lines) <= c["credits"] and stats["exception"] is None
                and 1 <= stats["peak_calls"] <= c["workers"]
                and len(checked("samples.jsonl").splitlines()) == stats["samples"], "incomplete log")
        self.parent = council_check.Review(parent, c["parent"], original)
        self.parent.check()
        self.h, self.values = self.parent.h, self.parent.values
        require(self.h.revision == c["inventory"] and self.agents == self.parent.agents,
                "wrong council inventory")
        self.h.add(self.assignment, "assignment", "clinic/assignment.md", facts=dict(
            sha256=pin(self.card), contract_sha256=lock["contract.json"], lock=expected,
            parent=c["parent"], inventory=c["inventory"], seed=c["seed"],
            sources=c["sources"], versions=c["versions"]))
        self.answers = self.parent.answers.copy()
        self.events, self.initial = {}, {}

    def controls(self, job, t):
        yield from super().controls(job, t)
        for key in gates(self.plan, job):
            yield ("uses", "field/test-" + key + "/choice", "reopen on miss or FIX")

    def batch(self, turns):
        # Reports are checked inputs, never model replies. Register each once
        # even when two participants were given the same result.
        for job in turns:
            key = self.plan.feedback.get(job)
            if not key:
                continue
            ref = "field/test-" + key + "/choice"
            if ref in self.values:
                continue
            i = self.plan.posts[job].stories[0]
            word, old = self.plan.word[i], self.plan.parent.parent.word[i]
            counts = clinic.inspect(self.answers[key].value, word, old)
            raw = production.compact(clinic.report(counts, word, old)).encode()
            self.values[ref] = raw
            self.h.add(ref, "check", "clinic/literal-v1", mode="derived",
                       facts=dict(**counts, word=word, old=old, sha256=pin(raw), bytes=len(raw)),
                       links=[("from", f"field/{self.answers[key].id}/choice", "whole manuscript"),
                              ("uses", self.assignment, "edition by parent seed and story")])
        return super().batch(turns)

    def check(self):
        self.plan = clinic.Clinic(self.agents, self.parent.plan, self.contract["seed"], self.batch)
        self.plan.play()
        require(len(self.events) == len(self.lines), "extra clinic turns")
        for i in self.plan.stories:
            require(self.initial[f"quiet-{i}"] == self.initial[f"twin-{i}"]
                    != self.initial[f"report-{i}"], "control bytes differ")
        return self.plan
