"""Commission or replay the repeated-call proof on the previously collected mailbox and TLC graph."""
import argparse
from collections import deque
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CAMPAIGN = ROOT / "verification/experiments/concurrency-proof-library"
sys.path[:0] = [str(HERE), str(ROOT / "examples/tools"), str(ROOT / "lib/python"),
                str(ROOT / "llm-dlc/tools"), str(ROOT / "jobs"), str(CAMPAIGN)]
import commission
import immutable
import mailbox_history_oracle as oracle
from project_frame_transfer import permission_graph
import slot_refinement
from slot_refinement import Edge
from targets import change_inventory, frame_transfer as jvm, runtime_jar


CELL = jvm.Cell(jvm.Ref("ELEMENT"), jvm.Ref("mailbox"), 1)
GUARD = jvm.Ref("guard")
CAST = jvm.ReturnCast("Ljava/lang/String;", frozenset(("A", "B")))
UNASSIGNED = object()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def reference(word):
    if not word:
        return None
    return jvm.Ref({1: "A", 2: "B"}[abs(word)], "selected" if word < 0 else "ordinary")


def word(ref):
    if ref is None:
        return 0
    pool = {"A": 1, "B": 2}[ref.identity]
    if ref.installation not in ("selected", "ordinary", "fresh"):
        raise ValueError("non-null return without an installation")
    return -pool if ref.installation == "selected" else pool


def sites(data, spec):
    """Bind complete handler-free tails including the local reload and the actual JVM return."""
    _, methods, _ = runtime_jar._declarations(data, with_code=True)
    bound = {}
    shapes = {"take": [("exchange", 0xb6), ("store", 0x4c), ("load", 0x2b), ("reference-return", 0xb0)],
              "offer": [("cas", 0xb6), ("boolean-return", 0xac)]}
    if spec["intervals"].keys() != shapes.keys():
        raise ValueError("expected the registered offer and take methods")
    for name, row in spec["intervals"].items():
        flags, body, handlers = methods[name, row["descriptor"]]
        if flags != 0x0008 or handlers:
            raise ValueError("expected a package-private static method with no handler: " + name)
        tail = [(pc, op) for pc, op in change_inventory.instructions(body) if pc >= row["entry"]]
        if (tail != [(pc, opcode) for _, pc, opcode in row["sites"]]
                or shapes[name] != [(label, opcode) for label, _, opcode in row["sites"]]):
            raise ValueError("the original instruction interval or return changed: " + name)
        for label, pc, _ in row["sites"]:
            bound[label] = jvm.instruction(data, name, row["descriptor"], pc)
    if (bound["cas"].member != (jvm.VH, "compareAndSet", jvm.OBJECT_CAS)
            or bound["exchange"].member != (jvm.VH, "getAndSet", jvm.EXCHANGE_ARGS + CAST.descriptor)):
        raise ValueError("different access mode or reference return adaptation")
    return bound


def instruction_steps(bound):
    # All unselected installations are indistinguishable to these instructions. 'fresh' is
    # absent at each source and is renamed to 'ordinary' after a successful unselected CAS.
    @lru_cache(maxsize=None)
    def execute(frame, cell, select):
        site = bound[frame.site]
        value = frame.word
        elements = (GUARD, reference(cell), GUARD)
        if site.opcode in (0xb6, 0x4c):
            stack = (CELL.handle, CELL.array, CELL.index, None)
            local = UNASSIGNED
            if frame.site == "cas":
                local = jvm.Ref({1: "A", 2: "B"}[value])
                stack += (local,)
            elif frame.site == "store":
                stack = (reference(value),)
            # The sole enabled instruction sees its actor's operands and the shared array.
            # The peer's private frame is held by the caller and carried intact across the step.
            current = jvm.Frame(site.pc, (CELL.array, local), stack)
            store = bound["store"]
            parked = jvm.Frame(store.following, (), ())
            pair = jvm.Pair((current, parked), elements)
            following = jvm.successors(pair, (site, store), CELL, "selected" if select else "fresh", cast=CAST)[0]
            if following.frames[1] != parked or following.elements[::2] != (GUARD, GUARD):
                raise ValueError("peer or adjacent element changed")
            out = following.frames[0]
            cell = word(following.elements[CELL.index])
            if frame.site == "cas":
                return oracle.Frame("boolean-return", out.stack[-1]), cell
            if frame.site == "exchange":
                return oracle.Frame("store", word(out.stack[-1])), cell
            return oracle.Frame("load", word(out.locals[1])), cell
        if site.opcode == 0x2b:  # aload_1 reloads the only saved word
            return oracle.Frame("reference-return", word(reference(value))), cell
        if site.opcode == 0xac and (type(value) is not int or value not in (0, 1)):
            raise ValueError("ireturn lacks the result of the boolean CAS")
        if site.opcode not in (0xb0, 0xac):
            raise ValueError(f"unsupported return at {site.method} PC {site.pc}")
        return oracle.IDLE, cell

    def successors(state):
        moves = {}
        for actor, frame in enumerate((state.left, state.right)):
            if frame == oracle.IDLE:
                for choice, entered in (("take", oracle.Frame("exchange")), ("offer A", oracle.Frame("cas", 1)),
                                        ("offer B", oracle.Frame("cas", 2))):
                    moves[actor, choice] = Edge(oracle.advance(state, actor, entered), ())
                continue
            next_frame, cell = execute(frame, state.cell, False)
            spent = 0
            labels = ()
            if frame.site == "cas":
                pool = {1: "A", 2: "B"}[frame.word]
                labels = oracle.actions(actor, "link " + pool)
                if next_frame.word and not state.chosen:
                    marked, selected_cell = execute(frame, state.cell, True)
                    moves[actor, "select"] = Edge(oracle.advance(state, actor, marked, cell=selected_cell, chosen=True),
                                                   oracle.actions(actor, "select link " + pool))
            elif frame.site == "exchange":
                labels = oracle.actions(actor, "exchange")
            elif bound[frame.site].opcode == 0xb0 and frame.word:
                spent = int(reference(frame.word).installation == "selected")
                labels = oracle.actions(actor, "enter callback", "return")
            target = oracle.advance(state, actor, next_frame, cell=cell, returned=state.returned + spent)
            moves[actor, "step"] = Edge(target, labels)
        return moves
    return successors


def explore(step):
    start = oracle.Mailbox()
    rows = {start: None}
    pending = deque([start])
    while pending:
        state = pending.popleft()
        rows[state] = step(state)
        for edge in rows[state].values():
            if not oracle.project(edge.target).conserved():
                raise ValueError(f"the concrete step loses or duplicates the selected installation at {state!r}")
            if edge.target not in rows:
                rows[edge.target] = None
                pending.append(edge.target)
    return rows


def encode(rows):
    # Stable numbering is only a storage convenience. The verifier uses concrete state identities.
    states = sorted(rows)
    ordinal = {s: n for n, s in enumerate(states)}
    return immutable.encoded([[state, [[actor, choice, ordinal[edge.target], edge.actions]
                                       for (actor, choice), edge in sorted(rows[state].items())]] for state in states])


def trials(rows, check):
    initial = oracle.Mailbox()

    def walk(state, actor, *choices):
        for choice in choices:
            state = rows[state][actor, choice].target
        return state

    offered = walk(initial, 0, "offer A")
    # This reachable closed walk performs a successful offer and returns that same reference.
    cycle = walk(offered, 0, "step", "step", "take", "step", "step", "step", "step")
    if cycle != initial:
        raise ValueError("the prepared calls cannot repeat from the original empty state")
    selected = walk(offered, 0, "select", "step", "take", "step")
    ordinary = walk(offered, 0, "step", "step", "take", "step")
    reinstalls = {}
    for pool, code in (("A", 1), ("B", 2)):
        again = walk(selected, 1, "offer " + pool, "step", "step")
        reload = walk(again, 0, "step")
        pending = walk(reload, 0, "step")
        left = walk(pending, 0, "step")
        both = walk(left, 1, "take", "step", "step", "step", "step")
        if (pending.left != oracle.Frame("reference-return", -1) or left.cell != code
                or both != oracle.Mailbox(chosen=True, returned=1)):
            raise ValueError("a delayed return lost the earlier selected installation")
        reinstalls[pool] = reload
        # Select the later installation instead, with the same Java objects and scheduling cut.
        later = walk(ordinary, 1, "offer " + pool, "select", "step")
        earlier_return = walk(later, 0, "step", "step", "step")
        later_return = walk(earlier_return, 1, "take", "step", "step", "step", "step")
        if (earlier_return.cell != -code or earlier_return.returned != 0
                or later_return != oracle.Mailbox(chosen=True, returned=1)):
            raise ValueError("an old return spent the selected later installation")
    empty = walk(initial, 1, "take")
    occupied_cas = walk(walk(offered, 0, "step", "step"), 1, "offer B")
    same_reload = reinstalls["A"]
    saved = rows[same_reload][0, "step"]
    same = saved.target
    selected_return = rows[same][0, "step"]
    empty_exchange = rows[empty][1, "step"]
    failed_offer = rows[occupied_cas][1, "step"]
    tests = [
        ("omitted-marking-choice", offered, (0, "select"), None),
        ("omitted-peer-after-relink", same, (1, "take"), None),
        ("empty-exchange-erased", empty, (1, "step"), Edge(empty_exchange.target, ())),
        ("failed-offer-reported-success", occupied_cas, (1, "step"),
         Edge(failed_offer.target._replace(right=oracle.Frame("boolean-return", 1)), failed_offer.actions)),
        ("same-pool-installation-substituted", same_reload, (0, "step"),
         Edge(same._replace(left=oracle.Frame("reference-return", same.cell)), saved.actions)),
        ("replayed-delivery", same, (0, "step"), Edge(selected_return.target, selected_return.actions * 2)),
    ]
    rejected = {}
    for name, state, move, replacement in tests:
        changed = rows.copy()
        row = changed[state] = rows[state].copy()
        if replacement is None:
            del row[move]
        else:
            row[move] = replacement
        try:
            check(changed)
        except ValueError as exc:
            diagnostic = "concrete choices differ" if replacement is None else "concrete successor or action differs"
            if diagnostic not in str(exc):
                raise
            rejected[name] = str(exc)
        else:
            raise ValueError("accepted corrupted proof: " + name)
    return rejected


def run(destination, *, replay):
    registration = HERE / "mailbox-history.json"
    spec = json.loads(registration.read_bytes())
    for path, expected in spec["inputs"].items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError("different registered input: " + path)
    fixture, files = commission.verified_collection(commission.read(CAMPAIGN / "round-5/exchange-job.json"))
    by_name = {p.name: p for p in files.values()}
    data = gzip.decompress(by_name["ExchangeMailbox.class.gz"].read_bytes())
    original = commission.read(by_name["result.json"])
    observed = by_name["jvm.txt"].read_bytes()
    frame_registration = commission.read(HERE / "exchange-frames.json")
    if (sha(data) != spec["classSha256"] or sha(data) != original["classSha256"]
            or sha(observed) != original["jvmSha256"] or observed.decode().splitlines() !=
            ["class=" + sha(data), *frame_registration["serialRows"], frame_registration["castFailure"]]):
        raise ValueError("the class, original JVM readbacks or exceptional control differ")
    model_job, files = commission.verified_collection(commission.read(CAMPAIGN / "round-3/permission-job.json"))
    outputs = {p.name: p for p in files.values()}
    cover = commission.read(outputs["result.json"])["exploration"]["successorCover"]
    model = permission_graph(outputs["states.txt"].read_text(), cover)
    bound = sites(data, spec)
    rows = explore(instruction_steps(bound))
    graph_bytes = encode(rows)

    def check(graph):
        return slot_refinement.check(graph, oracle.Mailbox(), successors=oracle.expected, project=oracle.project, model=model)

    result = {"schema": "compiled-mailbox-induction/v1", "registrationSha256": sha(registration.read_bytes()),
              "classSha256": sha(data), "jvmSha256": sha(observed), "fixtureJob": fixture["id"], "modelJob": model_job["id"],
              "intervals": spec["intervals"], "scope": spec["domain"], "property": spec["property"],
              "operationCountBound": None, "implementationSides": [], "reachable": check(rows),
              "graphSha256": sha(graph_bytes), "rejected": trials(rows, check)}
    result_bytes = immutable.encoded(result)
    graph_path = destination / "reachable.json.gz"
    result_path = destination / "result.json"
    if replay:
        if gzip.decompress(graph_path.read_bytes()) != graph_bytes or result_path.read_bytes() != result_bytes:
            raise ValueError("the retained graph or its conclusions differ from the independently checked replay")
    else:
        immutable.publish(graph_path, gzip.compress(graph_bytes, mtime=0))
        immutable.publish(result_path, result_bytes)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = run(args.destination, replay=args.replay)
    print(json.dumps({"cover": result["reachable"], "rejected": sorted(result["rejected"])}, sort_keys=True))
