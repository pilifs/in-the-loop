"""Check each request through the last observed barrier of the paired debates."""
import appeal_check
import appeal_review
import desk
import forum
import hearing_check
from itl_inference import encode, pin, require


def snapshot(directory):
    return dict(appeal_check.snapshot(directory), schema="forum-interruption/v1")


class Source(forum.Interrupted):
    def check(self):
        p = super().check()
        # Save the status of failed as well as successful attempts before
        # the continuation drops the earlier event details.
        self.tables = appeal_review.tables(self)
        return p


class Capture(forum.Forum):
    def play(self):
        self.missing = set()
        try:
            super().play()
        except desk.IncompleteBatch as batch:
            self.missing = self.pending.keys()-batch.answers.keys()
            self.answers.update(batch.answers)
            for k in self.pending:
                post = self.posts[k]
                if post.options:
                    code = batch.answers[k].value.strip().upper() if k in batch.answers else None
                    post.code = code if code in post.options else "?"


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "forum", 11, forum, Source
    form = staticmethod(forum.form)

    def __init__(self, *args, interrupted=False):
        self.interrupted = interrupted
        super().__init__(*args)

    def receipt(self, directory, expected):
        if not self.interrupted:
            return super().receipt(directory,expected)
        record = snapshot(directory)
        require(pin(encode(record))==expected, "interruption snapshot differs")
        return record["files"]

    def check(self):
        p = self.plan = Capture(self.agents,self.parent.plan,self.contract["seed"],self.batch)
        p.play()
        require(len(self.events)==len(self.lines) and bool(p.missing)==self.interrupted,
                "inconsistent forum ending")
        for i in p.active:
            keys = [f"forum{s}-{i}" for s in forum.SLOTS]
            if not any(k in self.initial for k in keys):
                continue
            same = p.answers[p.books["hold",i]].value == p.answers[p.books["open",i]].value
            for j,k in enumerate(keys):
                for n,other in enumerate(keys[:j]):
                    if k in self.initial and other in self.initial:
                        require((self.initial[k]==self.initial[other])==(same or n//2==j//2),
                                "anonymous inputs differ from ballot order")
        return p
