"""Verify every recorded attempt, including an interrupted blind reading batch."""
import appeal
import desk
import hearing_check
import packet
from room_review import identities
from itl_inference import encode, pin, require


def snapshot(directory):
    """Pin an incomplete observation separately. Never write a completion lock."""
    require(not (directory/"lock.json").exists(), "use the completed recording")
    files = {}
    for name in ("contract.json","events.jsonl","resources.json","samples.jsonl"):
        path = directory/name
        require(path.is_file() and not path.is_symlink(), "missing interruption evidence")
        files[name] = packet.pin(path)
    return dict(schema="appeal-interruption/v1", files=files)


class Capture(appeal.Appeal):
    """Only the first rereading wave may be left open. No subsequent dispatch."""
    def play(self):
        self.missing = set()
        try:
            super().play()
        except desk.IncompleteBatch as batch:
            wave = {t.stage[-1] for t in self.pending.values()}
            require(wave=={"1"} and all(t.stage[:-1] in appeal.SLOTS for t in self.pending.values()),
                    "interruption outside first rereading")
            self.missing = self.pending.keys()-batch.answers.keys()
            self.answers.update(batch.answers)
            for k in self.pending:
                value = batch.answers[k].value.strip().upper() if k in batch.answers else None
                self.posts[k].code = value if value in self.posts[k].options else "?"
            self.finalists = []


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "appeal", 10, appeal, hearing_check.Review
    form = staticmethod(appeal.form)

    def __init__(self, *args, interrupted=False):
        self.interrupted = interrupted
        super().__init__(*args)

    def receipt(self, directory, expected):
        if not self.interrupted:
            return super().receipt(directory, expected)
        record = snapshot(directory)
        require(pin(encode(record))==expected, "interruption snapshot differs")
        return record["files"]

    def check(self):
        p = self.plan = Capture(self.agents, self.parent.plan, self.contract["seed"], self.batch)
        p.play()
        require(len(self.events)==len(self.lines) and bool(p.missing)==self.interrupted,
                "inconsistent appeal ending")
        for i in p.active:
            texts, prompts = [], []
            for n in range(p.rounds[i]+1):
                manuscript = p.base[i] if n == 0 else f"rework{n}-{i}"
                keys = [f"{s}{n}-{i}" for s in appeal.SLOTS]
                starts = {self.initial[k] for k in keys if k in self.initial}
                require(len(starts)<=1, "readers saw different initial bytes")
                if starts:
                    texts.append(p.answers[manuscript].value)
                    prompts.append(starts.pop())
            require(identities(texts)==identities(prompts), "blind inputs differed from texts")
        return p
