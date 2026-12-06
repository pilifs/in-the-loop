"""Check concrete JVM stops against installation provenance, independently of the public event formatter."""
from pathlib import Path


def fields(words):
    return dict(word.split("=", 1) for word in words)


def check(path: Path, *, first, same, order, throwing, attributed=None):
    lines = path.read_text().splitlines()
    binding = fields(next(line for line in lines if line.startswith("bind ")).split()[1:])
    r, a, b = (int(binding[k]) for k in ("r", "A", "B"))
    if (len({r, a, b}) != 3 or binding["length"] != "73" or binding["index"] != "32"
            or binding["handle"] != "java.lang.invoke.VarHandleReferences$Array"):
        raise ValueError("the original receiver, pool identities, handle or slot layout differs")
    fixed = any(line == "class 83e1d794db03ea9ee86bd9efc7a4947108069e2c579f3963817ec7c2b62098e5" for line in lines)
    second = "R" if first == "L" else "L"
    owners = {0: 0}
    cell = 0
    pending, captures, dispatched, entered = {}, {}, {}, []
    call_order = []
    witnesses = []
    rejections = []
    attempts = {}
    bridges = {}
    steps = [line for line in lines if line.startswith("step ")]
    for n, line in enumerate(steps):
        _, actor, op, pc_text, *words = line.split()
        pc = int(pc_text)
        v = {k: int(val) for k, val in fields(words).items()}
        if actor not in (first, second) or (v["this"] != r and op not in ("entry", "bridge")):
            raise ValueError("wrong actor or receiver at " + line)
        # The sampled PC is the instruction about to execute. Change the ghost state only at
        # the observed operation and require its result on the next stop of that actor.
        if op == "link" and pc == (18 if fixed else 8):
            if actor in attempts or v["arg"] not in (a, b) or v["cell"] != owners[cell]:
                raise ValueError("wrong starting slot or proposal at " + line)
            attempts[actor] = (cell, v["arg"])
        if op == "link" and pc == (21 if fixed else 42):
            if attempts.get(actor) != (cell, v["arg"]):
                raise ValueError("missing matching pre-install instruction at " + line)
            new_owner = v["arg"]
            if cell == 0:
                if v["cell"] != new_owner or new_owner not in (a, b):
                    raise ValueError("successful install did not store its argument: " + line)
                cell = len(owners)
                owners[cell] = new_owner
                witnesses.append(dict(step=n, actor=actor, operation="install", mark=cell))
        if op == "link" and pc == (41 if fixed else 42):
            if attempts.pop(actor, None) != (0, v["arg"]) or owners[cell] != v["arg"]:
                raise ValueError("missing successful-installation branch at " + line)
        if op == "link" and pc == (24 if fixed else 12):
            if not cell or attempts.pop(actor, None) != (cell, v["arg"]):
                raise ValueError("missing occupied rejection at " + line)
            rejections.append(actor)
        if op == "release" and pc == (12 if fixed else 8):
            if actor in pending or v["cell"] != owners[cell]:
                raise ValueError("exchange has the wrong source: " + line)
            pending[actor] = cell
            captures[actor] = []
            witnesses.append(dict(step=n, actor=actor, operation="exchange" if fixed else "read", mark=cell))
        if op == "release" and ((fixed and pc == 15) or (not fixed and pc == 27)):
            cell = 0
        if v["cell"] != owners[cell]:
            raise ValueError("observed cell differs from the last witnessed write: " + line)
        if op == "release" and v["local"] >= 0:
            # The local remains live after entry, even though the permission has been spent.
            mark = pending.get(actor, dispatched.get(actor, 0))
            if v["local"] != owners[mark]:
                raise ValueError("wrong installation's saved local at " + line)
            if actor in pending:
                captures[actor].append(pc)
        if op == "bridge":
            if actor in bridges or not pending.get(actor) or v["this"] != owners[pending[actor]] or v["arg"] != -1:
                raise ValueError("unexpected bridge frame or receiver: " + line)
            bridges[actor] = (v["this"], v["local"], v["dispatch"])
        if op == "entry":
            mark = pending.pop(actor, 0)
            claimed = mark if attributed is None else attributed[len(entered)]
            dispatch_pc = 22 if fixed else 29
            tail = [16, 17, 20, 21, 22] if fixed else [13, 26, 27, 29]
            if bridges.pop(actor, None) != (v["this"], v["local"], dispatch_pc):
                raise ValueError("typed entry has no matching original bridge dispatch: " + line)
            if (captures[actor] != tail or v["dispatch"] != dispatch_pc or not mark or claimed != mark
                    or mark in entered or v["local"] != owners[mark] or v["this"] != owners[mark] or v["arg"] != r):
                raise ValueError(f"typed entry by {actor} at dispatch PC {dispatch_pc}: captured mark {mark}, attributed {claimed}")
            dispatched[actor] = mark
            entered.append(mark)
            call_order.append(actor)
            witnesses.append(dict(step=n, actor=actor, operation="entry", mark=mark, currentCellMark=cell))
        if op == "release" and pc == (27 if fixed else 34):
            if actor in pending and pending[actor] != 0:
                raise ValueError("return with an unspent nonempty release")
            pending.pop(actor, None)
            dispatched.pop(actor, None)
        if fixed:
            for mark in list(owners)[1:]:
                count = int(cell == mark) + sum(m == mark for m in pending.values()) + entered.count(mark)
                # PC 12 sees the pre-exchange cell. The captured value and cell represent one
                # right until PC 15 observes the exchange's result on the operand stack.
                if op == "release" and pc == 12 and cell == mark:
                    count -= 1
                if count != 1:
                    raise ValueError(f"mark {mark} occurs {count} times at {line}")

    expected_order = [second, first] if fixed and order == "second-first" else [first, second] if fixed else [first]
    if (attempts or bridges or cell or call_order != expected_order or sorted(entered) != list(owners)[1:]
            or rejections != ([] if fixed else [second])
            or owners != ({0: 0, 1: a, 2: a if same else b} if fixed else {0: 0, 1: a})):
        raise ValueError("incomplete installation, rejection or entry ledger")
    public = next(line.removeprefix("events ") for line in lines if line.startswith("events "))
    logs = []
    for who in expected_order:
        is_first = who == first
        name = "A" if is_first or same else "B"
        linked = is_first and fixed and order == "after"
        event = f"{who}:{name}(r,{str(linked).lower()})"
        logs.extend(["enter " + event, ("throw " if who == throwing else "return ") + event])
    exits = [line.split() for line in lines if line.startswith("exit ")]
    if [(record[1], record[2], record[4]) for record in exits] != [
            (who, "throw" if who == throwing else "return",
             "cell=" + str(owners[2] if fixed and who == first and order == "after" else 0)) for who in expected_order]:
        raise ValueError("the callback exits or the live cell at exit disagree")
    if public != " | ".join(logs):
        raise ValueError(f"unexpected public entry/exit history {public}")
    return {"binding": binding, "owners": owners, "entries": entered, "witnesses": witnesses,
            "publicHistory": public, "instructionStops": len(steps)}
