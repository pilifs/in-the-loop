"""Inspect press metadata, or explicitly verify a frozen production's private handoffs."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_inference import Ledger, decode, name, pin, require


def _attempt(h, event, source, links):
    # Never copy creative payloads, explanations, provider diagnostics or raw events.
    facts = {k: event[k] for k in ("agent", "role", "cli", "model", "effort", "reported_models",
             "started", "seconds", "ok", "run", "attempt", "input_sha256", "output_sha256",
             "stage", "route", "form", "spread", "task_sha256") if k in event}
    if "choice_view" in event:
        view = event["choice_view"]
        require(view in ("title","title-prefix","prefix","complete","unavailable") and
                (view == "unavailable") == (not event["ok"]), "invalid choice preview")
        facts["choice_view"] = view
    usage = event.get("usage") or {}
    facts.update({k: usage[k] for k in ("input", "output", "cached", "written", "reasoning", "usd")
                  if type(usage.get(k)) in (float, int)})
    facts["capture"] = "prepared" if event.get("input_sha256") else "unavailable"
    gaps = dict(request="client boundary only")
    if "usd" not in facts:
        gaps["usd"] = "unreported"
    h.add("call/" + event["id"], "attempt", source, facts=facts, links=links, gaps=gaps)


def read_events(lines):
    """Read one production. Keep gaps at the point of use, even on late delivery."""
    h = Ledger()
    known, missing, queries = set(), set(), set()
    run = None
    for line, raw in enumerate(lines, 1):
        event = decode(raw)
        source = f"events.jsonl:{line}#{pin(raw)}"
        run = run or event["run"]
        require(name(run) and event["run"] == run, "expected one press run")
        key = event["id"]
        require(name(key) and key not in known, "ambiguous press attempt")
        attempt = event["attempt"]
        parents = event["parents"]
        require(type(attempt) is int and attempt > 0 and isinstance(parents, list)
                and (attempt == 1 or parents) and all(map(name, parents)), "invalid press parents")
        reported = event.get("links")
        if reported is not None:
            require([x["id"] for x in reported] == parents, "handoff order differs from parents")
        links = []
        for digest in event["evidence"]:
            require(re.fullmatch("[a-f0-9]{64}", digest), "invalid research hash")
            if digest not in queries:
                h.add("query/" + digest, "extract", source, facts=dict(sha256=digest),
                      gaps=dict(contents="query digest only"))
                queries.add(digest)
            links.append(("selected", "query/" + digest, "research listed for prompt"))
        if key in missing:
            links.append(("references", "missing/" + key, "later arrival"))
        for i, parent in enumerate(parents):
            if parent not in known and parent not in missing:
                h.add("missing/" + parent, "missing", source, mode="gap",
                      gaps=dict(attempt="no preceding event"))
                missing.add(parent)
            ref = ("call/" if parent in known else "missing/") + parent
            if attempt > 1 and i == len(parents)-1:
                links.append(("retry", ref, "previous failure, no reply forwarded"))
            else:
                basis = "ordered contribution, selected fields unknown"
                if reported and reported[i]["field"] in ("choice", "reason", "review", "book"):
                    basis = "reported " + reported[i]["field"] + " field, input file unchecked"
                links.append(("selected", ref, basis))
        _attempt(h, event, source, links)
        known.add(key)
    require(known, "empty press log")
    return h


def _checked(path, expected):
    require(path.is_file() and not path.is_symlink(), "expected a regular production file")
    data = path.read_bytes()
    require(pin(data) == expected, "production file hash mismatch")
    return data


def _handoffs(event, previous, *, extra_fields=()):
    """A retry references the failed attempt. Its output never enters an input array."""
    links = event["links"]
    require([x["id"] for x in links] == event["parents"], "handoff order differs from parents")
    attempt = event["attempt"]
    require(type(attempt) is int and 1 <= attempt <= 3, "invalid attempt number")
    retries = []
    if attempt > 1:
        require(links and links[-1]["field"] == "retry", "missing retry link")
        prior = links[-1]["id"]
        failed = previous.get(prior)
        require(failed and not failed["ok"] and failed["attempt"] + 1 == attempt and
                all(failed[k] == event[k] for k in ("agent", "form", "stage", "route", "task_sha256", "evidence")) and
                (failed["links"] if attempt == 2 else failed["links"][:-1]) == links[:-1],
                "unexpected retry predecessor")
        retries.append(("retry", "call/" + prior, "failed attempt, no forwarded answer"))
        links = links[:-1]
    require(all(x["field"] in ("choice", "reason", "review", "book", *extra_fields) for x in links),
            "unexpected handoff field")
    if type(event["form"]) is int:
        require(len(links) == event["form"] and all(x["field"] == "book" for x in links),
                "candidate count differs from selection")
    return ["field/" + x["id"] + "/" + x["field"] for x in links], retries


def _prompt(h, event, card, start, values, inputs, raw, *, assignment="assignment"):
    """Verify the entire suffix. Matching a phrase somewhere in the task would be ambiguous."""
    import production

    prefix = production.RULES.encode() + card + f"\nIndependent start {start}. Your part: ".encode()
    suffix = bytearray()
    spans = []
    queries = ["query/" + digest for digest in event["evidence"]]
    for label, keys in ((b"\nResearch (optional): [", queries), (b"\nInputs in order: [", inputs)):
        if not keys:
            continue
        suffix.extend(label)
        for i, key in enumerate(keys):
            require(key in values, "unknown source or field")
            if i:
                suffix.extend(b",")
            data = values[key]
            spans.append(dict(id=key, offset=len(suffix), bytes=len(data), sha256=pin(data)))
            suffix.extend(data)
        suffix.extend(b"]")
    form = event["form"]
    rule = production.response_rule(form)
    suffix.extend(("\n" + rule + ("\n" + production.RETRY) * (event["attempt"] - 1)).encode())
    stop = len(raw) - len(suffix)
    require(stop >= len(prefix) and raw.startswith(prefix) and raw.endswith(suffix) and
            pin(raw[len(prefix):stop]) == event["task_sha256"], "prepared prompt differs from handoffs")
    links = [("uses", assignment, "exact bytes after studio rules")]
    for item in spans:
        item["offset"] += stop
        links.append(("from", item["id"], "checked JSON at byte " + str(item["offset"])))
    if event["stage"] == "revise":
        links.append(("uses", "field/" + event["links"][1]["id"] + "/choice",
                      "selection controls which draft, number not forwarded"))
    sha = event["input_sha256"]
    return h.add("prompt/" + event["id"], "prompt", f'calls/{event["id"]}.in#{sha}', mode="derived",
                 facts=dict(sha256=sha, bytes=len(raw), spans=spans, capture="prepared",
                            task_sha256=event["task_sha256"], task_offset=len(prefix), task_bytes=stop-len(prefix)),
                 links=links)


def _fields(h, event, output, values, *, combine=False):
    """Reapply the press projection to the actual answer, including its display limits."""
    import production

    key, form = event["id"], event["form"]
    obj, value = production.parse(output.decode(), form)
    reason = str(obj.get("reason", ""))[:700]
    choice, view = production.choice_preview(value, form)
    require(event.get("choice_view",view)==view, "choice preview differs")
    require(choice == event["choice"] and reason == event["reason"] and
            str(obj.get("alternatives", ""))[:700] == event["alternatives"], "answer fields differ")
    fields = {"reason": reason, "book" if form == "book" else "choice": value}
    if isinstance(form,str) and form!="book":
        fields["review"] = dict(choice=value, reason=reason)
    for field, projected in fields.items():
        data = production.compact(projected).encode()
        links = [("from", "call/" + key, "press JSON projection")]
        # The original press treated a review as one projection of the raw
        # call. A later adapter can track its two input fields independently.
        if combine and field == "review":
            links = [("from", f"field/{key}/{part}", part) for part in ("choice", "reason")]
        item = h.add(f"field/{key}/{field}", "field", f'calls/{key}.out#{event["output_sha256"]}',
                     mode="derived", facts=dict(field=field, sha256=pin(data), bytes=len(data)),
                     links=links)
        values[item] = data


def _check_pairs(contract, events):
    """Replay assignment from the roster and seed before comparing recorded routes."""
    import production

    workers = [production.Agent(**a) for a in contract["roster"] if a["role"] == "worker"]
    readers, full = production.pairings(workers, contract["seed"])
    stages = ("pitch", "peer", "response")
    completed = [e for e in events if e["ok"] and e["stage"] in stages]
    by_seat = {(e["stage"], e["agent"]): e for e in completed}
    require(len(completed) == len(by_seat) == len(stages) * len(workers), "incomplete workshop arms")
    for i, worker in enumerate(workers):
        pitch = by_seat["pitch", worker.name]
        peer = by_seat["peer", workers[readers[i]].name]
        response = by_seat["response", worker.name]
        route, field = ("with reason", "review") if i in full else ("choice only", "choice")
        require(all(e["spread"] == i % 12 + 1 for e in (pitch, peer, response)) and
                response["route"] == route, "workshop assignment differs from seed")
        for event, expected in (
            (pitch, []), (peer, [(pitch, "choice")]), (response, [(pitch, "choice"), (peer, field)])
        ):
            actual = [link for link in event["links"] if link["field"] != "retry"]
            require(actual == [dict(id=e["id"], field=f) for e, f in expected],
                    "workshop handoffs differ from seed")


def _submission(h, directory, run, manifest, book, events, values):
    final = manifest["final_event"]
    links = []
    if run["workflow"] != "solo":
        revision = events[final]
        portfolio = run["workflow"] == "portfolio"
        selector = final if portfolio else revision["links"][1]["id"]
        selection = events[selector]
        require(type(selection["form"]) is int and selection["ok"], "expected a completed selection")
        choice = "field/" + selector + "/choice"
        pick = decode(values[choice])
        draft = selection["parents"][pick - 1]
        if portfolio:
            links.append(("uses", choice, "blind selection"))
            final = draft
        else:
            actual = [link for link in revision["links"] if link["field"] != "retry"]
            require(revision["stage"] == "revise" and selection["stage"] == "select" and
                    actual == [dict(id=draft, field="book"), dict(id=selector, field="reason")],
                    "revision differs from executive selection")
            saved = _checked(directory / "submission/draft.json", manifest["files"]["draft.json"])
            require(decode(saved) == decode(values["field/" + draft + "/book"]), "selected draft differs")
    chosen = "field/" + final + "/book"
    require(chosen in values and decode(values[chosen]) == book, "submission differs from chosen book")
    links.append(("from", chosen, "visible fields match submission"))
    h.add("submission", "book", "submission/book.json", mode="derived", links=links,
          facts=dict(sha256=manifest["files"]["book.json"], manifest_sha256=run["manifest_sha256"]))


def verified(directory: Path) -> Ledger:
    """Check a frozen run against its local locks. Keep hashes and locations instead of raw payloads."""
    import panel
    import production

    require(all(not (directory / child).is_symlink() for child in (
        "run.json", "contract.json", "events.jsonl", "evidence.json", "submission",
        "submission/manifest.json", "calls")), "unexpected production link")
    run, book = panel.locked(directory)
    manifest = decode(_checked(directory / "submission/manifest.json", run["manifest_sha256"]))
    contract = decode(_checked(directory / "contract.json", manifest["contract_sha256"]))
    evidence = decode(_checked(directory / "evidence.json", manifest["evidence_sha256"]))
    lines = _checked(directory / "events.jsonl", manifest["events_sha256"]).splitlines(keepends=True)
    require(len(lines) == manifest["calls"] <= contract["credits"], "attempt count differs")
    roster = {a["name"]: a for a in contract["roster"]}
    require(len(roster) == len(contract["roster"]) == contract["agents"] and
            all(run.get(k) == contract.get(k) for k in ("seed", "workshop")), "contract differs")
    card = _checked(directory / "assignment.md", contract["inputs"]["assignment"])
    h = Ledger()
    h.add("assignment", "assignment", "assignment.md#" + pin(card),
          facts=dict(sha256=pin(card), bytes=len(card), contract_sha256=manifest["contract_sha256"]))
    values = {}
    for i, row in enumerate(evidence):
        raw = json.dumps(row["rows"]).encode()
        require(pin(raw) == row["sha256"] and len(raw) == row["bytes"] and
                row["database"] == contract["inputs"]["database"], "invalid research result")
        data = production.compact(dict(note=row["note"], rows=row["rows"])).encode()
        key = h.add("query/" + row["sha256"], "extract", f'evidence.json[{i}]#{manifest["evidence_sha256"]}',
                    facts=dict(sha256=row["sha256"], bytes=row["bytes"], prepared_sha256=pin(data)),
                    gaps=dict(execution="retained rows only, database query not rerun"))
        values[key] = data
    previous = {}
    for i, line in enumerate(lines, 1):
        event = decode(line)
        key = event["id"]
        require(name(key) and re.fullmatch("[A-Za-z0-9_-]+", key) and key not in previous and
                event["run"] == run["id"], "unexpected attempt ID")
        agent = roster.get(event["agent"])
        require(agent and all(agent[k] == event[k] for k in ("role", "cli", "model")) and
                event["effort"] == contract["effort"], "attempt differs from roster")
        require(event["ok"] is (not event["error"]), "ambiguous attempt result")
        prompt = _checked(directory / "calls" / (key + ".in"), event["input_sha256"])
        output = _checked(directory / "calls" / (key + ".out"), event["output_sha256"])
        inputs, retries = _handoffs(event, previous)
        prepared = _prompt(h, event, card, contract["start"], values, inputs, prompt)
        _attempt(h, event, f"events.jsonl:{i}#{pin(line)}", [("uses", prepared, "client input"), *retries])
        if event["ok"]:
            _fields(h, event, output, values)
        previous[key] = event
    require({e["agent"] for e in previous.values() if e["ok"]} == set(roster), "incomplete roster")
    if contract.get("workshop"):
        _check_pairs(contract, previous.values())
    _submission(h, directory, run, manifest, book, previous, values)
    return h


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verified", action="store_true", help="check all private call files in a frozen run")
    parser.add_argument("events", type=Path, help="events.jsonl, or production directory with --verified")
    parser.add_argument("inventory", type=Path, help="new private output file")
    args = parser.parse_args()
    try:
        if args.verified:
            h = verified(args.events)
        else:
            with args.events.open("rb") as stream:
                h = read_events(stream)
        with open(args.inventory, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            h.write(stream)
        print(h.revision)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
        parser.error("could not verify or export the private production")
