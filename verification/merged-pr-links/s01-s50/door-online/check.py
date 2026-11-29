#!/usr/bin/env python3
"""Hold what a case of the door-online run did to the forecast written before it ran (forecast.json, beside this).

The run (llm-dlc/loops/in-the-loop-door-online-follow-up.md) is the door's first use against repositories that are
not this machine. Its forecast was approved before any request left the machine; this script is how each case's
record is set beside it, decided before the record exists. It reads files on this machine alone: a receipt and its
bundle in the runner's readiness store, the copy of gate 2's stand-in, a released-input job's output. It asks no
repository anything.

    python3 check.py case1 [--receipt FILE]           the first resolution of S48's closure (its key from the forecast)
    python3 check.py case1again [--receipt FILE]      the second, under another key: what the pool answered
    python3 check.py case2 --released FILE            S16's released-input job's output (released-S16.json)
    python3 check.py readbacks DIR                    a consumer's step: its readbacks are the committed ones

Each prints a JSON report: what was seen beside what was forecast, and under `stops` each of the brief's stop rules
that holds ("stop and report, don't adjust"). Exit 0 when none holds, 1 when one does, 2 when the record is not there.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FORECAST = HERE / "forecast.json"
COPY = Path("~/.cache/in-the-loop/readiness-gates/s48-home-m2/repository").expanduser()      # gate 2's stand-in for Central
COMMITTED = HERE.parent / "maven-war"                                                           # the readbacks of S48's WARs
UNDER = "m2"                                                                                   # where the operation lays Maven's layout


def store() -> Path:
    sys.path.insert(0, str(ROOT / "jobs"))
    import pipeline     # the runner's own reading of its settings
    return Path(pipeline.load_config()["runner"]["readiness_dir"]).expanduser()


def sha1(path: Path) -> str | None:
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()
    except OSError:
        return None


def requests_of(row: dict) -> int:
    """HTTP requests behind one question the resolver asked a repository: a file and its .sha1 are two, a path the
    repository does not have is one, and one the pool answered is none. A refusal asked once more is counted twice."""
    return {"fetched": 2, "unverifiable": 2, "digest-mismatch": 2, "absent": 1, "reused": 0, "repository-unavailable": 2}.get(row.get("outcome"), 1)


def outside_rows(receipt: dict) -> list[dict]:
    """Every question put to a repository outside the machine, in the fetch run and before each round."""
    rows = list(((receipt.get("fetchRun") or {}).get("upstream") or {}).get("outside") or [])
    for entry in receipt.get("rounds") or []:
        rows += list((entry.get("upstream") or {}).get("outside") or [])
    return rows


def resolution(receipt: dict, part: dict, bundle: Path) -> dict:
    rows = outside_rows(receipt)
    pinned = [f for f in (receipt.get("fetchRun") or {}).get("fetched") or [] if f.get("phase") == "pinned"]
    pinned += [f for entry in receipt.get("rounds") or [] for f in entry.get("fetched") or [] if f.get("phase") == "pinned"]
    pinned_out = [f for f in pinned if urlsplit(str(f.get("source") or "")).scheme in ("http", "https") and not f.get("reused")]
    hosts = sorted({urlsplit(r["url"]).hostname for r in rows} | {urlsplit(f["source"]).hostname for f in pinned_out})
    requests = sum(requests_of(r) for r in rows) + len(pinned_out)
    central = [r for r in rows if r.get("outcome") == "fetched"]
    absent = [r for r in rows if r.get("outcome") == "absent"]
    prefix = next(u for u in part.get("repositories", ["https://repo.maven.apache.org/maven2/"]) if u.startswith("https://"))
    served = {r["url"][len(prefix):]: r for r in central if r["url"].startswith(prefix)}
    forecast_paths = set((part.get("fromCentral") or {}).get("paths") or [])
    # Each file Central served beside the copy's file of the same path: what the stand-in vouched for, now from Central.
    compared, differ, not_in_copy = 0, [], []
    for path in sorted(served):
        got, copy = sha1(bundle / UNDER / path), sha1(COPY / path)
        if copy is None:
            not_in_copy.append(path)
        elif got != copy:
            differ.append({"path": path, "central": got, "copy": copy})
        else:
            compared += 1
    fetch = receipt.get("fetch") or {}
    seen = {"state": receipt.get("state"), "stage": receipt.get("stage"), "outcome": receipt.get("outcome"), "why": receipt.get("why"),
            "starts": receipt.get("starts"), "hosts": hosts, "requests": requests, "questions": len(rows),
            "fromCentral": {"files": len(central), "bytes": sum(r.get("bytes") or 0 for r in central),
                            "seconds": round(sum(r.get("seconds") or 0 for r in central), 1),
                            "notForecast": sorted(set(served) - forecast_paths), "forecastNotAsked": sorted(forecast_paths - set(served)) if forecast_paths else []},
            "absent": {"count": len(absent), "paths": sorted(r["url"][len(prefix):] if r["url"].startswith(prefix) else r["url"] for r in absent)},
            "reused": sum(r.get("outcome") == "reused" for r in rows) + sum(1 for f in pinned if f.get("reused")),
            "pinned": [{k: f.get(k) for k in ("path", "source", "bytes", "verifiedBy", "reused")} for f in pinned],
            "fetch": {k: fetch.get(k) for k in ("files", "bytes", "seconds", "reused", "reusedBytes", "outside", "doorAsked")},
            "door": (receipt.get("fetchRun") or {}).get("door"), "slot": (receipt.get("fetchRun") or {}).get("slot"),
            "warnings": receipt.get("warnings") or [],
            "againstTheCopy": {"same": compared, "differ": differ, "notInTheCopy": not_in_copy}}
    stops = []
    if set(hosts) - set(part["hosts"]):
        stops.append(f"a request went to a host the forecast does not name: {', '.join(sorted(set(hosts) - set(part['hosts'])))}")
    if requests > part["stopAbove"]:
        stops.append(f"{requests} requests outside, more than twice the forecast ({part['stopAbove']})")
    for outcome, rule in (("repository-unavailable", "a repository answered 429 or 503, or could not be asked"),
                          ("digest-mismatch", "a file is not what its checksum says"), ("unverifiable", "a file came with no checksum beside it")):
        hit = [r["url"] for r in rows if r.get("outcome") == outcome]
        if hit:
            stops.append(f"{rule}: {', '.join(hit[:5])}")
    if receipt.get("outcome") in ("repository-unavailable", "digest-mismatch", "unverifiable", "unauthorized-source"):
        stops.append(f"the resolution was withheld as {receipt['outcome']}: {receipt.get('why')}")
    if seen["warnings"]:
        stops.append(f"a warnings line: {seen['warnings'][0]}")
    if differ:
        stops.append(f"{len(differ)} file(s) Central served are not the copy's (a finding, not a failure to route round)")
    return {"seen": seen, "forecast": {k: part.get(k) for k in ("hosts", "requests", "questions", "fetchOutside", "stopAbove", "warnings", "reused")}
            | {"fromCentral": {k: v for k, v in (part.get("fromCentral") or {}).items() if k != "paths"}, "absent": (part.get("absent") or {}).get("atMost")},
            "stops": stops}


def released(document: dict, part: dict) -> dict:
    prefix = part["prefix"]
    rows, hosts, refused, requests = [], set(), set(), 0
    for candidate in document.get("candidates") or []:
        named = [s["path"] for s in candidate.get("sources") or []] + [j["path"] for j in candidate.get("jars") or []]
        if not any("://" in n for n in named + [j["path"] for j in candidate.get("jarsNotHere") or []]) and candidate.get("state") != "unreadable":
            rows.append({"coordinates": candidate["coordinates"], "state": candidate.get("state"), "matched": candidate.get("matched"), "of": candidate.get("of"), "from": "this machine"})
            continue
        fetched = [s for s in candidate.get("sources") or [] if "://" in s["path"]] + [j for j in candidate.get("jars") or [] if "://" in j["path"]]
        for f in fetched:
            hosts.add(urlsplit(f["path"]).hostname)
        requests += 2 * len(fetched) + sum(1 for j in candidate.get("jars") or [] if "://" in j["path"])      # each file, its .sha1, and a JAR's .asc
        requests += len(candidate.get("jarsNotHere") or []) + (1 if candidate.get("state") in ("unreadable", "unverifiable", "digest-mismatch") else 0)
        if not fetched and candidate.get("state") == "unreadable" and part.get("files"):
            # Refused at its first request, it names no file it fetched; that request went to the first file's
            # address, which the job asks first (2026-11-29: repo.spring.io, which sent on to a host it was not
            # allowed to follow).
            hosts.add(urlsplit(part["files"][0]).hostname)
        # A hop the fetcher would not follow (jobs/readiness.py, _EveryHop): judged before it is asked, so not a
        # host asked, and named apart, since following it would take a source only the user may allow.
        for hop in re.findall(r"unauthorized-source: (\S+)", candidate.get("why") or ""):
            refused.add(urlsplit(hop).hostname)
        rows.append({"coordinates": candidate["coordinates"], "state": candidate.get("state"), "why": candidate.get("why"),
                     "matched": candidate.get("matched"), "of": candidate.get("of"), "from": "outside",
                     "files": [{k: f.get(k) for k in ("path", "bytes", "sha256", "verifiedBy", "signature")} for f in fetched],
                     "differ": [f["path"] for f in candidate.get("files") or [] if not f.get("matches")],
                     "underThePrefix": all(f["path"].startswith(prefix) for f in fetched)})
    outside = [r for r in rows if r["from"] == "outside"]
    result = None
    if outside:
        state = outside[0]["state"]
        result = ("a released input: every changed file of the fix is in its sources, byte for byte" if state == "matched" else
                  f"some differ: {outside[0]['of'] - outside[0]['matched']} of {outside[0]['of']}" if state in ("partial", "no-match") else
                  f"the repository did not serve it ({state}): {outside[0].get('why')}")
    stops = []
    if hosts - set(part["hosts"]):
        stops.append(f"a request went to a host the forecast does not name: {', '.join(sorted(hosts - set(part['hosts'])))}")
    if requests > part["stopAbove"]:
        stops.append(f"about {requests} requests outside, more than twice the forecast ({part['stopAbove']})")
    if not all(r.get("underThePrefix", True) for r in outside):
        stops.append(f"a file was asked for outside {prefix}")
    for r in outside:
        if r["state"] in ("digest-mismatch", "unverifiable"):
            stops.append(f"{r['coordinates']}: {r['why']}")
        if any((f.get("signature") or {}).get("state") == "failed" for f in r["files"]):
            stops.append(f"{r['coordinates']}: a signature failed")
    return {"seen": {"state": document.get("state"), "hosts": sorted(hosts), "refusedHops": sorted(refused), "requests": requests,
                     "candidates": rows, "result": result},
            "forecast": {k: part.get(k) for k in ("hosts", "requests", "bytes", "signatures", "ifRefused", "stopAbove")}, "stops": stops}


def readbacks(folder: Path) -> int:
    """The consumer's last step: its readbacks of the four WARs are the committed ones, as JSON."""
    wrong = []
    for side in ("parent", "fix"):
        try:
            same = json.loads((folder / f"{side}.json").read_text()) == json.loads((COMMITTED / f"{side}.json").read_text())
        except (OSError, ValueError) as e:
            wrong.append(f"{side}: not read ({e})")
            continue
        if not same:
            wrong.append(f"{side}: not the committed readback ({COMMITTED.relative_to(ROOT)}/{side}.json)")
    print("\n".join(wrong) or "both readbacks are the committed ones")
    return 1 if wrong else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("what", choices=("case1", "case1again", "case2", "readbacks"))
    parser.add_argument("folder", nargs="?", type=Path, help="for readbacks: the folder the consumer wrote them in")
    parser.add_argument("--receipt", type=Path, help="the receipt (default: the runner's store, by the forecast's key)")
    parser.add_argument("--released", type=Path, help="for case2: the released-input job's output")
    parser.add_argument("--store", type=Path, help="the readiness store whose bundle is read (default: the runner's)")
    args = parser.parse_args(argv)
    if args.what == "readbacks":
        return readbacks(args.folder)
    forecast = json.loads(FORECAST.read_text())
    if args.what == "case2":
        if not args.released or not args.released.is_file():
            print("no released-input output to read: name it with --released", file=sys.stderr)
            return 2
        report = released(json.loads(args.released.read_text()), forecast["case2"])
    else:
        part = forecast[args.what]
        if args.what == "case1again":
            part = {**part, "repositories": forecast["case1"]["repositories"]}
        root = args.store or store()
        path = args.receipt or root / "receipts" / f"{part['key']}.json"
        if not path.is_file():
            print(f"no receipt at {path}", file=sys.stderr)
            return 2
        report = resolution(json.loads(path.read_text()), part, root / "bundles" / part["key"])
    print(json.dumps(report, indent=2))
    return 1 if report["stops"] else 0


if __name__ == "__main__":
    sys.exit(main())
