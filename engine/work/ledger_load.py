"""Load a copy of the writer's ledger into an ITL journal and compare the two.

    python3 engine/work/ledger_load.py engine/target/release/itl .git/itl-writer-v1/events.sqlite

Reads the ledger once, to copy it. Everything else happens in a throwaway
folder. Prints counts and differences, never the content of an event. The
ledger keeps no history of claims, so each delivery is claimed as often as it
was tried and then left in its final state. The journal's own times are new.
"""
from collections import Counter, defaultdict
from itertools import islice
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "python"), str(Path(__file__).resolve().parents[2] / "llm-dlc/tools")]
from itl_work import Work, answer, claim, cover, issue, record, retry, settle  # noqa: E402
from writer_ledger import Ledger, encoded  # noqa: E402

LATEST = {"ViewPublished", "InterventionWindow", "TracePublished", "TraceWithdrawn", "MainAdvanced",
          "DevelopCheckpointPublished", "AgentLegStarted", "AgentLegEnded", "QueueModeChanged"}
BATCH, BYTES = 200, 4 << 20


def copy(source, target):
    """Take the database and its log as one consistent pair, without opening them."""
    files = [source, source.with_name(source.name + "-wal")]
    state = lambda: [(f.stat().st_ino, f.stat().st_size, f.stat().st_mtime_ns) for f in files if f.exists()]  # noqa: E731
    for _ in range(20):
        before = state()
        for file in files:
            shutil.copyfile(file, target / file.name) if file.exists() else (target / file.name).unlink(missing_ok=True)
        if state() == before:
            return target / source.name
        time.sleep(0.5)
    sys.exit("the ledger changed during every copy")


def keys(event):
    """The names the ledger's own lookups use."""
    payload = event.get("payload") if isinstance(event.get("payload"), dict) else {}
    first = lambda *values: next((v for v in values if v is not None), None)  # noqa: E731
    found = {"run": first(event.get("run"), payload.get("run")),
             "commit": first(event.get("after"), event.get("revision"), payload.get("target")),
             "command": event.get("command"), "brief": payload.get("brief")}
    return {name: value for name, value in found.items() if isinstance(value, str) and value}


def plan(ledger):
    """Yield the changes for each event, in the ledger's order."""
    read = ledger.db.execute
    commands = {row["id"]: ledger.command(row["id"]) for row in read("SELECT id FROM commands")}
    selected = {row["command"] for row in read("SELECT command FROM selections")}
    deliveries = defaultdict(list)
    for row in read("SELECT * FROM deliveries ORDER BY rowid"):
        deliveries[row["event"]].append(row)
    # Only the next command for this item reveals whether its predecessor
    # advanced the selection. Several unselected commands may share a generation.
    later, following = {}, {}
    rows = [(row["id"], json.loads(row["payload"])) for row in read("SELECT id,payload FROM events ORDER BY seq")]
    issued = {}
    for id, event in rows:
        name = event.get("command")
        if name in commands and event["kind"] == commands[name]["kind"] and event.get("payload") == commands[name]["payload"] and name not in issued:
            issued[name] = id
    for name in reversed(list(issued)):
        command = commands[name]
        following[name] = later.get(command["aggregate"], 0)
        later[command["aggregate"]] = command["generation"]
    for id, event in rows:
        name = event.get("command")
        consumers = [row["consumer"] for row in deliveries[id]]
        if issued.get(name) == id:
            command = commands[name]
            key, select = name, name in selected or following[name] > command["generation"]
            changes = [issue(key, command["kind"], command["aggregate"], command["payload"], keys={**keys(event), "event": id},
                             consumers=consumers, expect=command["generation"] - 1, select=select)]
            if command["state"] != "recorded" or command["answer"] is not None:
                changes.append(answer(key, command["state"], command["answer"]))
        else:
            key = id
            # A commit's receipt names no aggregate. It is about its line.
            item = event.get("aggregate") or "line/" + event["line"]
            changes = [record(key, event["kind"], item, event, keys=keys(event), consumers=consumers,
                              latest=event["kind"] in LATEST, generation=event.get("generation"))]
        yield id, key, changes, deliveries[id]


def load(ledger, work):
    names, batch, size, number = {}, [], 0, 0

    def send():
        nonlocal batch, size, number
        if batch:
            work.apply(*batch, id=f"load-{number}")
            batch, size, number = [], 0, number + 1

    def add(*changes):
        nonlocal size
        weight = len(encoded(changes))
        if len(batch) + len(changes) > BATCH or size + weight > BYTES:
            send()
        batch.extend(changes)
        size += weight
        return f"load-{number}"

    for id, key, changes, deliveries in plan(ledger):
        names[id] = key
        add(*changes)
        for row in deliveries:
            detail = json.loads(row["detail"]) if row["detail"] else None
            for attempt in range(row["tries"]):
                # A long retry history can span requests. Settle under the ID
                # of the request that actually took this claim.
                claimed = add(claim(row["consumer"], 86400, event=key))
                last = attempt + 1 == row["tries"]
                if last and row["state"] in ("leased", "pending"):
                    if row["state"] == "pending":
                        add(retry(row["consumer"], key, leased=True, detail=detail))
                    break
                add(settle(row["consumer"], key, claimed, row["state"] if last else "retry", detail))
            if row["state"] == "done" and not row["tries"]:
                add(cover(row["consumer"], key, detail))
    send()
    return names


def compare(ledger, work, names):
    wrong, checked = Counter(), Counter()

    def same(what, expected, actual):
        checked[what] += 1
        wrong[what] += encoded(expected) != encoded(actual)

    read = ledger.db.execute
    commands = {row["id"]: ledger.command(row["id"]) for row in read("SELECT id FROM commands")}
    chosen = {row["command"] for row in read("SELECT command FROM selections")}
    deliveries = defaultdict(list)
    for row in read("SELECT * FROM deliveries ORDER BY consumer"):
        deliveries[row["event"]].append([row["consumer"], row["state"], row["tries"], json.loads(row["detail"]) if row["detail"] else None])
    shown = {event["event"]["id"]: event for event in work.events()}
    order = []
    samples = {name: Counter() for name in ("run", "commit", "command")}
    for id, payload in read("SELECT id,payload FROM events ORDER BY seq"):
        order.append(names[id])
        document = json.loads(payload)
        for name, value in keys(document).items():
            if name in samples:
                samples[name][value] += 1
        found = shown[names[id]]
        if command := found.get("command"):
            kept = commands[names[id]]
            same("command", [kept[k] for k in ("state", "generation", "answer", "payload")] + [names[id] in chosen],
                 [command["state"], command["generation"], command["answer"], found["event"]["data"], command["selected"]])
        else:
            same("event", document, found["event"]["data"])
        same("deliveries", deliveries[id], [[c["consumer"], c["state"], c["try"], c["detail"]] for c in found["consumers"]])
    same("order of events", order, list(shown))
    same("commands", len(commands), sum("command" in event for event in shown.values()))
    items = {item["item"]: item for item in work.items()}
    for item, view in ledger.views_snapshot().items():
        same("latest view", names[view["payload"]["id"]], items[item]["latest"]["event"]["id"])
    for row in read("SELECT * FROM selections"):
        item = items[row["aggregate"]]
        same("selection", [row["generation"], row["command"]], [item["generation"], item["command"]["event"]["id"]])
    fields = ("outstanding", "observedThrough", "nextOutstanding", "settledThrough")
    progress = {row["consumer"]: row for row in work.status()["consumers"]}
    for row in ledger.consumer_progress():
        same("progress", [row[fields[0]], *(names.get(row[f]) for f in fields[1:])], [progress[row["consumer"]][f] for f in fields])
    # Check each of the earliest and most frequent keys once.
    for name, values in samples.items():
        for value in dict(values.most_common(60) + list(islice(values.items(), 60))):
            expected = [names[event["id"]] for event in ledger.lookup(**{name: value})]
            same(f"lookup by {name}", expected, [event["event"]["id"] for event in work.events(**{name: value})])
    return {what: {"checked": n, "different": wrong[what]} for what, n in checked.items()}


def main():
    program, source = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        os.environ["XDG_STATE_HOME"] = str(base / "state")
        (base / "repository/.git").mkdir(parents=True)
        itl = lambda *args: json.loads(subprocess.run([program, "work", *args], cwd=base / "repository", check=True, stdout=subprocess.PIPE).stdout)  # noqa: E731
        journal = Path(itl("init")["path"])
        with Ledger(copy(source, base)) as ledger:
            work, begin = Work(base / "repository", program=str(program)), time.perf_counter()
            names = load(ledger, work)
            loaded = time.perf_counter() - begin
            result = compare(ledger, work, names)
            total = ledger.db.execute("SELECT count(*), sum(length(payload)) FROM events").fetchone()
        size = sum(f.stat().st_size for f in journal.rglob("*") if f.is_file())
        print(json.dumps({"events": total[0], "eventBytes": total[1], "loadSeconds": round(loaded, 1), "journalBytes": size,
                          "ledgerBytes": source.stat().st_size, "audit": itl("audit"), "compared": result}, indent=1))
    sys.exit(any(row["different"] for row in result.values()))


if __name__ == "__main__":
    main()
