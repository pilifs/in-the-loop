"""Compose compiled private frames and independently check each enabled public history against the permission model."""
from collections import Counter, deque
from hashlib import sha256
import json
from typing import NamedTuple

from slot_permission import ACTIONS, State as Permission
from slot_refinement import Edge, check as refinement


IDLE = ("idle", 0)
PRIVATE = ("private", 0)
PENDING = frozenset("r15 r16 r17 r20 r21 r22 b0 b1 b2 b5".split())
# Straight-line private continuations, derived independently of the bytecode interpreter.
CHAINS = (
    "l0 l1 n0 n1 n12 n13 l4 l5 l8 l9 l12 l13 l16 l17 l18",
    "l21+ l41 l42", "l21- l24 l27 l28 l29 v0 v1 v10 v11",
    "f0 f2 v14 l32 l37 l40", "r0 r3 r4 r7 r8 r11 r12",
    "r15 r16 r17", "r20 r21 r22 b0 b1 b2 b5", "b8 r27",
)
NEXT = {x:y for chain in CHAINS for x,y in zip(chain.split(), chain.split()[1:])}


def require(ok, why):
    if not ok:
        raise ValueError(why)


class Wave(NamedTuple):
    pool: int = 0
    owed: int = 0  # -1 while the public link has not returned, otherwise the mask of unstarted releases
    finished: int = 0
    entries: int = 0


class State(NamedTuple):
    left: tuple = IDLE
    right: tuple = IDLE
    cell: int = 0
    chosen: bool = False
    entries: int = 0
    wave: Wave = Wave()


class Move(NamedTuple):
    edge: Edge
    event: tuple


def project(s):
    def holding(frame):
        return frame[1] if frame[0] in PENDING or frame[0] == "t0" else 0
    return Permission(s.cell, holding(s.left), holding(s.right), s.left[0] == "t0", s.right[0] == "t0",
                      s.chosen, s.entries)


def oracle_step(frame, cell, select):
    site, word = frame
    if site == "l18":
        require(not select or cell == 0, "only a successful installation can be selected")
        return (("l21-" if cell else "l21+", word), cell or (-word if select else word),
                "reject" if cell else "install", word)
    if site == "r12":
        return ("r15", cell), 0, "exchange", cell
    if site == "r17":
        return ("r20" if word else "r27", word), cell, *PRIVATE
    specials = {"v11": ("f0", "format"), "b5": ("t0", "entry"), "t0": ("b8", "leaf-return")}
    if site in specials:
        target, event = specials[site]
        return (target, word), cell, event, word
    exits = {"l42": "link-exit", "l40": "exception-exit", "r27": "release-exit"}
    if site in exits:
        return IDLE, cell, exits[site], word
    return (NEXT[site], word), cell, *PRIVATE


def labels(actor, name):
    return (actor * len(ACTIONS) + ACTIONS.index(name),)


def obligations(s, actor, choice, newframe, cell, event, payload, waves):
    frames = [s.left, s.right]
    frames[actor] = newframe
    wave = s.wave
    moved = ()
    if event in ("install", "reject"):
        name = "link A" if payload == 1 else "link B"
        moved = labels(actor, ("select " if choice == "select" else "") + name)
    elif event in ("exchange", "entry", "leaf-return"):
        moved = labels(actor, {"exchange":"exchange", "entry":"enter callback", "leaf-return":"return"}[event])
    if waves:
        if event == "begin-link":
            wave = Wave(payload, -1)
        elif event == "link-exit":
            require(payload == wave.pool and abs(cell) == payload and wave.owed == -1, "wave link return")
            wave = Wave(payload, 3)
        elif event == "begin-release":
            wave = wave._replace(owed=wave.owed & ~(1 << actor))
        elif event == "entry":
            require(abs(payload) == wave.pool and not wave.entries, "misattributed or repeated wave entry")
            wave = wave._replace(entries=1)
        elif event == "release-exit":
            wave = wave._replace(finished=wave.finished | (1 << actor))
            if wave.finished == 3:
                require(frames == [IDLE, IDLE] and not cell and not wave.owed and wave.entries == 1,
                        "wave ended without both actual returns, empty cell and exactly one entry")
                wave = Wave()
    target = State(*frames, cell, s.chosen or choice == "select", s.entries + int(event == "entry" and payload < 0), wave)
    return Move(Edge(target, moved), (event, payload))


def expected(s, waves):
    """Derive idle choices and instruction outcomes independently of the compiled local transition table."""
    results = {}
    for actor, frame in enumerate((s.left, s.right)):
        def add(choice, row):
            results[actor, choice] = obligations(s, actor, choice, *row, waves)
        if frame != IDLE:
            add("step", oracle_step(frame, s.cell, False))
            if frame[0] == "l18" and not s.cell and not s.chosen:
                add("select", oracle_step(frame, s.cell, True))
        else:
            if not waves or s.wave == Wave():
                for pool in (1, 2):
                    add("A" if pool == 1 else "B", (("l0", pool), s.cell, "begin-link", pool))
            if not waves or (s.wave.pool and s.wave.owed >= 0 and s.wave.owed & (1 << actor)):
                add("release", (("r0", 0), s.cell, "begin-release", 0))
    return results


def compiled(s, table, waves):
    """Schedule both private stacks. Eligibility in a wave is determined by completed and outstanding invocations."""
    results = {}
    for actor, frame in enumerate((s.left, s.right)):
        if frame == IDLE:
            starts = [("A", ("l0", 1)), ("B", ("l0", 2)), ("release", ("r0", 0))]
            if waves:
                if s.wave.pool == 0:
                    starts = starts[:2]
                elif s.wave.owed == -1 or s.wave.finished & (1 << actor):
                    starts = []
                else:
                    starts = starts[2:]
            for choice, target in starts:
                event = "begin-release" if choice == "release" else "begin-link"
                results[actor, choice] = obligations(s, actor, choice, target, s.cell, event, target[1], waves)
        else:
            for mark in (False, True):
                if mark and (s.chosen or (frame, s.cell, True) not in table):
                    continue
                row = table[frame, s.cell, mark]
                choice = "select" if mark else "step"
                results[actor, choice] = obligations(s, actor, choice, *row, waves)
    return results


def compare(s, actual, want):
    if actual.keys() != want.keys():
        raise ValueError(f"missing or extra actor/choice at {s}: {actual.keys() ^ want.keys()}")
    for key, value in actual.items():
        if value != want[key]:
            raise ValueError(f"distinct successor, frame, event or exit at {s}, {key}")


def witnesses(rows, waves):
    def take(s, actor, choice, trace):
        move = rows[s][actor, choice]
        if move.event != PRIVATE:
            trace.append([actor, *move.event, move.edge.target.entries, choice])
        return move.edge.target
    def call(s, actor, name, trace, *, select=False, pause=None):
        if name:
            s = take(s, actor, name, trace)
        while s[actor] != IDLE and s[actor][0] != pause:
            choice = "select" if select and s[actor][0] == "l18" else "step"
            s = take(s, actor, choice, trace)
        return s
    result = {}
    start = State()
    for first in ("A", "B") if waves else ("A",):
        for later in ("A", "B"):
            for marked in ((0,) if waves else (1, 2)):
                trace = []
                s = call(start, 0, first, trace, select=marked == 1)
                if waves:
                    s = call(s, 0, "release", trace)
                    s = call(s, 1, "release", trace)
                    require(s == start, "first wave did not return to the original boundary")
                    s = call(s, 1, later, trace)
                    s = call(s, 1, "release", trace)
                    s = call(s, 0, "release", trace)
                    destinations = [abs(e[2]) for e in trace if e[1] == "entry"]
                    require(s == start and destinations == [1 if x == "A" else 2 for x in (first, later)],
                            "wave cycle or installation order")
                else:
                    s = call(s, 0, "release", trace, pause="r15")
                    s = call(s, 1, later, trace, select=marked == 2)
                    s = call(s, 1, "release", trace)
                    s = call(s, 0, None, trace)
                    delivery = [e for e in trace if e[1] == "entry"]
                    require([e[0] for e in delivery] == [1, 0] and [e[3] for e in delivery] ==
                            ([0, 1] if marked == 1 else [1, 1]) and abs(delivery[0][2]) == (1 if later == "A" else 2)
                            and abs(delivery[1][2]) == 1 and s == State(chosen=True, entries=1),
                            "wrong installation at overlapping typed entry")
                result[f"{first}-{later}-select{marked}"] = trace
    if not waves:
        trace = []
        s = call(start, 1, "B", trace)
        s = call(s, 0, "release", trace)
        require(s == start, "missing public repeated-call cycle")
        result["closed-walk"] = trace
        trace = []
        s = call(start, 0, "A", trace)
        s = call(s, 1, "B", trace, pause="f0")
        s = call(s, 0, "release", trace)
        s = call(s, 0, "B", trace)
        s = call(s, 1, None, trace)
        require(s.cell == 2 and trace[-1][1:3] == ["exception-exit", 2], "delayed occupied exception")
        result["peer-during-formatting"] = trace
    return result


def audit(table, model, waves):
    """Independent local checks cover every retained private step. The global check also compares every observation."""
    for (frame, cell, mark), row in table.items():
        require(row == oracle_step(frame, cell, mark), f"original private step differs at {frame}, cell={cell}, select={mark}")
    start = State()
    queue = deque([start])
    ids, rows, edges = {start:0}, {}, {}
    digest = sha256()
    counts = Counter()
    mutations = {}
    def reject(name, s, actual, expected_row):
        try:
            compare(s, actual, expected_row)
        except ValueError as exc:
            mutations[name] = str(exc)
        else:
            raise ValueError("accepted altered history " + name)
    while queue:
        s = queue.popleft()
        moves = compiled(s, table, waves)
        want = expected(s, waves)
        compare(s, moves, want)
        require(moves and project(s).conserved(), f"dead end or lost permission at {s}")
        rows[s] = moves
        edges[s] = {k:m.edge for k,m in moves.items()}
        record = []
        for (actor, choice), m in sorted(moves.items()):
            t = m.edge.target
            if t not in ids:
                ids[t] = len(ids)
                queue.append(t)
            event, payload = m.event
            record.append([actor, choice, ids[t], m.edge.actions, event, payload])
            counts[event] += 1
            name = None
            altered = None
            key = actor, choice
            if choice == "select":
                name = "omitted installation selection"
            elif (s[1-actor][0] == "t0" and event == "private"):
                name = "omitted enabled peer at typed entry"
            elif event == "exchange" and not payload:
                name = "erased empty exchange"
                altered = Move(Edge(t, ()), PRIVATE)
            elif event == "entry":
                name = "extra typed entry"
                altered = Move(Edge(t._replace(entries=t.entries+1), m.edge.actions*2), m.event)
            elif event == "leaf-return":
                name = "exceptional instead of normal leaf return"
                altered = Move(Edge(t, labels(actor, "throw")), ("leaf-throw", payload))
            elif event == "exception-exit":
                name = "occupied exception changed to normal return"
                altered = Move(m.edge, ("link-exit", payload))
            elif event == "reject":
                name = "occupied CAS reported success"
                altered = Move(m.edge, ("install", payload))
            elif s.cell == 1 and s[actor] == ("r15", -1) and choice == "step":
                name = "later A substituted for selected earlier A"
                wrong = t._replace(**{("left", "right")[actor]: ("r16", 1)})
                altered = Move(Edge(wrong, m.edge.actions), m.event)
            elif waves and s.wave.finished and event == "release-exit":
                name = "removed next-wave admission"
                altered = Move(Edge(t._replace(wave=s.wave), m.edge.actions), m.event)
            if name and name not in mutations:
                changed = moves.copy()
                if altered is None:
                    del changed[key]
                else:
                    changed[key] = altered
                reject(name, s, changed, want)
        if waves and s.wave.finished and s.wave.owed == 0 and "early next wave" not in mutations:
            idle = next((a for a in (0, 1) if s[a] == IDLE), None)
            if idle is not None:
                reject("early next wave", s, {**moves, (idle, "A"):Move(Edge(s, ()), ("begin-link", 1))}, want)
        digest.update(json.dumps([s, record], separators=(",", ":")).encode() + b"\n")
    needed = {"omitted installation selection", "omitted enabled peer at typed entry", "erased empty exchange",
              "extra typed entry", "exceptional instead of normal leaf return"}
    needed |= ({"removed next-wave admission", "early next wave"} if waves else
               {"later A substituted for selected earlier A", "occupied exception changed to normal return",
                "occupied CAS reported success"})
    require(set(mutations) == needed, "unexercised graph alterations " + str(needed - mutations.keys()))
    coverage = refinement(edges, start, successors=lambda s: {k:m.edge for k,m in expected(s, waves).items()},
                          project=project, model=model)
    return {"coverage":coverage, "reachableSha256":digest.hexdigest(), "events":dict(sorted(counts.items())),
            "witnesses":witnesses(rows, waves), "rejected":mutations}
