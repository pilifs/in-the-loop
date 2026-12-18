"""Verify worker requests, literal reports and blind readings across five sessions."""
import board_check
import clinic
import hearing
import production
from itl_inference import pin, require


class Review(board_check.Continuation):
    workflow, start, scheduler, predecessor = "hearing", 9, hearing, board_check.Review
    form = staticmethod(hearing.form)

    def batch(self, turns):
        p = self.plan
        for job in turns:
            key = p.feedback.get(job)
            if not key:
                continue
            ref = "field/literal-" + key + "/choice"
            if ref in self.values:
                continue
            i = p.posts[job].stories[0]
            word, old = p.word[i], p.old[i]
            counts = clinic.inspect(self.answers[key].value, word, old)
            raw = production.compact(clinic.report(counts, word, old)).encode()
            self.values[ref] = raw
            self.h.add(ref, "check", "clinic/literal-v1", mode="derived",
                       facts=dict(**counts, word=word, old=old, sha256=pin(raw), bytes=len(raw)),
                       links=[("from", f"field/{self.answers[key].id}/choice", "whole manuscript"),
                              ("uses", self.assignment, "edition by parent seed and story")])
        start = len(self.events)
        answers = super().batch(turns)
        # Each barrier has already sealed the exact input spans. The schedule
        # and portable tables need the source IDs, not repeated rendered bodies.
        for turn in turns.values():
            turn.parents.clear()
        for j in range(start,len(self.events)):
            self.lines[j] = b""
        return answers

    def check(self):
        prior = self.parent.plan
        while prior:
            for item in prior.posts.values():
                if item.turn.stage != "blind":  # original anonymous ballot identities
                    item.turn.parents.clear()
            prior = getattr(prior,"parent",None)
        p = self.plan = hearing.Hearing(self.agents, self.parent.plan, self.contract["seed"], self.batch)
        p.play()
        require(len(self.events) == len(self.lines), "extra hearing turns")
        for i in p.active:
            for n in range(1, p.rounds[i]+1):
                suffix = f"{n}-{i}"
                opened = p.posts["lookup"+suffix].code == "OPEN"
                memo, link, push = (self.initial[s+suffix] for s in hearing.EDITS)
                require(memo != push and link == (push if opened else memo), "lookup inputs differ")
                # Every anonymous judge gets only the objection and this
                # version. Equal text must give equal first inputs and vice versa.
                keys = [p.previous["memo"+suffix], *(a+suffix for a in hearing.EDITS)]
                texts = [p.answers[k].value for k in keys]
                starts = [self.initial["rate"+a+suffix] for a in hearing.VERSIONS]
                require(all((x==y)==(starts[j]==starts[k])
                            for j,x in enumerate(texts) for k,y in enumerate(texts[:j])),
                        "blind inputs differ from manuscript identities")
        return p
