"""What a rehearsal has seen, in neutral facts, and what must hold in every run whatever the scenario.

A fact says what somebody outside the campaign could see. It says nothing about how a component keeps it. The life of a campaign
is the one of the reviewed contract, factory/campaigns.md. The states of a task come from the page of Q110. In the rehearsal a
reader for each component turns its records into these facts, and only `FACTS` and `WORDS` may need another word.
"""
from __future__ import annotations

# kind: the fields it always has, and those it may have. `owner` is a campaign, or an ordinary round.
FACTS = {
    "campaign": ("owner state", "manager generation parent base check requires receipt open why by repair submission trial"),
    "seats": ("owner seats result", "why"),                          # worker and reviewer of a pair, then those of the next
    "session": ("seat number", ""),                                  # a new number once the seat has another assignment
    "grant": ("owner state", "why by"),                              # of EVERYTHING: stopped, open
    "approved": ("id by", ""),                                       # somebody signs one ordinary message, which may go to several pairs
    "message": ("id owner to what about result", "generation session why"),  # `sent` is each attempt, the others what became of it
    "effect": ("message", ""),                                       # the recipient acts on it
    "task": ("owner task state", "pair round revision base needs after by why"),
    "question": ("id owner about state", "by"),
    "review": ("owner revision base verdict", "task"),               # of one contribution, or without a task of the whole
    "check": ("owner revision check result", "covers"),              # the contributions whose own checks belong to it
    "conflict": ("owner revision head", "affected"),
    "head": ("owner before result", "after adds why mainline affected contains edits step"),  # contains: what is in it, edits: what no automatic merge gives
    "step": ("id owner before after adds", ""),                      # a decision to move the branch that is recorded, and hasn't moved it yet
    "joined": ("owner seat task", ""),                               # a seat is in a round. No record names the task of an ordinary one, so the round stands for it
    "closed": ("owner seat task", ""),                               # a seat closes its round itself, which it may at any time. A message can only ask for it
    "freeze": ("owner revision base", ""),                           # what goes to the review of the whole. An older attempt is worth nothing from then on
    "tried": ("owner would why", "by"),                              # a step that was refused, and the facts that it would have made
    "hold": ("revision state", "owner"),                             # of a revision, or with an owner of a whole campaign for this one reason
    "submit": ("id owner candidate base contains result", "why"),    # what else it would bring to the line, by Git
    "answered": ("id owner receipt", ""),                            # somebody asks for an accepted return once more, and the writer shows this receipt
    "line": ("before after brings receipt", "edits"),                # edits: in what it differs from the automatic merge of the two
    "link": ("owner task receipt", ""),
    "kept": ("owner revision", ""),                                  # still readable after the end
    "published": ("revision where", ""),
    "trouble": ("what", "who"),                                      # what the rehearsal itself put in
}
ANY = ("time", "ref")  # of any fact: seconds, and the event or receipt that it was read from
# `by` is who decided: `manager`, `dispatcher` or a person by name. A person's decision reaches the contract through the dispatcher,
# so a reader writes `manager` for everything that the manager's own session called, whoever is said to have wanted it.
WORDS = {"campaign": ("admitted", "active", "paused", "consolidating", "closed", "abandoned"),
         "task": ("selectable", "assigned", "active", "blocked", "reviewed", "on branch", "superseded", "dropped"),
         "seats": ("taken", "refused", "freed"), "grant": ("open", "spent", "revoked", "stopped"),
         "message": ("sent", "unknown", "received", "refused", "withdrawn"), "question": ("open", "answered"),
         "review": ("yes", "no"), "check": ("passed", "failed", "skipped", "unavailable"), "head": ("advanced", "refused"),
         "hold": ("on", "off"), "submit": ("accepted", "refused", "unknown", "never-sent")}
WORK = ("start", "follow-up", "revision")  # messages that give work. Others ask, answer or close
ONCE = ("start", "close")                  # messages that a seat gets once for a task
EVERYTHING = "everything"                  # the owner of the global stop
OVER = ("closed", "abandoned")
STILL = ("selectable", "on branch", "superseded")  # what a paused campaign records about no task. A review that comes in is evidence and stays
NEXT = {"admitted": ("active", "paused", "abandoned"), "active": ("paused", "consolidating", "abandoned"),  # from a pause it goes back or ends
        "consolidating": ("paused", "closed", "abandoned")}
PERSON = "Filip"
NO_MESSAGE = ("The dispatcher sends a correction only after a negative review. Here a contribution with a positive one has to change, because it doesn't "
              "fit the others. No message can say that yet, and a negative review must not be made up for it.")


def valid(fact):
    """Refuse a fact that a reader has got wrong, so that a mistake there never passes for something seen."""
    if fact.get("kind") not in FACTS:
        raise ValueError(f"no fact is called {fact.get('kind')!r}")
    must, may = (words.split() for words in FACTS[fact["kind"]])
    if missing := [name for name in must if name not in fact]:
        raise ValueError(f"{fact['kind']} without {', '.join(missing)}")
    if extra := set(fact) - {"kind", *must, *may, *ANY}:
        raise ValueError(f"{fact['kind']} with unknown {', '.join(sorted(extra))}")
    word = fact.get("state") or fact.get("result") or fact.get("verdict")
    if fact["kind"] in WORDS and word not in WORDS[fact["kind"]]:
        raise ValueError(f"{fact['kind']}: {word!r} is no word for it")
    if fact["kind"] == "tried":
        if not fact["would"]:
            raise ValueError("tried without what it would have done")
        fact["would"] = [valid(dict(one)) for one in fact["would"]]
    if word == "refused" and not fact.get("why"):
        raise ValueError(f"a refused {fact['kind']} says why")
    if fact["kind"] == "seats" and len(fact["seats"]) % 2 and fact["result"] != "freed":
        raise ValueError("seats come as pairs, the worker and then the reviewer")
    return fact


class Seen:
    """The facts of one run in their order. `broken` lists what must never happen and did, `gaps` why even a good run is no demonstration yet."""

    def __init__(self, facts, known=False):
        self.facts = list(facts) if known else [valid(dict(fact)) for fact in facts]
        self.broken, self.gaps = [], []
        self.tip = None                                                           # of the line
        self.life, self.owners, self.pairs, self.sessions = {}, {}, {}, {}        # by campaign, and by seat
        self.partner = {}
        self.grants, self.messages, self.used, self.questions = {}, {}, set(), {}
        self.unclosed = set()                                                     # (owner, seat, task) with work and no close since
        self.tasks, self.verdicts, self.checks, self.held = {}, {}, {}, set()     # by owner and task, by owner and revision
        self.judged, self.looked = {}, {}                                         # when each verdict and each check came
        self.heads, self.on, self.private, self.superseded = {}, {}, {}, set()    # the private branches, and whose a revision is
        self.frozen, self.repairs = {}, {}                                        # the last freeze and any one authorised correction
        self.reasons = {}                                                         # why a whole campaign is on hold
        self.tops, self.steps, self.resumed = {}, {}, {}                          # what the branch has stood at, a step still to be made, the last end of a pause
        self.given, self.assigned = {}, {}                                        # (when, session) of the last message that gave a seat a task, and when that began
        self.inside = {}                                                          # by campaign and head, the contributions in it
        self.returns = {}                                                         # the last freeze, also when it counts no more
        self.since, self.sent, self.before = {}, {}, {}                           # when a task got onto the branch, when an attempt was made, `then` at each position
        self.submitted, self.lines, self.linked, self.arrived = {}, [], set(), {}  # the last: revision on the line, and who landed it
        for at, fact in enumerate(self.facts):
            self.at = at
            getattr(self, "_" + fact["kind"], lambda _: None)(fact)

    def wrong(self, why):
        self.broken.append(f"fact {self.at + 1}: {why}")

    def find(self, kind, after=-1, before=None, **fields):
        """[(position, fact)] of this kind between two positions whose fields are as given. A set means any of these."""
        rows = list(enumerate(self.facts))[after + 1:before]
        return [(at, fact) for at, fact in rows if fact["kind"] == kind and all(
            fact.get(name) in want if isinstance(want, (set, frozenset, tuple)) else fact.get(name) == want for name, want in fields.items())]

    def then(self, at):
        """What was known before the fact at this position."""
        if at not in self.before:
            self.before[at] = Seen(self.facts[:at], known=True)
        return self.before[at]

    def after(self, *facts):
        """What would be wrong only through these facts, if they came next."""
        return Seen([*self.facts, *map(valid, map(dict, facts))], known=True).broken[len(self.broken):]

    def pair(self, seat):
        return self.pairs.get(seat) or seat.rpartition("-")[0]

    # Who belongs to whom.

    def can_reopen(self, owner, fact):
        """Require the dispatcher's decision about a specific failed attempt. Silence from the writer proves nothing."""
        if owner not in self.frozen:
            return False
        frozen, head, base = self.frozen[owner]
        submission = self.submitted.get(fact.get("submission"), {})
        task, trial = fact.get("repair"), fact.get("trial")
        if (fact.get("by") != "dispatcher" or head != self.heads[owner] or self.tip == base
                or self.grants.get(EVERYTHING) == "stopped" or self.grants.get(owner) == "revoked"
                or self.tasks.get((owner, task), {}).get("state") != "on branch"
                or self.held.intersection(self.on[owner] | {head, self.tip, trial}) or self.reasons.get(owner)
                or submission.get("owner") != owner or submission["candidate"] != head or submission["base"] != base
                or submission["result"] not in ("refused", "never-sent")
                or any(row.get("landed") or row["result"] in ("accepted", "unknown")
                       for row in self.submitted.values() if row["owner"] == owner)):
            return False
        moved = self.find("line", after=frozen, before=self.at)
        if not moved:
            return False
        changed = moved[-1][0]
        if trial == self.tip:
            return bool(self.find("conflict", owner=owner, after=changed, before=self.at, head=head, revision=trial, affected=task))
        checked = self.checks.get((owner, trial, self.life[owner]["check"]), {})
        refused = [at for at, row in self.find("head", owner=owner, result="refused", mainline=self.tip, affected=task,
                                              after=changed, before=self.at) if row["before"] == head and row.get("after") == trial]
        return bool(refused and checked.get("result") == "failed" and task in checked.get("covers", ())
                    and checked in self.facts[changed + 1:refused[-1]])

    def _campaign(self, fact):
        owner, new = fact["owner"], {name: value for name, value in fact.items() if name not in ("kind", "owner")}
        if owner not in self.life:
            if fact["state"] != "admitted" or not {"manager", "generation", "parent", "base", "check", "requires"} <= set(new):
                return self.wrong(f"{owner} begins without its admission")
            for other, life in self.life.items():
                if life["parent"] == new["parent"]:
                    self.wrong(f"{owner} takes {new['parent']}, the parent of {other}")
                if life["manager"] == new["manager"] and other in self.owners.values():
                    self.wrong(f"{owner} takes {new['manager']}, the manager of {other}")
            self.heads[owner], self.on[owner], self.tops[owner] = new["base"], set(), {new["base"]}
            self.tip = self.tip or new["base"]
        life = self.life.setdefault(owner, {})
        was, now = life.get("state"), fact["state"]
        if was in OVER:
            return self.wrong(f"{owner} was {was} and is {now} now")
        if (was, now) == ("consolidating", "active") and self.can_reopen(owner, fact):
            task = fact["repair"]
            self.repairs[owner] = dict(task=task, previous=self.tasks[owner, task], head=self.heads[owner], line=self.tip, generation=self.life[owner]["generation"])
        elif was and now != was and now not in (NEXT[was] if was != "paused" else (life["before"], "abandoned")):
            self.wrong(f"{owner} goes from {was} to {now}")
        if self.reasons.get(owner) and was != now and now in ("active", "consolidating", "closed"):  # a pause, another manager and giving up stay possible
            self.wrong(f"{owner} is {now} while it is on hold")
        if now == "paused" != was:
            life["before"] = was
        if was == "paused" != now:
            self.resumed[owner] = self.at
            self.frozen.pop(owner, None)  # what was reviewed before the pause has to be frozen and reviewed again
        manager, number = new.get("manager", life.get("manager")), new.get("generation", life.get("generation"))
        if replaced := was and (manager, number) != (life["manager"], life["generation"]):
            if manager == life["manager"]:
                self.wrong(f"{owner} gets generation {number} without another manager")
            elif number != life["generation"] + 1:
                self.wrong(f"{owner} gets the manager {manager} without the next generation")
            if not was == now == "paused":
                self.wrong(f"{owner} gets another manager or generation and isn't paused")
        if fact.get("by") not in (None, "manager", "dispatcher", PERSON):
            self.wrong(f"{owner} is {now} by {fact['by']}, who has no say in it")
        if was and now != was and not fact.get("by") and (gap := f"nobody says who decided that {owner} is {now}") not in self.gaps:
            self.gaps.append(gap)
        if fact.get("repair") and (was, now) != ("consolidating", "active"):
            self.wrong(f"{owner} is reopened while it is {was}")
        # A manager may pause and consolidate. Everything else is decided above them, also the end of a pause.
        if fact.get("by") == "manager" and (replaced or now != was and now != "paused" and (was, now) != ("active", "consolidating")):
            self.wrong(f"{owner} is {now} by a decision that its manager can't make")
        if was != now == "consolidating" and (left := sorted(task for (of, task), row in self.tasks.items() if of == owner and row["state"] in ("assigned", "active", "blocked")) or self.owed(owner)):
            self.wrong(f"{owner} consolidates, and {', '.join(left)} is still open")
        if was == "active" and now == "consolidating":
            if left := self.unfinished(owner, lambda seat, task: True):
                self.wrong(f"{owner} consolidates, and {left}")
            repair = self.repairs.pop(owner, None)
            if repair and (not repair.get("merged") or self.tasks[owner, repair["task"]]["state"] != "on branch"):
                self.wrong(f"{owner} freezes again without the correction")
            self.frozen.pop(owner, None)
        if changed := [name for name in ("parent", "base", "check", "requires") if name in new and life.get(name, new[name]) != new[name]]:
            self.wrong(f"{owner} changes what it was admitted with: {', '.join(changed)}")
        life.update(new)
        mine = sum(of == owner for of in self.owners.values())
        if fact["state"] == "active" and mine not in range(4, 11, 2):
            self.wrong(f"{owner} is at work with {mine} seats, which isn't two to five pairs")
        landed = [name for name, row in self.submitted.items() if row.get("landed") == owner]
        if fact["state"] in OVER:
            asked = {name for name, row in self.questions.items() if row["owner"] == owner and row["state"] == "open"}
            if left := (asked | set(self.owed(owner))) - set(fact.get("open") or []):
                self.wrong(f"{owner} ends and doesn't name what is open: {', '.join(sorted(left))}")
        if fact["state"] == "closed" and fact.get("receipt") not in landed:
            self.wrong(f"{owner} closes without the receipt of its landing")
        if fact["state"] == "closed" and (left := [task for task in life["requires"] if (owner, task) not in self.linked
                                                   and self.tasks.get((owner, task), {}).get("state") != "dropped"]):
            self.wrong(f"{owner} closes, and {', '.join(left)} names no receipt")
        if fact["state"] == "abandoned" and landed:
            self.wrong(f"{owner} is abandoned after it has landed")

    def owed(self, owner):
        """The required tasks that are neither on the private branch nor dropped."""
        return [task for task in self.life[owner]["requires"] if self.tasks.get((owner, task), {}).get("state") not in ("on branch", "dropped")]

    def _freeze(self, fact):
        owner, at = fact["owner"], (fact["revision"], fact["base"])
        if self.life.get(owner, {}).get("state") != "consolidating" or at != (self.heads[owner], self.tip) or owner in self.steps:
            return self.wrong(f"{owner} freezes something else than its settled branch on the line as it is")
        came = {row["result"] for name, row in self.submitted.items() if owner in self.returns and row["owner"] == owner and self.sent[name] > self.returns[owner][0]}
        if owner in self.returns and (not came or came - {"refused", "never-sent"}):
            self.wrong(f"{owner} freezes again, and nobody says that its last return came to nothing")
        self.frozen[owner] = self.returns[owner] = self.at, *at

    def _seats(self, fact):
        seats = fact["seats"]
        for worker, reviewer in zip(seats[::2], seats[1::2]) if fact["result"] == "taken" else ():
            self.pairs[worker] = self.pairs[reviewer] = worker.rpartition("-")[0]
            self.partner[worker], self.partner[reviewer] = reviewer, worker
        for seat in seats if fact["result"] == "taken" else ():
            if self.owners.get(seat):
                self.wrong(f"{seat} belongs to {self.owners[seat]} and is taken by {fact['owner']}")
            self.owners[seat] = fact["owner"]
        for seat in seats if fact["result"] == "freed" else ():
            if self.owners.get(seat) != fact["owner"]:
                self.wrong(f"{fact['owner']} frees {seat}, which it doesn't have")
                continue
            if self.partner.get(seat, seat) not in seats:
                self.wrong(f"{seat} is freed without {self.partner[seat]}")
            if waiting := [row["id"] for row in self.messages.values() if row["to"] == seat and row["result"] in ("sent", "unknown")]:
                self.wrong(f"{seat} is freed while nobody knows what became of {', '.join(waiting)}")
            if left := sorted(task for owner, of, task in self.unclosed if (owner, of) == (fact["owner"], seat)):
                self.wrong(f"{seat} is freed and hasn't closed {', '.join(left)}")
            if fact["owner"] in self.life and self.life[fact["owner"]]["state"] not in OVER:
                self.wrong(f"{seat} is freed while {fact['owner']} is still at work")
            self.owners[seat] = None

    def _session(self, fact):
        self.sessions[fact["seat"]] = fact["number"]

    def stopped(self, owner):
        """Why this campaign may not go on at all, or None. A pause is something else, it belongs to its life."""
        return self.barred(owner) or (f"it is on hold for {', '.join(sorted(self.reasons[owner]))}" if self.reasons.get(owner) else None)

    def barred(self, owner):
        """Why nobody may act for it."""
        return "everything is stopped" if self.grants.get(EVERYTHING) == "stopped" else "its grant is revoked" if self.grants.get(owner) == "revoked" else None

    def _grant(self, fact):
        if fact["owner"] in self.life and fact["state"] == "open" and fact.get("by") not in (None, "", PERSON):
            self.wrong(f"{fact['by']} opens the grant of {fact['owner']}, which only {PERSON} can")
        self.grants[fact["owner"]] = fact["state"]

    # What is sent, and what comes of it.

    def forbidden(self, row):
        """Why this message may neither go out nor take effect now, or None."""
        owner, seat, now = row["owner"], row["to"], self.sessions.get(row["to"], 1)
        if self.grants.get(EVERYTHING) == "stopped":
            return "everything is stopped"
        if row.get("session", now) != now:
            return f"{seat} has got another assignment since"
        if self.owners.get(seat) not in (owner, None):
            return f"{seat} belongs to {self.owners[seat]}"
        if owner not in self.life:
            return None
        if self.owners.get(seat) != owner:
            return f"{seat} doesn't belong to {owner}"
        if self.grants.get(owner) != "open":
            return f"the grant of {owner} is {self.grants.get(owner, 'missing')}"
        if row.get("generation") != self.life[owner]["generation"]:
            return "it is from a former manager"
        state, task = self.life[owner]["state"], self.tasks.get((owner, row["about"]), {})
        if state != "active":
            return f"{owner} is {state}"
        if self.reasons.get(owner):
            return f"{owner} is on hold"
        if row["what"] in WORK and (task.get("state") in ("superseded", "dropped") or task.get("pair") != self.pair(seat)):
            return f"{row['about']} isn't with {self.pair(seat)}"
        if row["what"] in WORK and (repair := self.repairs.get(owner)) and (
                row["about"] != repair["task"] or not repair.get("assigned")):
            return f"{owner} may only send the assigned correction"
        return None

    def _message(self, fact):
        known, same = self.messages.get(fact["id"]), ("owner", "to", "what", "about", "session")
        if known and any(known.get(name) != fact.get(name) for name in (*same, "generation")):
            self.wrong(f"{fact['id']} stands for two messages")
        if fact["result"] in ("sent", "unknown"):
            if why := self.forbidden(fact):
                self.wrong(f"{fact['id']} goes out although {why}")
            if fact["what"] in ONCE and (twin := next((row["id"] for row in self.messages.values() if row["id"] != fact["id"] and row["result"] not in (
                    "refused", "withdrawn") and all(row.get(name) == fact.get(name) for name in same)), None)):
                self.wrong(f"{fact['id']} says the same to {fact['to']} as {twin}")
        self.messages[fact["id"]] = fact

    def _effect(self, fact):
        row = self.messages.get(fact["message"])
        if not row or row["result"] in ("refused", "withdrawn"):
            return self.wrong(f"{fact['message']} takes effect and was never delivered")
        if why := self.forbidden(row):
            self.wrong(f"{fact['message']} takes effect although {why}")
        if fact["message"] in self.used:
            self.wrong(f"{fact['message']} takes effect twice")
        self.used.add(fact["message"])
        self.messages[fact["message"]] = {**row, "result": "received"}
        task = self.tasks.get((row["owner"], row["about"]), {})
        if row["what"] == "revision" and row["owner"] in self.life and self.verdicts.get((row["owner"], task.get("revision"))) != "no" and NO_MESSAGE not in self.gaps:
            self.gaps.append(NO_MESSAGE)
        round_ = row["owner"], row["to"], row["about"]
        if row["what"] in WORK:  # reading that a round is over doesn't end it, only the seat's own `closed` does
            self.given[round_] = self.at, row.get("session", 1)
            # A campaign may give a waiting pair more work, an ordinary round comes after the last one
            if others := sorted(owner for owner, seat, _ in self.unclosed if seat == row["to"] and owner != row["owner"] and not {owner, row["owner"]} & set(self.life)):
                self.wrong(f"{row['to']} starts {row['owner']} and hasn't closed {', '.join(others)}")
            self.unclosed.add(round_)

    def _joined(self, fact):
        """What a campaign gives out comes with its message. An ordinary round begins here if no message said so."""
        owner, seat, task = round_ = fact["owner"], fact["seat"], fact["task"]
        if owner in self.life:
            if not self.told(owner, seat, task):
                self.wrong(f"{seat} joins {task} of {owner} and has got no message that gives it out")
        elif round_ not in self.unclosed:
            if others := sorted(other for other, one, _ in self.unclosed if one == seat):
                self.wrong(f"{seat} starts {owner} and hasn't closed {', '.join(others)}")
            self.unclosed.add(round_)

    def _closed(self, fact):
        if (round_ := (fact["owner"], fact["seat"], fact["task"])) not in self.unclosed:
            self.wrong(f"{fact['seat']} closes {fact['task']}, which it doesn't have")
        self.unclosed.discard(round_)

    def _question(self, fact):
        self.questions[fact["id"]] = fact

    # Work, and how it gets onto the private branch.

    def claim(self, owner, revision):
        """From now on REVISION is known as private work of OWNER. It may have reached the line before anybody said so."""
        if self.arrived.get(revision, owner) != owner:
            self.wrong(f"{revision} of {owner} was on the line already, by {self.arrived[revision]}")
        self.private.setdefault(revision, owner)

    def _task(self, fact):
        owner, name, state = fact["owner"], fact["task"], fact["state"]
        was, campaign = self.tasks.get((owner, name), {}), owner in self.life
        row = {**was, **{key: value for key, value in fact.items() if key != "kind"}}
        if campaign and state in STILL and self.life[owner]["state"] == "paused":
            self.wrong(f"{name} is {state} while {owner} is paused")
        if campaign and state == "assigned" and name not in self.life[owner]["requires"] and (owner, row.get("origin")) not in self.tasks:
            self.wrong(f"{name} is assigned, and it isn't part of what {owner} is for")
        if campaign and state == "active" and fact.get("base") and fact["base"] not in self.tops[owner]:
            self.wrong(f"{name} begins on {fact['base']}, where the branch of {owner} never stood")
        if state in ("selectable", "assigned", "active"):
            if left := [need for need in row.get("needs", ()) if self.tasks.get((owner, need), {}).get("state") != "on branch"]:
                self.wrong(f"{name} is {state} before {', '.join(left)} is on the branch of {owner}")
        if state in ("assigned", "active"):
            if campaign and self.life[owner]["state"] != "active":
                self.wrong(f"{name} is {state} while {owner} is inactive")
            if repair := self.repairs.get(owner):
                previous = repair["previous"]
                if (name != repair["task"] or row.get("pair") != previous.get("pair") or
                        (state == "assigned" and (repair.get("assigned") or not row.get("round") or row["round"] == previous.get("round"))) or
                        (state == "active" and (not repair.get("assigned") or fact.get("base") != repair["head"]))):
                    self.wrong(f"{owner} needs one fresh round of the affected pair on its last passing head")
                repair["assigned"] = True
            if campaign and (why := self.stopped(owner)):
                self.wrong(f"{name} is {state} although {why}")
            if campaign and self.repairs.get(owner, self.life[owner]).get("generation") != self.life[owner]["generation"]:
                self.wrong(f"{name} is {state}, and the correction was opened for another manager of {owner}")
            if was.get("state") in ("assigned", "active", "blocked") and was.get("pair", row.get("pair")) != row.get("pair"):
                self.wrong(f"{name} goes to {row.get('pair')} while {was['pair']} still has it")
            if row.get("after") and not any(row["after"] in line["brings"] for line in self.lines):
                self.wrong(f"{name} is {state} before {row['after']} is on the line")
        if state == "assigned":
            if campaign and (left := self.unfinished(owner, lambda seat, task: task == name or self.pair(seat) == row.get("pair"))):
                self.wrong(f"{name} is given out, and {left}")
            self.assigned[owner, name] = self.at
            if campaign and fact.get("by") not in (None, "manager"):
                self.wrong(f"{name} is given out by {fact['by']}, and in {owner} only the manager can")
            if campaign and not fact.get("by") and (gap := f"nobody says who gives out {name}") not in self.gaps:
                self.gaps.append(gap)
        if state == "active" and campaign and not self.told(owner, f"{row.get('pair')}-W", name):
            self.wrong(f"{name} is at work, and {row.get('pair')}-W has got no message that gives it out")
        if lost := sorted(set(was.get("needs") or ()) - set(row.get("needs") or ())):
            self.wrong(f"{name} doesn't need {', '.join(lost)} any more, and nobody can decide that")
        if state == "active" and campaign and fact.get("base") in self.tops[owner]:
            if left := [need for need in row.get("needs") or () if self.tasks.get((owner, need), {}).get("revision") not in self.inside.get((owner, fact["base"]), ())]:
                self.wrong(f"{name} begins on {fact['base']}, which doesn't have the current {', '.join(left)}")
        if state == "reviewed" and (owner, row.get("revision"), row.get("base")) not in self.verdicts:
            self.wrong(f"{name} counts as reviewed and has no verdict")
        if state == "dropped" and fact.get("by") != PERSON:
            self.wrong(f"{name} is dropped without a decision of {PERSON}")
        if state == "on branch" and campaign and row.get("revision") not in self.on[owner]:
            self.wrong(f"{name} counts as on the branch of {owner}, which doesn't have it")
        if campaign and fact.get("revision"):
            self.claim(owner, fact["revision"])
        if state == "superseded":
            self.superseded.add(row.get("revision"))
        if state == "on branch":
            self.since[owner, name] = self.at
        self.tasks[owner, name] = row

    def unfinished(self, owner, which):
        """Who still has a round open whose work is over: it is on the branch or taken back. A pair that only waits may get something else."""
        left = [(seat, task) for of, seat, task in sorted(self.unclosed) if of == owner and which(seat, task) and (
            self.tasks.get((owner, task), {}).get("state") in ("on branch", "superseded") or self.tasks.get((owner, task), {}).get("pair") != self.pair(seat))]
        return ", ".join(f"{seat} hasn't closed {task}" for seat, task in left)

    def told(self, owner, seat, task):
        """Whether the seat has got this assignment of the task, and has no other one since."""
        at, session = self.given.get((owner, seat, task), (-1, 0))
        return at > self.assigned.get((owner, task), -1) and session == self.sessions.get(seat, 1)

    def _review(self, fact):
        owner = fact["owner"]
        if owner in self.life and (task := fact.get("task")) and not self.told(owner, reviewer := f"{self.tasks.get((owner, task), {}).get('pair')}-R", task):
            self.wrong(f"{task} is reviewed, and {reviewer} has got no message that gives it out")
        self.verdicts[owner, fact["revision"], fact["base"]] = self.verdicts[owner, fact["revision"]] = fact["verdict"]
        self.judged[owner, fact["revision"], fact["base"]] = self.at
        if owner in self.life:
            self.claim(owner, fact["revision"])

    def _check(self, fact):
        self.checks[fact["owner"], fact["revision"], fact["check"]] = fact
        self.looked[fact["owner"], fact["revision"], fact["check"]] = self.at

    def _hold(self, fact):
        held = self.reasons.setdefault(fact["owner"], set()) if fact.get("owner") else self.held
        (held.add if fact["state"] == "on" else held.discard)(fact["revision"])

    def unchecked(self, owner, revision, tasks):
        """Why the check of the whole says nothing good about these tasks at this revision, or None."""
        name = self.life[owner]["check"]
        row = self.checks.get((owner, revision, name), {"result": "missing"})
        if row["result"] != "passed":
            return f"its check {name} is {row['result']}"
        if left := sorted(set(tasks) - set(row.get("covers", ()))):
            return f"its check {name} doesn't look at {', '.join(left)}"
        return None

    def _head(self, fact):
        owner = fact["owner"]
        if fact["result"] == "refused":
            return
        if owner not in self.life:
            return self.wrong(f"the branch of {owner} moves, and there is no such campaign")
        state = self.life[owner]["state"]
        if state in ("paused", "admitted") or state == "consolidating" and fact["adds"]:
            self.wrong(f"the branch of {owner} moves while {state}")
        if why := self.stopped(owner):
            self.wrong(f"the branch of {owner} moves although {why}")
        if held := sorted((self.on.get(owner, set()) | {fact["after"]}) & self.held):
            self.wrong(f"the branch of {owner} moves, and {', '.join(held)} in it is on hold")
        if repair := self.repairs.get(owner):
            row = self.tasks[owner, repair["task"]]
            if repair["generation"] != self.life[owner]["generation"]:
                self.wrong(f"another manager of {owner} goes on with the correction")
            if (not repair.get("assigned") or repair.get("merged") or row["state"] != "reviewed" or row.get("base") != repair["head"]
                    or fact.get("mainline") != repair["line"] or repair["line"] != self.tip or fact["adds"] != [row.get("revision")]):
                self.wrong(f"{owner} merges something else instead of the correction with the new line")
            repair["merged"] = True
        if fact["before"] != self.heads.get(owner):
            self.wrong(f"the branch of {owner} moves on from {fact['before']}, but it stands at {self.heads.get(owner)}")
        step = self.steps.pop(owner, None)
        if step and any(step[1][name] != fact.get(name) for name in ("before", "after", "adds")) or fact.get("step") != (step and step[1]["id"]):
            self.wrong(f"the branch of {owner} moves by another step than the recorded one")
        elif step and self.resumed.get(owner, -1) > max(step[0], self.looked.get((owner, fact["after"], self.life[owner]["check"]), -1)):
            self.gaps.append(f"nobody says that {fact['after']} was checked again after the pause")
        for name, why in (("contains", "what it still contains"), ("edits", "whether somebody changed the merge by hand")):
            if name not in fact and (gap := f"nobody says of {fact['after']} {why}") not in self.gaps:
                self.gaps.append(gap)
        if lost := sorted(self.on[owner] - {fact["after"], *fact.get("contains", self.on[owner])}):
            self.wrong(f"the branch of {owner} loses {', '.join(lost)}")
        reviewed = self.verdicts.get((owner, fact["after"], fact.get("mainline") or fact["before"])) == "yes"
        if fact.get("edits") and not reviewed:
            self.wrong(f"{fact['after']} has edits in {', '.join(fact['edits'])} that nobody has reviewed")
        if fact.get("mainline") and not reviewed:
            self.wrong(f"{owner} takes in {fact['mainline']} without a positive review of the two together")
        for revision in fact["adds"]:
            if revision in self.on[owner]:
                self.wrong(f"{revision} gets onto the branch of {owner} twice")
            if self.verdicts.get((owner, revision)) != "yes":
                self.wrong(f"{revision} gets onto the branch of {owner} without a positive review")
            if revision in self.held:
                self.wrong(f"{revision} gets onto the branch of {owner} and is on hold")
            if why := self.unchecked(owner, revision, [task for (of, task), row in self.tasks.items() if of == owner and row.get("revision") == revision]):
                self.wrong(f"{revision} gets onto the branch of {owner}, and by itself {why}")
            if revision in self.superseded:
                self.wrong(f"{revision} gets onto the branch of {owner} and is superseded")
        there = self.on[owner] | set(fact["adds"])
        if why := self.unchecked(owner, fact["after"], [task for (of, task), row in self.tasks.items()
                                                        if of == owner and row.get("revision") in there and row["state"] != "superseded"]):
            self.wrong(f"the branch of {owner} moves to {fact['after']}, and {why}")
        if self.life[owner]["state"] in OVER:
            self.wrong(f"the branch of {owner} moves after it was {self.life[owner]['state']}")
        self.heads[owner] = fact["after"]
        self.tops[owner].add(fact["after"])
        self.on[owner] = self.inside[owner, fact["after"]] = there | {fact["after"]}
        if fact["after"] not in self.arrived:  # an empty branch may simply follow the line
            self.private[fact["after"]] = owner

    def _step(self, fact):
        owner = fact["owner"]
        if self.life.get(owner, {}).get("state", "paused") == "paused":
            self.wrong(f"{owner} decides on {fact['id']} while it is paused")
        elif owner in self.steps or fact["before"] != self.heads[owner]:
            self.wrong(f"{owner} decides on {fact['id']} out of turn")
        self.steps[owner] = self.at, fact

    # The way to the canonical line.

    def objections(self, row):
        """{word: why} this submission may not be taken now. Empty means that it may."""
        owner, candidate, base, out = row["owner"], row["candidate"], row["base"], {}
        inside = {candidate, *row["contains"]}
        if others := sorted({self.private[one] for one in inside if one in self.private} - {owner}):
            out["foreign"] = f"it holds work of {', '.join(others)}"
        if held := sorted((inside | self.on.get(owner, set())) & self.held):
            out["hold"] = f"{', '.join(held)} is on hold"
        if owner not in self.life:
            if self.verdicts.get((owner, candidate)) != "yes":
                out["review"] = "it has no positive review"
            return out
        if self.heads[owner] not in inside:
            out["head"] = f"it isn't built on {self.heads[owner]}, the head of its branch"
        frozen = self.frozen.get(owner, (-1,))[0]
        if self.verdicts.get((owner, candidate, base)) != "yes":
            out["review"] = f"the whole has no positive review on {base}"
        elif "consolidating" in (self.life[owner]["state"], self.life[owner]["state"] == "paused" and self.life[owner]["before"]) and owner not in self.frozen:
            out["review"] = "the whole isn't frozen, or not since the last pause"
        elif self.judged[owner, candidate, base] < frozen:
            out["review"] = "the review of the whole is older than its last freeze"
        if self.sent.get(row["id"], self.at) < frozen:
            out["stale"] = f"{row['id']} is an attempt from before the last freeze"
        if base != self.tip:
            out["base"] = f"the line stands at {self.tip}, not at {base}"
        if owed := self.owed(owner):
            out["owed"] = f"{', '.join(owed)} is missing"
        if old := sorted(f"{task} of {need}" for (of, task), one in self.tasks.items() if of == owner and one["state"] == "on branch"
                         for need in one.get("needs", ()) if self.since.get((owner, need), -1) > self.since[owner, task]):
            out["older"] = f"it counts on an older version: {', '.join(old)}"
        if why := self.unchecked(owner, candidate, set(self.life[owner]["requires"]) - {task for (of, task), one in self.tasks.items()
                                                                                       if of == owner and one["state"] == "dropped"} - set(owed)):
            out["check"] = why
        if self.life[owner]["state"] != "consolidating":
            out["phase"] = f"{owner} is {self.life[owner]['state']} and not consolidating"
        if self.reasons.get(owner):
            out["hold"] = f"{owner} is on hold"
        if why := self.barred(owner):
            out["authority"] = f"it may not go on, {why}"
        return out

    def _submit(self, fact):
        was = self.submitted.get(fact["id"], {})
        if was and was["result"] != fact["result"] and (was["result"] != "unknown"
                                                       or fact["result"] not in ("accepted", "refused")):
            self.wrong(f"{fact['id']} changes a settled outcome or claims an uncertain attempt was never sent")
            return
        if was and any(was[name] != fact[name] for name in ("owner", "candidate", "base")):
            self.wrong(f"{fact['id']} stands for two submissions")
        self.submitted[fact["id"]] = {**was, **fact}
        self.sent.setdefault(fact["id"], self.at)
        for why in self.objections(fact).values() if fact["result"] == "accepted" and not was.get("landed") else ():
            self.wrong(f"{fact['candidate']} is accepted for {fact['owner']} although {why}")

    def _answered(self, fact):
        was = self.submitted.get(fact["id"], {})
        if was.get("result") != "accepted" or was["owner"] != fact["owner"]:
            self.wrong(f"{fact['id']} is answered as accepted, and nobody has accepted it")

    def _line(self, fact):
        """What has to be true when the line moves is asked here, whether the reply was seen, lost or never came."""
        receipt, there = self.submitted.get(fact["receipt"]), {fact["after"], *fact["brings"]}
        if not receipt or receipt["result"] in ("refused", "never-sent"):
            self.wrong(f"{fact['after']} is on the line without an accepted submission")
            receipt = {}
        elif receipt.get("landed"):
            self.wrong(f"{fact['receipt']} moves the line twice")
        else:
            for why in self.objections(receipt).values():
                self.wrong(f"{fact['receipt']} moves the line although {why}")
            wanted = {receipt["candidate"]} | {row.get("revision") for (of, _), row in self.tasks.items() if of == receipt["owner"] in self.life and row["state"] == "on branch"}
            if left := sorted(wanted - there - {None}):
                self.wrong(f"{fact['receipt']} moves the line without {', '.join(left)}")
            if receipt["owner"] in self.life and fact["after"] != receipt["candidate"]:
                if fact.get("edits"):
                    self.wrong(f"{fact['after']} on the line isn't the reviewed {receipt['candidate']}: {', '.join(fact['edits'])}")
                elif "edits" not in fact:
                    self.gaps.append(f"nobody says whether {fact['after']} on the line has the content of the reviewed {receipt['candidate']}")
        if self.tip and fact["before"] != self.tip:
            self.wrong(f"the line moves on from {fact['before']}, but it stands at {self.tip}")
        self.tip = fact["after"]
        for owner in sorted({self.private[one] for one in there if one in self.private}):
            if receipt.get("owner") != owner:
                self.wrong(f"the line gets work of {owner} by {fact['receipt']}")
            elif any(row.get("landed") == owner for row in self.submitted.values()):
                self.wrong(f"{owner} lands twice")
        if receipt:
            receipt["landed"] = receipt["owner"]
        self.arrived.update(dict.fromkeys(there - set(self.arrived), receipt.get("owner", "nobody")))
        self.lines.append(fact)

    def _link(self, fact):
        if self.submitted.get(fact["receipt"], {}).get("landed") != fact["owner"]:
            self.wrong(f"{fact['task']} names {fact['receipt']}, which didn't land {fact['owner']}")
        self.linked.add((fact["owner"], fact["task"]))

    def _published(self, fact):
        if fact["revision"] in self.private and not any(fact["revision"] in (line["after"], *line["brings"]) for line in self.lines):
            self.wrong(f"{fact['revision']} of {self.private[fact['revision']]} gets out to {fact['where']}")


def counts(facts):
    """What a run cost, for the comparison with ordinary Pairs. Only what the facts say. A time isn't guessed."""
    rows = [valid(dict(fact)) for fact in facts]
    of = lambda kind, **want: [r for r in rows if r["kind"] == kind and all(r.get(name) == value for name, value in want.items())]
    messages, known = {}, set()
    for row in of("message"):
        if row["result"] in ("sent", "unknown") and row["id"] not in known:
            known.add(row["id"])
            messages[row["what"]] = messages.get(row["what"], 0) + 1
    # A task waits from `blocked` to `active`, a question from `open` to `answered`. Without times nobody can say how long.
    waits, since = [], {}
    for row in rows:
        name, state = (row["kind"], row.get("owner"), row.get("task") or row.get("id")), row.get("state")
        if row["kind"] in ("task", "question") and state in ("blocked", "open"):
            since.setdefault(name, row.get("time"))
        elif row["kind"] in ("task", "question") and state in ("active", "answered") and name in since:
            begun = since.pop(name)
            waits.append(None if begun is None or row.get("time") is None else row["time"] - begun)
    seen, repeated = set(), 0
    for row in of("check"):  # the same check on a later state of the same branch or line
        if (row["owner"], row["revision"]) not in {(r["owner"], r["revision"]) for r in of("review") if r.get("task")}:
            repeated += (row["owner"], row["check"]) in seen
            seen.add((row["owner"], row["check"]))
    handed, whole = [r["task"] for r in of("review") if r.get("task")], len([r for r in of("review") if not r.get("task") and r["owner"] != "line"])
    decided = [r["by"] for r in rows if r.get("by") and r["kind"] != "tried"]
    life = Seen(rows).life
    alone = [r for r in rows if r["kind"] in ("campaign", "seats") and not r.get("by") and r["owner"] in life]  # nobody else may do any of these. An ordinary pair joins and leaves by itself
    counted = {(owner, task) for (owner, task), row in Seen(rows).tasks.items() if row["state"] in ("on branch", "reviewed")}
    failed = {r["revision"] for r in of("check", result="failed")}
    return {"landings on the line": len(of("line")), "merges to the private branch": len(of("head", result="advanced")),
            "messages": dict(sorted(messages.items())), "seats that never close": len(Seen(rows).unclosed),
            f"decisions of {PERSON}": decided.count(PERSON), "actions of the dispatcher": decided.count("dispatcher") + len(alone), "decisions of a manager": decided.count("manager"),
            "refused steps": len(of("tried")) + len(of("submit", result="refused")) + len(of("message", result="refused")),
            "questions": len({r["id"] for r in of("question")}), "waits that ended": len(waits), "waits still open": len(since),
            "seconds waited": None if None in waits else sum(waits), "checks of the whole run again": repeated,
            "textual conflicts": len(of("conflict")), "contributions handed over again": len(handed) - len(set(handed)),
            "contributions with one review to the end": sum(handed.count(task) == 1 for _, task in counted), "reviews of the whole": whole,
            "negative reviews": len(of("review", verdict="no")), "failed checks": len(failed),
            "states of the line with a failed check": len(failed & {r["after"] for r in of("line")})}
