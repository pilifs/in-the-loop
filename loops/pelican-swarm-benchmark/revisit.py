"""Revisit just the author's response under eight prepared handoffs. Only run spends quota."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from random import Random
import subprocess
import time

from workshop import locked, compare, note, private
from itl_inference import decode, encode, pin, require
from press_history import _checked
from production import compact, NOTE, parse
import providers

# The ordering, sample rule and three factors are fixed before asking for replies.
FACTORS = ("reason", "alternative", "research")
CELLS = list(product([False, True], repeat=3))


def select(events, per_arm):
    groups = defaultdict(list)
    for e in events.values():
        if e["stage"] == "response" and e["ok"] and e["attempt"] == 1:
            groups[e["model"], e["route"]].append(e["id"])
    require(groups and all(len(ids) >= per_arm for ids in groups.values()), "insufficient eligible authors")
    return [k for key in sorted(groups) for k in sorted(groups[key])[:per_arm]]


def variant(prefix, pitch, recommendation, reason, alternative, extract, flags):
    why, other, research = flags
    review = {"choice": recommendation}
    if why:
        review["reason"] = reason
    if other:
        review["alternatives"] = alternative
    if research:
        prefix += "\nResearch (optional): " + compact([extract])
    return (prefix + "\nInputs in order: " + compact([pitch, review if why or other else recommendation])
            + "\n" + NOTE)


def design(directory, manifest_pin, per_arm):
    h, run, manifest, events = locked(directory)
    require(manifest_pin == run["manifest_sha256"] and run.get("workshop") and run["research"]
            and run["profile"] == "mixed", "need pinned mixed workshop with research")
    extracts = {x["sha256"]: dict(note=x["note"], rows=x["rows"])
                for x in decode(_checked(directory / "evidence.json", manifest["evidence_sha256"]))}
    cases = select(events, per_arm)
    requests = {}
    originals = {}
    for key in cases:
        e = events[key]
        require((e["cli"], e["model"]) in (providers.HAIKU, providers.LUNA), "unexpected worker")
        pitch_id, peer_id = e["parents"]
        pitch, peer = events[pitch_id], events[peer_id]
        first, edit = note(directory, pitch), note(directory, peer)
        extract, = pitch["evidence"]
        old = _checked(directory / "calls" / (key + ".in"), e["input_sha256"])
        f = h["prompt/" + key]["facts"]
        prefix = old[:f["task_offset"]+f["task_bytes"]].decode()
        control = (e["route"] == "with reason", False, False)
        originals[key] = dict(case=key, model=e["model"], fresh=False, cell="historical",
                              **compare(first, edit, note(directory, e)))
        for flags in CELLS:
            prompt = variant(prefix, first, edit, peer["reason"], peer["alternatives"], extracts[extract], flags)
            if flags == control:
                require(prompt.encode() == old, "control is not byte-identical")
            mask = "".join(str(int(b)) for b in flags)
            meta = dict(case=key, cli=e["cli"], model=e["model"], cell=mask, control=flags == control,
                        prepared=pin(prompt.encode()), **dict(zip(FACTORS, flags)))
            requests[key + "-" + mask] = meta, prompt, first, edit
    order = list(requests)
    Random(71).shuffle(order)
    return h, originals, {k: requests[k] for k in order}


def execute(output, requests, workers, manifest, per_arm):
    require(not output.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "keep the private trial outside the repository")
    output.mkdir(mode=0o700)
    versions = {cli: subprocess.check_output([cli, "--version"], text=True, timeout=10, cwd=output).strip()
                for cli in ("codex", "claude")}
    header = dict(schema="response-replay/v1", manifest=manifest, per_arm=per_arm, workers=workers,
                  plan=[meta for meta, *_ in requests.values()], versions=versions,
                  source=pin(Path(__file__).read_bytes()), adapter=pin(Path(providers.__file__).read_bytes()))
    private(output / "contract.json", encode(header))

    def ask(key):
        meta, prompt, _, _ = requests[key]
        private(output / (key + ".in"), prompt.encode())
        start, tick = time.time(), time.monotonic()
        response = providers.invoke(meta["cli"], meta["model"], prompt, 60)
        duration = time.monotonic()-tick
        raw = response.text.encode()
        private(output / (key + ".out"), raw)
        return dict(id=key, started=start, seconds=duration, error=response.error, usage=response.usage,
                    reply=pin(raw), reported=response.reported)

    with (output / "events.jsonl").open("xb") as stream, ThreadPoolExecutor(workers) as pool:
        keys = list(requests)
        for i in range(0, len(keys), workers):
            wave = list(pool.map(ask, keys[i:i+workers]))
            for result in wave:
                stream.write(encode(result) + b"\n")
            stream.flush()
            print(i+len(wave), "attempts", flush=True)
            if any(row["error"] in providers.STOP_ERRORS for row in wave):
                break
    lock = {name: pin((output / name).read_bytes()) for name in ("contract.json", "events.jsonl")}
    private(output / "lock.json", encode(lock))
    return pin(encode(lock))


def verify(output, lock_pin, h, originals, requests, manifest, per_arm):
    lock = decode(_checked(output / "lock.json", lock_pin))
    header = decode(_checked(output / "contract.json", lock["contract.json"]))
    require(header["schema"] == "response-replay/v1" and header["manifest"] == manifest
            and header["per_arm"] == per_arm and header["plan"] == [meta for meta,*_ in requests.values()],
            "different response plan")
    rows = _checked(output / "events.jsonl", lock["events.jsonl"]).splitlines()
    require(len(rows) <= len(requests), "extra responses")
    h.add("trial", "plan", "response-replay/v1", facts=dict(pin=lock_pin, manifest=manifest, cases=len(originals)))
    for key, facts in originals.items():
        h.add("original/" + key, "reading", "workshop/trigrams-v1", mode="derived", facts=facts,
              links=[("uses", "call/"+key, "historical response")])
    for i, (key, (meta, prompt, first, edit)) in enumerate(requests.items()):
        case = meta["case"]
        facts = dict(meta, fresh=True, capture="prepared")
        pitch_span, peer_span = h["prompt/"+case]["facts"]["spans"]
        pitch = pitch_span["id"].split("/")[1]
        peer = peer_span["id"].split("/")[1]
        links = [("uses", "trial", "interleaved plan"), ("uses", "assignment", "same assignment"),
                 ("references", "prompt/"+case, "header and task only, handoff rebuilt"),
                 ("references", "original/"+case, "outcome withheld")]
        if meta["research"]:
            links.append(("from", h["prompt/"+pitch]["facts"]["spans"][0]["id"], "optional research"))
        links.extend([("from", pitch_span["id"], "pitch"),
                      ("from", "field/"+peer+"/choice", "peer recommendation")])
        if meta["reason"]:
            links.append(("from", "field/"+peer+"/reason", "peer reason"))
        if meta["alternative"]:
            links.append(("from", "call/"+peer, "peer alternative, first 700 characters"))
        gaps = dict(request="client boundary only")
        if i >= len(rows):
            gaps.update(label="not attempted", repeats="not attempted")
            facts["capture"] = "unavailable"
        else:
            row = decode(rows[i])
            require(row["id"] == key and _checked(output / (key+".in"), meta["prepared"]) == prompt.encode(),
                    "changed trial input")
            answer = _checked(output / (key+".out"), row["reply"])
            facts.update(row)
            try:
                if row["error"]:
                    raise ValueError()
                facts.update(compare(first, edit, parse(answer.decode(), "note")[1]))
            except (ValueError, RecursionError):
                gaps.update(label=row["error"] or "invalid response", repeats="no parsed choice")
        h.add("fresh/"+key, "reading", "response-replay/v1#"+lock_pin, facts=facts, gaps=gaps,
              links=links, mode="external" if i < len(rows) else "gap")
    return len(rows)


def summary(h):
    # Match within one author and the two remaining fixed settings.
    counts = {}
    for field in FACTORS:
        by = ["case"] + [k for k in FACTORS if k != field]
        counts[field] = {}
        for measure in ("label", "repeats"):
            pairs = h.pairs(kind="reading", by=by, arm=field, left=False, right=True, measure=measure,
                            where={"fresh": True})
            counts[field][measure] = {k: len(pairs[k]) for k in ("same", "changed", "unresolved", "unknown")}
    rows = [r["facts"] for r in h.rows() if r["kind"] == "reading"]
    originals = {f["case"]: f for f in rows if f["cell"] == "historical"}
    controls = [r for r in rows if r.get("control")]
    for measure in ("label", "repeats"):
        status = Counter()
        for row in controls:
            before, after = originals[row["case"]][measure], row.get(measure)
            status["unknown" if before is None or after is None else "same" if before == after else "changed"] += 1
        counts["repeat/"+measure] = status
    return counts


def viewer(directory, trial, ledger, output):
    """Build a private matrix from the same verified source bytes and masked settings."""
    import replay
    source = ledger["submission"]["facts"]["manifest_sha256"]
    manifest = decode(_checked(directory / "submission/manifest.json", source))
    digest = manifest["events_sha256"]
    raw = _checked(directory / "events.jsonl", digest)
    events = {row["id"]: (i, row) for i, row in enumerate(map(decode, raw.splitlines()), 1)}
    cards = {}
    for item in ledger.rows():
        if item["kind"] != "reading" or not item["facts"]["fresh"]:
            continue
        row = item["facts"]
        key = row["case"]
        if key not in cards:
            line, e = events[key]
            prior, pitch = events[e["parents"][0]]
            _, peer = events[e["parents"][1]]
            cards[key] = dict(seat=e["agent"], model=e["model"], page=e["spread"],
                              pitch=note(directory, pitch), review=note(directory, peer),
                              reason=peer["reason"], other=peer["alternatives"], cells={},
                              link=f"inspect.html#v1.{digest}.0.0.0.0.0.0.{line}.{prior}")
        card = cards[key]
        if row["control"]:
            card["control"] = row["cell"]
        answer = item["gaps"].get("label")
        if answer is None:
            raw = _checked(trial / (key + "-" + row["cell"] + ".out"), row["reply"])
            answer = parse(raw.decode(), "note")[1]
        card["cells"][row["cell"]] = dict(label=row.get("label"), repeats=row.get("repeats"),
                                           choice=answer, reply=row.get("reply"), input=row["prepared"])
    siblings = [name for name in ("inspect.html", "serial.html", "lookups.html", "press/viewer.html")
                if (output.parent / name).is_file()]
    data = dict(cards=list(cards.values()), head=ledger.revision, siblings=siblings,
                seats=len(manifest["contributors"]), calls=manifest["calls"])
    private(output, replay.viewer(data, template="revisit.html").encode())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run", "check"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--trial", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--browse", type=Path, help="write a new private offline comparison page")
    parser.add_argument("--history", type=Path)
    parser.add_argument("--per-arm", type=int, default=6)
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()
    if not 1 <= args.workers <= 32 or args.per_arm <= 0:
        parser.error("use 1–32 clients and positive cases per arm")
    if args.action == "plan" and (args.history or args.browse):
        parser.error("choose check or run to export a completed comparison")
    if (args.action != "plan" and not args.trial) or (args.action == "check" and not args.pin):
        parser.error("supply --trial and, on check, --pin")
    h, originals, requests = design(args.directory, args.manifest, args.per_arm)
    print(len(originals), "cases,", len(requests), "scheduled calls")
    if args.action == "plan":
        return
    if args.action == "run":
        args.pin = execute(args.trial, requests, args.workers, args.manifest, args.per_arm)
        print("Trial", args.pin)
    n = verify(args.trial, args.pin, h, originals, requests, args.manifest, args.per_arm)
    if args.browse:
        viewer(args.directory, args.trial, h, args.browse)
    if args.history:
        private(args.history, h.export())
    print(encode(dict(attempts=n, revision=h.revision, results=summary(h))).decode())
    if n != len(requests):
        raise SystemExit("Incomplete production. Unattempted cells remain gaps.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, IndexError, RecursionError):
        raise SystemExit("Unable to verify the trial, its paths or its locked sources.") from None
