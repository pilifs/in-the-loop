"""Inspect a private press events.jsonl without opening any prompts or answers."""
import argparse
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_inference import Ledger, decode, name, pin, require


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
                links.append(("selected", ref, "ordered contribution, selected fields unknown"))
        # Keep the private ledger useful for comparison without copying the
        # creative payload, explanations, provider diagnostics or full events.
        facts = {k:event[k] for k in ("agent", "role", "cli", "model", "effort", "reported_models",
                  "started", "seconds", "ok", "run", "attempt", "input_sha256", "output_sha256") if k in event}
        usage = event.get("usage") or {}
        facts.update({k:usage[k] for k in ("input", "output", "cached", "written", "reasoning", "usd")
                      if type(usage.get(k)) in (float, int)})
        facts["capture"] = "prepared" if event.get("input_sha256") else "unavailable"
        gaps = dict(request="client boundary only")
        if "usd" not in facts:
            gaps["usd"] = "unreported"
        h.add("call/" + key, "attempt", source, facts=facts, links=links, gaps=gaps)
        known.add(key)
    require(known, "empty press log")
    return h


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("inventory", type=Path, help="new private output file")
    args = parser.parse_args()
    with args.events.open("rb") as stream:
        h = read_events(stream)
    with open(args.inventory, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
        h.write(stream)
    print(h.revision)
