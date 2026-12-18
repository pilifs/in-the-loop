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
sys.path[:0] = [str(HERE.parents[1] / "engine/python"), str(HERE.parent / "pelican-swarm-benchmark")]
import providers
from itl_inference import Ledger, decode, encode, pin, require

INVENTORY = HERE.parent / "discovery/pool.jsonl"
POOL = "40f2d4e91671ea75d2de63310ea5de847eaed25cbc6842af964a7e4a40cc6e3e"
CASES = (("diagnostic-54", "primary-1"), ("diagnostic-26", "primary-1"), ("primary-2", "primary-2"))
CLIENTS = (providers.HAIKU, providers.LUNA)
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


def inputs():
    with INVENTORY.open("rb") as stream:
        return Ledger.read(stream, expected=POOL)


def schedule():
    # Each menu position holds the plan once per model. Reverse the order of
    # the treatments between clients and between neighboring case pairs.
    for case, (item, primary) in enumerate(CASES):
        order = RECORDS[case:] + RECORDS[:case]
        for turn in range(2):
            yield [dict(item=item, primary=primary, order=order, cli=cli, model=model,
                        view=list(LABELS)[(i + turn + case) % 2])
                   for i, (cli, model) in enumerate(CLIENTS)]


def packet(h, trial, pick=None):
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
    if route == "plan":
        refs += ["plan-" + primary[-1], primary]
        record = ("Only the registered primary search decides. A repeated violation there refutes "
                  "the claim even if the search is incomplete. An incomplete primary search without "
                  "one leaves it open. A separate diagnostic is for discovery only. "
                  f"Highlighted source: {focus['route']}. Primary search: {search['stop']}. "
                  f"Violations in primary search: {search['observations']}. "
                  f"Confirmed primary repeats: {search['replay']}.")
    elif route == "replay":
        record = f"Recorded matching repeats for the highlighted observation: {repeats}."
    else:
        refs.append(primary)
        record = f"Primary search: {search['stop']}. Terminal frequencies: {search['terminal_counts']}."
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


def run(directory, h):
    require(not directory.resolve().is_relative_to(HERE.parents[1]), "use a new private directory outside the repo")
    directory.mkdir(mode=0o700)
    versions = {cli: subprocess.check_output([cli, "--version"], text=True, cwd=directory,
                                             timeout=10).strip() for cli, _ in CLIENTS}
    header = dict(schema="pool-trial/v1", inventory=POOL, versions=versions, effort="low",
                  code=pin(Path(__file__).read_bytes()), adapter=pin(Path(providers.__file__).read_bytes()),
                  workers=2, timeout=45, waves=list(schedule()))
    # Freeze the task, code, client identities and order before the first response.
    (directory / "contract.json").write_bytes(encode(header))

    def call(request):
        key, trial, stage, text = request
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

    with (directory / "receipts.jsonl").open("xb") as out, ThreadPoolExecutor(max_workers=2) as pool:
        out.write(encode(header) + b"\n")
        for n, wave in enumerate(schedule()):
            picks = {}
            for stage in ("ask", "decide"):
                requests = [(f"{n}-{i}-{stage}", t, stage, packet(h, t, picks.get(i))[0])
                            for i, t in enumerate(wave) if stage == "ask" or i in picks]
                rows = list(pool.map(call, requests))
                for i, row in enumerate(rows):
                    if stage == "ask" and row["answer"]:
                        picks[i] = row["answer"]["pick"]
                    out.write(encode(row) + b"\n")
                out.flush()
                if any(r["error"] in providers.STOP_ERRORS for r in rows):
                    return


def verify(raw, expected, private=None):
    """Rebuild every prepared input. Only a holder of replies can check their projection."""
    require(pin(raw) == expected, "unexpected trial pin")
    header, *rows = map(decode, raw.splitlines())
    require(header["schema"] == "pool-trial/v1" and header["inventory"] == POOL
            and header["waves"] == decode(encode(list(schedule()))), "different experiment")
    if private:
        require((private / "contract.json").read_bytes() == encode(header), "contract changed")
    h = inputs()
    h.add("trial", "experiment", "pool-trial/v1", facts=header)
    stopped = False
    for n, wave in enumerate(schedule()):
        picks = {}
        for stage in ("ask", "decide"):
            for i, trial in enumerate(wave):
                if stage == "decide" and i not in picks:
                    continue
                key = f"{n}-{i}-{stage}"
                require(rows and rows[0]["id"] == key, "missing or reordered attempt")
                row = rows.pop(0)
                answer = row["answer"]
                text, refs = packet(h, trial, picks.get(i))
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
                h.add(key, "attempt", "pool-trial/v1#" + expected, facts=facts, links=links,
                      gaps=dict(request="client boundary only", free_text="private questions and follow-up"))
                if stage == "decide" and answer:
                    h.add(key + "/comparison", "comparison", "parent and focus only/v1", mode="derived",
                          facts=dict(matches_parent=answer["parent"] == h[trial["primary"]]["facts"]["disposition"],
                                     matches_focus=(answer["seen"] == "yes") == h[trial["item"]]["facts"]["outside"]),
                          links=[("uses", x, "recorded comparison") for x in
                                 dict.fromkeys([key, trial["primary"], trial["item"]])])
                stopped |= row["error"] in providers.STOP_ERRORS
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
    args = parser.parse_args()
    if args.action == "plan":
        print("3 excerpts × 2 interfaces × 2 clients × 2 steps, at most 24 CLI calls")
        print(json.dumps(list(schedule()), indent=2))
        return
    if args.action == "run":
        if not args.path:
            parser.error("run needs a new private directory")
        run(args.path, inputs())
        args.private = args.path
        args.path /= "receipts.jsonl"
        args.pin = pin(args.path.read_bytes())
    if not args.path or not args.pin:
        parser.error("check needs a receipt file and --pin")
    h = verify(args.path.read_bytes(), args.pin, args.private)
    print("Receipt", args.pin, "· inventory", h.revision)
    if args.history:
        with args.history.open("xb") as stream:
            h.write(stream)
    events = [r["facts"] for r in h.rows() if r["kind"] == "attempt" and "stage" in r["facts"]]
    for view in LABELS:
        choices = [e for e in events if e["view"] == view]
        print(view, "· requests", dict(Counter(e.get("route", "?") for e in choices if e["stage"] == "ask")),
              "· decisions", dict(Counter(e.get("parent", "?") for e in choices if e["stage"] == "decide")))
    if len(events) != 24 or any(not e["answer"] for e in events):
        raise SystemExit("Incomplete comparison. Inspect the trial inventory for missing answers.")


if __name__ == "__main__":
    main()
