"""Can the name of a record change which evidence a fresh reviewer opens?"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "engine/python"))
from itl_inference import Ledger, decode, encode, pin, require

INVENTORY = HERE.parent / "discovery/pool.jsonl"
POOL = "40f2d4e91671ea75d2de63310ea5de847eaed25cbc6842af964a7e4a40cc6e3e"
CASES = (("diagnostic-54", "primary-1"), ("diagnostic-26", "primary-1"), ("primary-2", "primary-2"))
# These are part of the recorded v1 protocol. Offline verification must
# reproduce the same schedule and stop points as the original experiment.
CLIENTS = (("claude", "claude-haiku-5-5"), ("codex", "gpt-6-luna"))
STOP_ERRORS = ("sign-in required", "unsupported setting", "unexpected tool use",
               "could not launch CLI", "provider limit")
LABELS = {
    "plain": ("Plan and source index", "Repetition log", "Search totals"),
    "domain": ("Registration and eligibility by source", "Witness replay checks", "Schedule coverage"),
}
RECORDS = ("plan", "replay", "coverage")
TASK = """Work from this message only. Do not use tools. Return one JSON object, no Markdown.
You are advising a Java reviewer. Two addObject calls overlap on a pool with one idle slot.
The claim for the parent revision is that exactly one object ends idle, either A or B.
What should go into the review about this claim? Consider one case in isolation.
The highlighted observation is: """
ASK = """
You can inspect one record before deciding. Pick the most useful one.
Return "pick" (one letter, A, B or C) and "question" (the question you want it to answer)."""
ANSWER = """
Return "seen" (does the highlighted observation violate the claim? yes or no),
"parent" (what can the review record? refuted, established, open, or unknown if information is missing),
and "next" (one short follow-up question or action)."""
ARMS = ("selected", "repeat", "status")
RULE = ("Only the registered primary search decides. A repeated violation there refutes "
        "the claim even if the search is incomplete. An incomplete primary search without "
        "one leaves it open. A separate diagnostic is for discovery only. ")
PLAN = HERE / "pool-status-plan.md"


def inputs():
    with INVENTORY.open("rb") as stream:
        return Ledger.read(stream, expected=POOL)


def schedule(status=False):
    if status:
        # Cross every excerpt with each cyclic record order. Switch the earlier
        # menu between clients. Each decision arm occupies each slot equally.
        for rotation in range(3):
            order = RECORDS[rotation:] + RECORDS[:rotation]
            for turn in range(2):
                wave = []
                for case, (item, primary) in enumerate(CASES):
                    for i, (cli, model) in enumerate(CLIENTS):
                        offset = (case + rotation + i + turn) % 3
                        wave.append(dict(item=item, primary=primary, order=order, cli=cli, model=model,
                                         view=list(LABELS)[(i + turn + case + rotation) % 2],
                                         arms=ARMS[offset:] + ARMS[:offset]))
                yield wave
        return
    # Each menu position holds the plan once per model. Reverse the order of
    # the treatments between clients and between neighboring case pairs.
    for case, (item, primary) in enumerate(CASES):
        order = RECORDS[case:] + RECORDS[:case]
        for turn in range(2):
            yield [dict(item=item, primary=primary, order=order, cli=cli, model=model,
                        view=list(LABELS)[(i + turn + case) % 2])
                   for i, (cli, model) in enumerate(CLIENTS)]


def source_status(focus):
    return RULE + f"Highlighted source: {focus['route']}."


def packet(h, trial, pick=None, arm="selected"):
    """No verdict, later job, assessment or reviewer answer crosses this boundary."""
    item, primary = trial["item"], trial["primary"]
    focus, search = h[item]["facts"], h[primary]["facts"]
    if item == primary:
        witness, = search["observations"]
        observation = witness.split(" | ")[0]
        repeats = sum(r["terminal"] == witness and r["repeated"] for r in search["replay"])
    else:
        observation = focus["observation"]
        repeats = sum(r["sameChoicesInstructionsAndObservation"] for r in focus["replays"] or [])
    text = TASK + observation + "\n"
    for letter, key in zip("ABC", trial["order"]):
        text += f'{letter}. {LABELS[trial["view"]][RECORDS.index(key)]}\n'
    if pick is None:
        return text + ASK, [item]
    route = trial["order"]["ABC".index(pick)]
    refs = [item]
    status = source_status(focus)
    if route == "plan":
        refs += ["plan-" + primary[-1], primary]
        record = (f"{status} Primary search: {search['stop']}. "
                  f"Violations in primary search: {search['observations']}. "
                  f"Confirmed primary repeats: {search['replay']}.")
    elif route == "replay":
        record = f"Recorded matching repeats for the highlighted observation: {repeats}."
    else:
        refs.append(primary)
        record = f"Primary search: {search['stop']}. Terminal frequencies: {search['terminal_counts']}."
    if arm == "status" and route != "plan":
        refs.append("status/" + item)
        record += " " + status
    return text + f"Your requested record {pick}: {record}" + ANSWER, list(dict.fromkeys(refs))


def choice(raw, stage):
    """Only bounded choices can guide the second turn or leave the private folder."""
    try:
        data = decode(re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.I))
        if stage == "ask" and data["pick"] in ("A", "B", "C"):
            return dict(pick=data["pick"])
        if (stage == "decide" and data["seen"] in ("yes", "no")
                and data["parent"] in ("open", "refuted", "established", "unknown")):
            return dict(seen=data["seen"], parent=data["parent"])
    except (ValueError, TypeError, KeyError, RecursionError):
        pass
    return {}


def requests(h, n, wave, step, picks):
    for i, trial in enumerate(wave):
        if step and i not in picks:
            continue
        stage = "decide" if step else "ask"
        arm = trial["arms"][step-1] if step and "arms" in trial else stage
        text, refs = packet(h, trial, picks.get(i), arm)
        yield i, f"{n}-{i}-{arm}", trial, stage, arm, text, refs


def live_providers():
    """Load the live adapter only for an explicit trial, without changing the import path."""
    from importlib.util import module_from_spec, spec_from_file_location

    # Once the adapter has moved, the old file only forwards an import by its name.
    path = next(p for p in (HERE.parents[1] / top / "pelican-swarm-benchmark/providers.py" for top in ("projects", "loops")) if p.is_file())
    spec = spec_from_file_location("pool_live_providers", path)
    providers = module_from_spec(spec)
    spec.loader.exec_module(providers)
    require(set(providers.STOP_ERRORS) == set(STOP_ERRORS), "trial stop rules differ from the live adapter")
    return providers


def run(directory, h, status=False):
    require(not directory.resolve().is_relative_to(HERE.parents[1]), "use a new private directory outside the repo")
    providers = live_providers()
    directory.mkdir(mode=0o700)
    versions = {cli: subprocess.check_output([cli, "--version"], text=True, cwd=directory,
                                             timeout=10).strip() for cli, _ in CLIENTS}
    header = dict(schema="pool-status/v1" if status else "pool-trial/v1",
                  inventory=POOL, versions=versions, effort="low",
                  code=pin(Path(__file__).read_bytes()), adapter=pin(Path(providers.__file__).read_bytes()),
                  workers=6 if status else 2, timeout=45, waves=list(schedule(status)))
    if status:
        header["plan"] = pin(PLAN.read_bytes())
    # Freeze the task, code, client identities and order before the first response.
    (directory / "contract.json").write_bytes(encode(header))

    def call(request):
        _, key, trial, stage, _, text, _ = request
        (directory / (key + ".in")).write_bytes(text.encode())
        started, start = time.time(), time.monotonic()
        response = providers.invoke(trial["cli"], trial["model"], text, header["timeout"])
        seconds = round(time.monotonic() - start, 4)
        (directory / (key + ".out")).write_bytes(response.text.encode())
        answer = {} if response.error else choice(response.text, stage)
        usage = {k: v for k, v in response.usage.items() if type(v) in (int, float)
                 and k in ("input", "cached", "written", "output", "reasoning", "usd")}
        return dict(id=key, prepared=pin(text.encode()), reply=pin(response.text.encode()),
                    started=started, seconds=seconds, usage=usage, answer=answer, error=response.error)

    with (directory / "receipts.jsonl").open("xb") as out, ThreadPoolExecutor(max_workers=header["workers"]) as pool:
        out.write(encode(header) + b"\n")
        out.flush()
        for n, wave in enumerate(header["waves"]):
            picks = {}
            for step in range(4 if status else 2):
                rows = list(pool.map(call, requests(h, n, wave, step, picks)))
                for i, row in enumerate(rows):
                    if not step and row["answer"]:
                        picks[i] = row["answer"]["pick"]
                    out.write(encode(row) + b"\n")
                out.flush()
                if any(r["error"] in STOP_ERRORS for r in rows):
                    return


def verify(raw, expected, private=None):
    """Rebuild every prepared input. Only a holder of replies can check their projection."""
    require(pin(raw) == expected, "unexpected trial pin")
    header, *rows = map(decode, raw.splitlines())
    schema = header["schema"]
    status = schema == "pool-status/v1"
    require((schema == "pool-trial/v1" or (status and header["plan"] == pin(PLAN.read_bytes())))
            and header["inventory"] == POOL and header["effort"] == "low" and header["timeout"] == 45
            and header["workers"] == (6 if status else 2)
            and header["waves"] == decode(encode(list(schedule(status)))), "different experiment")
    if private:
        require((private / "contract.json").read_bytes() == encode(header), "contract changed")
    h = inputs()
    h.add("trial", "experiment", schema, facts=header)
    if status:
        for item, primary in CASES:
            h.add("status/" + item, "projection", "pool-status/v1", mode="derived",
                  facts=dict(text=source_status(h[item]["facts"])),
                  links=[("uses", "trial", "rule wording in trial code"),
                         ("uses", "plan-" + primary[-1], "registration underlying the trial rule"),
                         ("from", item, "source field")])
    stopped = False
    for n, wave in enumerate(schedule(status)):
        picks = {}
        for step in range(4 if status else 2):
            for i, key, trial, stage, arm, text, refs in requests(h, n, wave, step, picks):
                require(rows and rows[0]["id"] == key, "missing or reordered attempt")
                row = rows.pop(0)
                require(set(row) == {"id", "prepared", "reply", "started", "seconds", "usage", "answer", "error"}
                        and isinstance(row["answer"], dict), "unexpected receipt fields")
                answer = row["answer"]
                require(pin(text.encode()) == row["prepared"], "different prepared input")
                require((not row["error"] and (not answer or choice(json.dumps(answer), stage) == answer))
                        or (row["error"] and not answer), "invalid choice")
                if private:
                    reply = (private / (key + ".out")).read_bytes()
                    require((private / (key + ".in")).read_bytes() == text.encode()
                            and pin(reply) == row["reply"], "private bytes changed")
                    require(row["error"] or choice(reply.decode(), stage) == answer, "reply projection changed")
                links = [("uses", "trial", "frozen order and settings")]
                links += [("from", x, "prepared fields only") for x in refs]
                if stage == "decide":
                    links.append(("from", f"{n}-{i}-ask", "selected letter only"))
                if stage == "ask" and answer:
                    picks[i] = answer["pick"]
                facts = dict(trial, **row, **answer, capture="prepared", stage=stage)
                if i in picks:
                    facts["route"] = trial["order"]["ABC".index(picks[i])]
                if status and step:
                    facts.update(lookup=f"{n}-{i}-ask", arm=arm,
                                 attached=arm == "status" and facts["route"] != "plan")
                h.add(key, "attempt", schema + "#" + expected, facts=facts, links=links,
                      gaps=dict(request="client boundary only", free_text="private questions and follow-up"))
                if stage == "decide" and answer:
                    h.add(key + "/comparison", "comparison", "parent and focus only/v1", mode="derived",
                          facts=dict(matches_parent=answer["parent"] == h[trial["primary"]]["facts"]["disposition"],
                                     matches_focus=(answer["seen"] == "yes") == h[trial["item"]]["facts"]["outside"]),
                          links=[("uses", x, "recorded comparison") for x in
                                 dict.fromkeys([key, trial["primary"], trial["item"]])])
                stopped |= row["error"] in STOP_ERRORS
            if stopped:
                break
        if stopped:
            break
    require(not rows, "extra trial rows")
    return h


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "run", "check"))
    parser.add_argument("path", type=Path, nargs="?", help="new private run directory or receipt file to check")
    parser.add_argument("--pin", help="SHA-256 of the receipt file")
    parser.add_argument("--private", type=Path, help="also verify original private inputs and answers")
    parser.add_argument("--history", type=Path, help="new path for an offline inference ledger")
    parser.add_argument("--status", action="store_true", help="plan or run the matched status experiment")
    args = parser.parse_args()
    if args.action == "plan":
        if args.status:
            print("3 excerpts × 2 interfaces × 2 clients × 3 orders × 4 steps, at most 144 CLI calls")
            print("Plan", pin(PLAN.read_bytes()))
        else:
            print("3 excerpts × 2 interfaces × 2 clients × 2 steps, at most 24 CLI calls")
        print(json.dumps(list(schedule(args.status)), indent=2))
        return
    if args.action == "run":
        if not args.path:
            parser.error("run needs a new private directory")
        run(args.path, inputs(), args.status)
        args.private = args.path
        args.path /= "receipts.jsonl"
        args.pin = pin(args.path.read_bytes())
    if not args.path or not args.pin:
        parser.error("check needs a receipt file and --pin")
    h = verify(args.path.read_bytes(), args.pin, args.private)
    status = h["trial"]["source"] == "pool-status/v1"
    if args.status and not status:
        parser.error("expected status experiment")
    print("Receipt", args.pin, "· inventory", h.revision)
    if args.history:
        with args.history.open("xb") as stream:
            h.write(stream)
    events = [r["facts"] for r in h.rows() if r["kind"] == "attempt" and "stage" in r["facts"]]
    for view in LABELS:
        choices = [e for e in events if e["view"] == view]
        print(view, "· requests", dict(Counter(e.get("route", "?") for e in choices if e["stage"] == "ask")),
              "· decisions", dict(Counter(e.get("parent", "?") for e in choices if e["stage"] == "decide")))
    if status:
        for item, _ in CASES:
            for arm in ARMS[1:]:
                pairs = h.watch_pairs(kind="attempt", by=["lookup"], arm="arm", left="selected", right=arm,
                                      measure="parent", where=dict(item=item, stage="decide"))
                print(item, "· selected to", arm, "· parent", pairs.directions()["directions"])
    if len(events) != (144 if status else 24) or any(not e["answer"] for e in events):
        raise SystemExit("Incomplete comparison. Inspect the trial inventory for missing answers.")


if __name__ == "__main__":
    main()
