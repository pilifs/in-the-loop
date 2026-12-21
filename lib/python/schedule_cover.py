"""Check, from its run records alone, that an exploration of schedules on the JVM ran every order it had to.

The records come from `examples/tools/targets/schedule_explorer.py`: one for each run, with the transitions in the
order they were executed. A transition names its actor, the instruction that heads it, what that instruction touched
(its footprint), the actors that were enabled before it, and the opcodes of the local instructions that followed.
Nothing here trusts the explorer's bookkeeping. The checker rebuilds the tree of runs, and requires:

- **Interception.** A head is a field or array access, a monitor instruction, a call, a return or a throw, and no
  instruction logged after a head (or before an actor's first head) is one of those.
- **Footprints.** A field access names a field, an array access an array, a monitor instruction a monitor, and a
  call either entered a Java frame or is a native method whose effect is registered here, with that effect.
- **Determinism.** Two runs with the same first choices executed the same transitions, with the same enabled actors.
- **Closure.** For every pair of transitions of different actors in a run that depend on each other and that the
  run's other dependencies do not order (a race), the tree holds a run that takes another actor at the earlier
  one's position: the later one's actor when it was enabled there, else an actor that was enabled and that the later
  transition waits for, else every enabled actor. This is the backtrack condition of dynamic partial-order reduction
  (Flanagan and Godefroid, POPL 2005), computed here with explicit predecessor sets and not the explorer's clocks.
- **Terminals.** Every run ends with all actors finished or none enabled, the receipt's list of observations is the
  one the records give, and each observation's schedule was run a second time with the same instructions and result.

What the check does not cover is stated with the result (`rests_on`): the JVM's own report of which object a field
access used, the registered effects of the native methods, class loading, initialization and linkage run whole, and
sequential consistency.
"""

from array import array

HEADS = frozenset([*range(0x2e, 0x36), *range(0x4f, 0x57), *range(0xb2, 0xbb), *range(0xac, 0xb2), 0xbf, 0xc2, 0xc3])
FIELD, LOAD, STORE, CALL, MONITOR = range(0xb2, 0xb6), range(0x2e, 0x36), range(0x4f, 0x57), range(0xb6, 0xbb), (0xc2, 0xc3)

# A native method that ran no Java frame, and the footprint it must have: None for no effect on what actors share.
UNSAFE_NONE = {"allocateInstance", "objectFieldOffset0", "objectFieldOffset1", "staticFieldOffset0", "staticFieldBase0",
               "arrayBaseOffset0", "arrayIndexScale0", "addressSize0", "isBigEndian0", "unalignedAccess0", "shouldBeInitialized0",
               "ensureClassInitialized0", "storeFence", "loadFence", "fullFence", "allocateUninitializedArray0", "pageSize", "unpark"}
OWNERS_NONE = {"java.lang.Class", "java.lang.Math", "java.lang.StrictMath", "java.lang.Float", "java.lang.Double",
               "java.lang.StackTraceElement", "java.lang.Runtime", "java.lang.StringCoding", "java.lang.StringLatin1",
               "java.lang.StringUTF16", "jdk.internal.misc.VM", "jdk.internal.misc.CDS", "jdk.internal.reflect.Reflection",
               "jdk.internal.util.ArraysSupport", "java.lang.invoke.MethodHandleNatives"}
METHODS_NONE = {"java.lang.Object": {"hashCode", "getClass", "notify", "notifyAll"},
                "java.lang.System": {"identityHashCode", "nanoTime", "currentTimeMillis"},
                "java.lang.Thread": {"currentThread", "currentCarrierThread", "onSpinWait", "yield0", "holdsLock", "scopedValueCache",
                                     "setScopedValueCache", "ensureMaterializedForStackWalk", "getNextThreadIdOffset", "setCurrentThread"},
                "java.lang.Throwable": {"fillInStackTrace"}, "java.lang.String": {"intern"},
                "java.lang.reflect.Array": {"newArray", "getLength", "multiNewArray"}}
UNSAFE_TYPES = ("Int", "Long", "Reference", "Boolean", "Byte", "Short", "Char", "Float", "Double")


def native_effect(call):
    """The footprint kind a native call must carry: "u", "p", "a", "F", or None. ValueError when it has no registered effect."""
    owner, _, rest = call[len("native "):].partition("(")[0].rpartition(".")
    name = rest
    if owner == "jdk.internal.misc.Unsafe":
        if name in UNSAFE_NONE:
            return None
        if name == "park":
            return "p"
        if name in ("copyMemory0", "setMemory0") or (name.startswith(("get", "put", "compareAnd", "weakCompareAnd"))
                                                     and any(kind in name for kind in UNSAFE_TYPES)):
            return "u"
    if owner in OWNERS_NONE or name in METHODS_NONE.get(owner, ()):
        return None
    if owner == "java.lang.System" and name == "arraycopy":
        return "a"
    if name == "clone":
        return "a" if owner.startswith("[") else "u"
    if owner == "java.lang.ref.Reference" and name in ("get", "get0", "refersTo0", "clear0"):
        return "F"
    raise ValueError(f"a call that ran no Java frame has no registered effect: {call}")


def _mode(entry):
    return entry[3] if entry[0] in ("f", "u") else entry[2]


def _own(name):
    return name.rsplit(".", 1)[-1]


def _memory(x, y):
    """Two accesses of memory, at least one a write: may they be the same location? x[0] <= y[0]."""
    a, b = x[0], y[0]
    same_object = x[1] == y[1] or -1 in (x[1], y[1])
    table = {
        # where the object was not told, the class the instruction names may be a subclass: the field's own name decides
        ("F", "F"): lambda: _own(x[1]) == _own(y[1]),
        ("F", "f"): lambda: _own(x[1]) == _own(y[2]),
        ("F", "s"): lambda: _own(x[1]) == _own(y[1]),
        ("F", "u"): lambda: y[4] != "array",
        ("F", "a"): lambda: False,
        ("a", "a"): lambda: (x[1] == y[1] or "*" in (x[1], y[1])) and (x[3] == y[3] or -1 in (x[3], y[3])),
        ("a", "f"): lambda: False,
        ("a", "s"): lambda: False,
        ("a", "u"): lambda: y[1] == -1 or (y[4] == "array" and (x[3] == -1 or x[3] == y[1])),
        ("f", "f"): lambda: x[1] == y[1] and x[2] == y[2],
        ("f", "s"): lambda: False,
        ("f", "u"): lambda: same_object,
        ("s", "s"): lambda: x[1] == y[1],
        ("s", "u"): lambda: y[1] == -1 or y[4] == "class:" + x[1].rsplit(".", 1)[0],
        ("u", "u"): lambda: same_object,
    }
    return table[(a, b)]()


def depends(first, second):
    """Whether two transitions of different actors may not be exchanged, from their footprints."""
    for x in first:
        for y in second:
            if x[0] in "mp" or y[0] in "mp":
                if x[0] == y[0] and x[1] == y[1] and x[1] != -1:
                    return True
            elif "w" in _mode(x) or "w" in _mode(y):
                if _memory(*sorted((x, y), key=lambda entry: entry[0])):
                    return True
    return False


def _local(tail, where):
    # The controller writes exactly two hexadecimal digits per local opcode.
    try:
        codes = bytes.fromhex(tail)
    except (TypeError, ValueError):
        raise ValueError(f"invalid local opcode sequence after {where}") from None
    if len(tail) != 2 * len(codes):
        raise ValueError(f"invalid local opcode sequence after {where}")
    for code in codes:
        if code in HEADS:
            raise ValueError(f"an instruction that another thread can see (opcode {code:#x}) ran inside a transition, after {where}")
    return len(codes)


def _same_actors(actual, expected):
    """JSON booleans and floats can compare equal to integer actor IDs."""
    return actual == expected and all(type(a) is int for a in actual)


def _waiting_actors(end):
    # Object identities in the wait details are local to the individual JVM.
    waiting = end.get("waiting")
    if not isinstance(waiting, list) or any(not isinstance(w, dict) or type(w.get("actor")) is not int for w in waiting):
        raise ValueError("invalid terminal waiting actors")
    return [w["actor"] for w in waiting]


def _instructions(event):
    """Count a transition only if it includes the head and its complete local tail."""
    if not isinstance(event.get("at"), str) or not event["at"] or type(event.get("op")) is not int:
        raise ValueError("a transition needs an instruction location and opcode")
    return 1 + _local(event.get("tail"), event["at"])


def _footprint(event):
    """A head's footprint is of the kind its instruction needs."""
    op, kinds, where = event["op"], {entry[0] for entry in event["fp"]}, event["at"]
    if op not in HEADS:
        raise ValueError(f"a transition is headed by a local instruction (opcode {op:#x}) at {where}")
    for entry in event["fp"]:
        if entry[0] not in "fsFmpau" or len(entry) != {"f": 4, "s": 3, "F": 3, "m": 3, "p": 3, "a": 4, "u": 5}[entry[0]]:
            raise ValueError(f"an unknown footprint entry {entry!r} at {where}")
    if op in FIELD and not kinds & set("fsF"):
        raise ValueError(f"a field access with no field in its footprint at {where}")
    if (op in LOAD or op in STORE) and "a" not in kinds:
        raise ValueError(f"an array access with no array in its footprint at {where}")
    if op in STORE and not any(entry[0] == "a" and "w" in entry[2] for entry in event["fp"]):
        raise ValueError(f"an array store that is recorded as a read at {where}")
    if op in (0xb3, 0xb5) and not any(entry[0] in "fsF" and "w" in _mode(entry) for entry in event["fp"]):
        raise ValueError(f"a field store that is recorded as a read at {where}")
    if op in MONITOR and "m" not in kinds:
        raise ValueError(f"a monitor instruction with no monitor in its footprint at {where}")
    if op in CALL:
        call = event.get("call")
        if call is None and event.get("note") != "blocked":
            raise ValueError(f"a call that neither entered a Java frame nor has a registered effect at {where}")
        if call and call != "java":
            needs = native_effect(call)
            if needs and needs not in kinds:
                raise ValueError(f"the native call at {where} lacks its effect ({needs}): {call}")


def _races(events, actors):
    """The positions at which another order must exist: (position, actors, every) for each race of one run."""
    before = []                     # for each event, the set of earlier events ordered before it, as a bit set
    last = [None] * actors
    found = []
    for j, event in enumerate(events):
        p = event["a"]
        known = 0 if last[p] is None else before[last[p]] | (1 << last[p])
        mine = known
        if event["fp"]:
            for i in range(j):
                other = events[i]
                if other["a"] == p or not other["fp"] or not depends(other["fp"], event["fp"]):
                    continue
                if not known >> i & 1:
                    enabled = other["en"]
                    if p in enabled:
                        found.append((i, (p,), False))
                    else:
                        waited = sorted({events[k]["a"] for k in range(i + 1, j) if events[k]["a"] in enabled and known >> k & 1})
                        found.append((i, tuple(waited), False) if waited else (i, tuple(enabled), True))
                mine |= before[i] | (1 << i)
        before.append(mine)
        last[p] = j
    return found


def verify(receipt, records, allowed=None):
    """Check an exploration's records against its receipt. Returns a summary; raises ValueError at the first failure."""
    if receipt.get("schema") != "schedule-cover/v1":
        raise ValueError("not a schedule-cover/v1 receipt")
    actors = receipt["actors"]
    if (type(actors) is not int or actors < 1 or type(receipt["runs"]) is not int
            or type(receipt["transitions"]) is not int or type(receipt["complete"]) is not bool):
        raise ValueError("invalid schedule counts or completion flag")
    if receipt["complete"] and receipt.get("earlyStop") is not None:
        raise ValueError("an early-stopped exploration cannot be complete")
    if receipt["complete"] and (receipt.get("refusal") is not None or receipt.get("stopped") is not None):
        raise ValueError("a stopped or refused exploration cannot be complete")
    explored = [r for r in records if "replayOf" not in r]
    replays = [r for r in records if "replayOf" in r]
    if len(explored) != receipt["runs"] or not explored:
        raise ValueError("the receipt counts other runs than the records hold")
    edges = {}                      # (parent_node, actor) -> child_node in the shared choice-prefix tree
    node_step = [None]              # transition executed on entering this node
    node_enabled = [None]           # actors enabled here, before choosing any outgoing edge
    node_children = [set()]         # node_id -> actors tried directly from node_id
    run_nodes = []                  # run_number -> array('I') of prefix node_id before each transition position
    terminals = {}
    transitions = instructions = 0
    for number, record in enumerate(explored):
        events = record["events"]
        if (record.get("schema") != "schedule-run/v1" or type(record["actors"]) is not int
                or record["actors"] != actors or record["scenario"] != receipt["scenario"]):
            raise ValueError(f"run {number} is of another scenario or kind")
        if (not _same_actors(record["choices"], [event["a"] for event in events])
                or not _same_actors(record["given"], record["choices"][:len(record["given"])])):
            raise ValueError(f"run {number} did not follow the schedule it was given")
        if not isinstance(record.get("preludes"), list) or len(record["preludes"]) != actors:
            raise ValueError(f"run {number} needs one prelude per actor")
        for prelude in record["preludes"]:
            instructions += _local(prelude, "an actor's first instruction")
        end = record["terminal"]
        node = 0
        path = array("I")
        for position, event in enumerate(events):
            actor = event["a"]
            path.append(node)
            enabled = event.get("en")
            if type(actor) is not int or not isinstance(enabled, list) or actor not in enabled or not 0 <= actor < actors:
                raise ValueError(f"run {number} ran an actor that was not enabled at position {position}")
            if node_enabled[node] is None:
                if any(type(a) is not int or not 0 <= a < actors for a in enabled) or len(set(enabled)) != len(enabled):
                    raise ValueError(f"invalid enabled actors at position {position} in run {number}")
                node_enabled[node] = enabled
            elif not _same_actors(enabled, node_enabled[node]):
                raise ValueError(f"run {number} differs at position {position} from an earlier run with the same choices before it")
            instructions += _instructions(event)
            # Only the instruction a refusal stopped at has no settled effect.
            if end["kind"] != "refused" or position != len(events) - 1:
                _footprint(event)
            step = (event["at"], event["op"], event["tail"], tuple(entry[0] for entry in event["fp"]), event.get("note"))
            edge = (node, actor)
            child = edges.get(edge)
            if child is None:
                child = len(node_step)
                edges[edge] = child
                node_step.append(step)
                node_enabled.append(None)
                node_children.append(set())
                node_children[node].add(actor)
            elif node_step[child] != step:
                raise ValueError(f"run {number} differs at position {position} from an earlier run with the same choices before it")
            node = child
        run_nodes.append(path)
        transitions += len(events)
        if end["kind"] == "refused":
            if receipt["complete"] or number != len(explored) - 1:
                raise ValueError(f"run {number} was refused and the exploration went on, or calls itself complete")
            continue
        endings = end["ends"].split(",")
        if (end["kind"] not in ("complete", "blocked") or (end["kind"] == "complete") != (not end["waiting"])
                or len(endings) != actors or " | " in end["ends"]
                or [i for i, result in enumerate(endings) if result == "unfinished"] != _waiting_actors(end)):
            raise ValueError(f"run {number} ends in no terminal state")
        key = end["observation"] + " | " + end["ends"]
        terminals.setdefault(key, {"kind": end["kind"], "runs": 0, "first": number})["runs"] += 1
    if transitions != receipt["transitions"]:
        raise ValueError("the receipt counts other transitions than the records hold")
    refusal = receipt.get("refusal")
    last = explored[-1]
    if refusal is not None or last["terminal"]["kind"] == "refused":
        if (not isinstance(refusal, dict) or last["terminal"]["kind"] != "refused"
                or receipt.get("stopped") is not None or receipt.get("earlyStop") is not None
                or type(refusal.get("run")) is not int or refusal["run"] != len(explored) - 1
                or any(refusal.get(k) != last["terminal"].get(k) for k in ("kind", "class", "at", "why"))
                or ("schedule" in refusal and not _same_actors(refusal["schedule"], last["choices"]))):
            raise ValueError("the receipt's controller refusal differs from the final explored run")
    listed = {t["observation"] + " | " + t["ends"]: t for t in receipt["terminals"]}
    if (len(listed) != len(receipt["terminals"]) or set(listed) != set(terminals)
            or any(listed[k]["kind"] != v["kind"] or type(listed[k]["runs"]) is not int or listed[k]["runs"] != v["runs"]
                   or type(listed[k].get("first")) is not int or listed[k]["first"] != v["first"]
                   or listed[k]["observation"] != explored[v["first"]]["terminal"]["observation"]
                   or ("schedule" in listed[k] and not _same_actors(listed[k]["schedule"], explored[v["first"]]["choices"]))
                   for k, v in terminals.items())):
        raise ValueError("the receipt lists other terminal observations than the records hold")
    summary = {"schema": "schedule-cover-check/v1", "scenario": receipt["scenario"], "actors": actors, "runs": len(explored),
               "transitions": transitions, "instructions": instructions, "complete": False,
               "terminals": [{"terminal": key, **value} for key, value in sorted(terminals.items(), key=lambda item: item[1]["first"])],
               "rests_on": ["sequential consistency", "the JVM's report of the object and field of each field access",
                            "the registered effects of native methods", "class loading, initialization and linkage run whole",
                            "no spurious wakeup, no interrupt, no timeout"]}

    def checked_replays():
        by_first = {}
        for item in receipt.get("replays", ()):
            first = item.get("of")
            terminal = terminals.get(item.get("terminal"))
            if (type(first) is not int or terminal is None or first != terminal["first"]
                    or not _same_actors(item.get("schedule"), explored[first]["choices"])):
                raise ValueError("the receipt identifies a different replay schedule")
        for replay in replays:
            target = replay.get("replayOf")
            if not isinstance(target, int) or isinstance(target, bool) or not 0 <= target < len(explored):
                raise ValueError(f"a replay names run {target!r}, which is not among the explored runs")
            if target in by_first:
                raise ValueError(f"conflicting replay records for run {target}")
            if (replay.get("schema") != "schedule-run/v1" or type(replay.get("actors")) is not int
                    or replay["actors"] != actors or replay.get("scenario") != receipt["scenario"]):
                raise ValueError(f"replay of run {target} is of another scenario or kind")
            for prelude in replay.get("preludes", ()):
                _local(prelude, "a replay actor's first instruction")
            for event in replay.get("events", ()):
                _instructions(event)
            replay_end = replay.get("terminal") or {}
            if replay_end.get("kind") != "refused":
                if replay_end.get("kind") not in ("complete", "blocked") or (replay_end["kind"] == "complete") != (not replay_end.get("waiting")):
                    raise ValueError(f"replay of run {target} ends in no terminal state")
            by_first[target] = replay
        return by_first

    def repeated(by_first, terminal):
        """Whether the records hold a second run of this observation's first schedule, with the same result."""
        again, original = by_first.get(terminal["first"]), explored[terminal["first"]]
        if again is None:
            return False
        end = again["terminal"]
        return (_same_actors(again.get("given"), original["choices"])
                and _same_actors(again.get("choices"), original["choices"])
                and _same_actors([e["a"] for e in again["events"]], original["choices"])
                and again.get("preludes") == original.get("preludes")
                and end.get("kind") == terminal["kind"]
                and end.get("observation") == original["terminal"]["observation"]
                and end.get("ends") == original["terminal"]["ends"]
                and _waiting_actors(end) == _waiting_actors(original["terminal"])
                and all(_same_actors(b.get("en"), a["en"])
                        and (b["at"], b["op"], b["tail"]) == (a["at"], a["op"], a["tail"])
                        for a, b in zip(original["events"], again["events"])))

    early = receipt.get("earlyStop")
    if early is not None:
        if not isinstance(early, dict) or early.get("objective") != "first-outside-witness":
            raise ValueError("unknown early-stop policy in receipt")
        early_allowed = early.get("allowed")
        if not isinstance(early_allowed, list) or not early_allowed or not all(isinstance(x, str) for x in early_allowed):
            raise ValueError("an early-stopped exploration must name its allowed observations")
        if allowed is not None and list(allowed) != early_allowed:
            raise ValueError("the early-stopped exploration was run for different allowed observations")
        allowed_set = set(allowed if allowed is not None else early_allowed)
        first_outside = next((idx for idx, rec in enumerate(explored)
                              if rec["terminal"]["kind"] in ("complete", "blocked")
                              and rec["terminal"]["observation"] not in allowed_set), None)
        if (first_outside is None or type(early.get("witnessRun")) is not int
                or early["witnessRun"] != first_outside or first_outside != len(explored) - 1):
            raise ValueError("the receipt's early-stop witness index differs from the records")
        witness_end = explored[first_outside]["terminal"]
        witness_key = witness_end["observation"] + " | " + witness_end["ends"]
        if early.get("terminal") != witness_key:
            raise ValueError("the receipt's early-stop terminal differs from the records")

    if not receipt["complete"]:
        summary["open"] = receipt.get("refusal") or receipt.get("stopped")
        if not summary["open"]:
            raise ValueError("an incomplete exploration that names no first stop")
        by_first = checked_replays()
        repeated_keys = {key for key, terminal in terminals.items() if repeated(by_first, terminal)}
        if early is not None:
            summary["earlyStop"] = {"objective": early["objective"], "witnessRun": early["witnessRun"],
                                    "terminal": early["terminal"], "replayed": early["terminal"] in repeated_keys}
        # A search that stopped short refutes a claim only by a schedule that was run a second time. One made by an
        # explorer that replayed complete searches alone has none, and its outside observation stays open.
        return _judge(summary, allowed, repeated_keys, listed)
    obligations = 0
    for number, record in enumerate(explored):
        nodes = run_nodes[number]
        for position, wanted, every in _races(record["events"], actors):
            obligations += 1
            tried = node_children[nodes[position]]
            if (every and not set(wanted) <= tried) or (not every and not set(wanted) & tried):
                raise ValueError(f"run {number} shows a race at position {position} whose other order (actor {' or '.join(map(str, wanted))}) no run takes")
    by_first = checked_replays()
    for key, terminal in terminals.items():
        if not repeated(by_first, terminal):
            raise ValueError(f"the schedule of the observation {key!r} was not run a second time with the same result")
    summary.update(complete=True, raceObligations=obligations)
    return _judge(summary, allowed, set(terminals), listed)


def _judge(summary, allowed, repeated, listed):
    """With the observations a claim allows: established when the exploration is complete and saw no other, refuted
    by an observation outside them whose schedule was run a second time (`repeated`). `outside` lists those first;
    one that was not run again is in `unrepeated` as well and refutes nothing."""
    if allowed is not None:
        outside = [t["terminal"] for t in summary["terminals"] if listed[t["terminal"]]["observation"] not in allowed]
        twice = [key for key in outside if key in repeated]
        summary["allowed"] = list(allowed)
        summary["outside"] = twice + [key for key in outside if key not in repeated]
        if len(twice) < len(outside):
            summary["unrepeated"] = [key for key in outside if key not in repeated]
        summary["verdict"] = "refuted" if twice else "established" if summary["complete"] else "open"
    return summary
