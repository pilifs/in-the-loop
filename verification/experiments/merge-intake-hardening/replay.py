"""Present a historical window of actual closed PRs to the ordinary merge collector.

The tape clock drives the update cursor. Response timestamps, PR updates, parents
and patch comparisons retain their capture values. The separate GitHub merge
search is first opened by the collector's reconcile command.
"""
import argparse
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from merge_provider import GitHub, digest, instant, next_page, save, utc
import merge_discovery as discovery
import project_pr


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def listing(items, headers, page):
    rows = [{"number": item["number"], "repository": item["base"]["repo"]["id"],
             "updated": item["updated_at"], "closed": item["closed_at"], "merged": item["merged_at"]}
            for item in items]
    return {"rows": rows, "next": next_page(headers, page)}


def closed_window(provider, repo, start, end):
    rows = []
    pages = []
    seen = set()
    page = 1
    while True:
        api = f"/repositories/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page=100&page={page}"
        data = provider.read(api, api, lambda items, headers: listing(items, headers, page))
        pages.append(provider.refs[-1])
        if len(data["rows"]) > 100 or (data["next"] is not None and len(data["rows"]) != 100):
            raise ValueError("incomplete closed-PR page")
        for row in data["rows"]:
            if row["repository"] != repo or row["number"] in seen:
                raise ValueError("foreign or repeated closed PR")
            seen.add(row["number"])
            closed = utc(instant(row["merged"] or row["closed"]))
            if start <= closed < end:
                rows.append(row)
        if data["next"] is None:
            # A full page without a Link header needs a terminal read.
            if len(data["rows"]) < 100:
                break
        elif data["next"] != page + 1:
            raise ValueError("closed-PR pagination did not advance")
        page += 1
    return rows, pages


def poll_tape(provider, repo, rows, pages, start, through):
    visible = [r for r in rows if (r["merged"] or r["closed"]) < through]
    visible.sort(key=lambda r: (r["updated"], r["number"]), reverse=True)
    page_size = 50  # ordinary poll default
    provider.refs.clear()
    provider.repo(repo["id"])
    projected = {}
    for offset in range(0, len(visible) + 1, page_size):
        batch = visible[offset:offset + page_size]
        page = 1 + offset // page_size
        api = f"/repositories/{repo['id']}/pulls?state=closed&sort=updated&direction=desc&per_page={page_size}&page={page}"
        projected[api] = {
            "at": max(ref["at"] for ref in pages), "endpoint": api, "sourcePages": pages,
            "data": {"rows": [{k: row[k] for k in ("number", "repository", "updated", "merged")} for row in batch],
                     "next": page + 1 if offset + page_size < len(visible) else None}}
        wanted = [row["number"] for row in batch if row["merged"]]
        for pos in range(0, len(wanted), 25):
            details = provider.details(repo, wanted[pos:pos + 25])
            for pr in details["rows"]:
                if pr and pr["merged"]:
                    try:
                        provider.resolved({**repo, "name": details["name"]}, pr)
                    except project_pr.Problem:
                        # Retain the reads for the ordinary resolver to return its own pin blocker.
                        pass
    return {"schema": provider.tape["schema"], "startedAt": through,
            "historicalWindow": {"start": start, "endExclusive": through,
                                 "sourceClock": "merged_at on merges, closed_at on other closures",
                                 "capturedAt": provider.tape["startedAt"]},
            "reads": {**{ref["key"]: provider.tape["reads"][ref["key"]] for ref in provider.refs}, **projected}}


def prepare(name, window, source_dir, offline):
    raw = source_dir / f"{name}-upstream.json"
    if raw.exists():
        provider = GitHub(replay=raw)
        if not offline:
            # An interrupted capture keeps each completed HTTP read and its original clock.
            provider.replay = False
            provider.record = raw
    else:
        provider = GitHub(replay=raw) if offline else GitHub(record=raw)
    repo = provider.repo(window["repository"])
    rows, pages = closed_window(provider, repo["id"], window["start"], window["end"])
    times = sorted(r["merged"] for r in rows if r["merged"])
    if not times:
        raise ValueError("no first merge in the closed-PR listing at which to restart")
    split = utc(instant(times[0]) + timedelta(seconds=1))
    for label, end in (("first", split), ("full", window["end"])):
        tape = poll_tape(provider, repo, rows, pages, window["start"], end)
        dest = source_dir / f"{name}-{label}.json"
        if offline or dest.exists():
            if read(dest) != tape:
                raise ValueError(f"poll tape differs from its upstream reads: {dest}")
        else:
            save(dest, tape)
    return {"repository": repo, "start": window["start"], "split": split, "end": window["end"],
            "closedPages": len(pages), "closureCount": len(rows), "upstreamSha256": sha(raw)}


def command(state, *args):
    call = [sys.executable, str(ROOT / "llm-dlc/tools/merge_discovery.py"), "--state", str(state), *map(str, args)]
    proc = subprocess.run(call, capture_output=True, text=True)
    if proc.returncode:
        raise ValueError(f"collector {args[0]} exited {proc.returncode}: {proc.stderr or proc.stdout}")
    return json.loads(proc.stdout)


def history(state, ident):
    journal = discovery.Journal(state / "events.sqlite")
    try:
        return journal.events(ident)
    finally:
        journal.close()


def collect(name, window, state, *, offline):
    """Launch a new collector process for each poll on the same persisted journal."""
    sources = HERE / "sources"
    enrolled = sources / f"{name}-enrollment.json"
    provider = GitHub(replay=enrolled)
    ident = provider.repo(window["repository"])["id"]
    events = history(state, ident) if (state / "events.sqlite").exists() else []
    if not events:
        command(state, "enroll", window["repository"], "--mode", "execution", "--start", window["start"],
                "--overlap", 300, "--replay", enrolled)
    elif discovery.enrollment(events)["source"] != provider.refs[-1]:
        raise ValueError("the replay state belongs to another enrollment")
    passage = []
    for label, tape, since in (("first", "first", []), ("restart", "full", []), ("repeat", "full", ["--since", window["start"]])):
        receipt = command(state, "poll", ident, "--replay", sources / f"{name}-{tape}.json", *since)
        recorded = history(state, ident)
        passage.append({"pass": label, "read": receipt["id"], "sinceInclusive": receipt["since"],
                        "cursor": receipt["watermark"], "closedRows": receipt["closedRows"],
                        "observations": receipt["observations"],
                        "newObservationEvents": sum(e["kind"] == "MergeObserved" and e["read"] == receipt["cause"]
                                                    for e in recorded)})
    bounds = ["--start", window["start"], "--end", window["end"]]
    census = sources / f"{name}-inventory.json"
    reconciled = command(state, "reconcile", ident, *bounds, "--replay" if offline or census.exists() else "--record", census)
    target = HERE / name
    if offline or (target / "manifest.json").exists():
        original = read(target / "journal.json")["operations"]
        action, = (e for e in original if e["kind"] == "MergeOperatorAction")
        journal = discovery.Journal(state / "events.sqlite", writable=True)
        try:
            resumed = discovery.operator(journal, ident, action["action"], action["at"], action["reason"])
        finally:
            journal.close()
        if resumed != action:
            raise ValueError("the operator action did not follow the reproduced poll and reconciliation receipts")
        commit = read(target / "manifest.json")["revision"]
        at = read(target / "roster.json")["asOf"]
        output = state / "snapshots" / name if offline else target
    else:
        command(state, "resume", ident, "--reason", "Admit the reconciled historical window in this isolated enrollment.")
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        at = utc()
        output = target
    # Trace attachment can rewrite a commit. Export with the installed revision and
    # require every implementation digest and every output to match the original.
    installed = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() if offline else commit
    snapshot = command(state, "export", ident, *bounds, "--as-of", at, "--out", output, "--revision", installed)
    if offline:
        reproduced = {k: v for k, v in snapshot.items() if k != "snapshotDigest"}
        reproduced["revision"] = commit
        snapshot = {**reproduced, "snapshotDigest": digest(reproduced)}
    result = {"repositoryId": ident, "enrollment": snapshot["enrollment"], "passes": passage,
              "reconciliation": reconciled["id"], "independent": reconciled["independent"],
              "snapshotDigest": snapshot["snapshotDigest"], "productRevision": commit}
    route = HERE / f"{name}-passes.json"
    if offline:
        if result != read(route) or snapshot != read(target / "manifest.json"):
            raise ValueError("the retained upstream evidence did not reproduce the original passes and snapshot")
        return {**result, "replayedAtRevision": installed}
    else:
        save(route, result)
    return result


if __name__ == "__main__":
    windows = read(HERE / "windows.json")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("window", choices=windows)
    parser.add_argument("--collect", type=Path, metavar="STATE", help="run the three polls, reconciliation and export")
    parser.add_argument("--offline", action="store_true", help="verify both poll tapes and reproduce the snapshot in fresh state")
    args = parser.parse_args()
    if args.offline and args.collect:
        parser.error("offline verification creates its own fresh state")
    if args.collect:
        result = collect(args.window, windows[args.window], args.collect, offline=False)
    else:
        result = prepare(args.window, windows[args.window], HERE / "sources", args.offline)
        if args.offline:
            with tempfile.TemporaryDirectory(prefix="intake-replay-") as fresh:
                result = collect(args.window, windows[args.window], Path(fresh), offline=True)
    print(json.dumps(result, indent=2))
