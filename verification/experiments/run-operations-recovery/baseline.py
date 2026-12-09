"""Recompute the historical receipt cohort and the Jackson incident's bounded, scrubbed excerpt."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import metrics
import queue_state

SNAPSHOT = "fe15b7d42c6a5d164fd0c48c3c136123876176c0"
KICKOFF = "40001216737067c0bbc446f25abe532086ba19e4"
JACKSON = "pr-jackson-core-1825-e08e8f2d47ce-generate"
WATCHER = "6c5c7798-21e3-46a5-b989-5313736bdc7f"
LOG = "e53d010878c5aff8228dedd32add9f79996218dde80e6324fd445dc0b7cf3a9b"
START, END = "2026-12-07T07:18:51", "2026-12-07T08:03:01"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def cohort():
    members = []
    for line in git("ls-tree", "-r", SNAPSHOT, "verification/results").decode().splitlines():
        meta, path = line.split("\t")
        if re.fullmatch(r"verification/results/(?:\d{4}/\d\d/\d\d/|undated/)?[^/]+/result\.json", path):
            members.append((path, meta.split()[2]))
    # Bound the batch input and output together. A single write of every ID can deadlock a streaming reader.
    for offset in range(0, len(members), 64):
        group = members[offset:offset + 64]
        content = subprocess.check_output(["git", "cat-file", "--batch"], cwd=ROOT,
                                          input=b"".join((oid + "\n").encode() for _, oid in group))
        stream = io.BytesIO(content)
        for path, oid in group:
            header = stream.readline().split()
            assert header[:2] == [oid.encode(), b"blob"]
            yield path, oid, json.loads(stream.read(int(header[2])))
            assert stream.read(1) == b"\n"


def receipt_counts():
    old, passed, rows = 0, 0, []
    for path, oid, result in cohort():
        rows.append([path, oid])
        if result["status"] != "passed" or result["attention"]:
            old += 1
            passed += result["status"] == "passed"
    return {"revision": SNAPSHOT, "receiptCount": len(rows), "oldSelected": old,
            "passedSelected": passed, "cohortSha256": digest(rows)}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def historical():
    # The pinned, redacted public log only. Verify its full digest while keeping just this interval
    # in memory. The exported fields are allowlisted and never include a command, prompt or error.
    path = ROOT / "llm-dlc/traces" / WATCHER / "logs" / (LOG + ".jsonl.gz")
    sha = hashlib.sha256()
    entries = []
    with gzip.open(path, "rb") as public:
        for line in public:
            sha.update(line)
            if b"2026-12-07T07:" in line or b"2026-12-07T08:" in line:
                event = json.loads(line)
                if START <= (event.get("timestamp") or "") < END:
                    entries.append(event)
    assert sha.hexdigest() == LOG
    tools = metrics.read_transcript(entries, None, lambda _: "")["tools"]
    calls = []
    for tool in tools:
        if tool["error_kind"] not in ("denied", "blocked") or tool["name"] != "Bash":
            continue
        original = entries[tool["line"] - 1]["message"]["content"]
        ids = [block["id"] for block in original if block.get("type") == "tool_use" and block["name"] == tool["name"]]
        assert len(ids) == 1
        calls.append({"call": ids[0], "at": tool["start"], "outcome": tool["error_kind"]})
    # The incident report identifies these five blocked checks as no-verdict. Other blocked tools
    # elsewhere cannot be classified from the historical 'blocked' label alone.
    assert len(calls) == 5 and all(r["outcome"] == "blocked" for r in calls)
    for row in calls:
        row["outcome"] = "permission-no-verdict"
    journal = queue_state.parsed_rows(git("show", KICKOFF + ":" + queue_state.JOURNAL).decode().splitlines())
    times = {"member": "2026-12-07T06:51:10Z", "brief": "2026-12-07T08:04:11Z", "settled": "2026-12-07T08:57:26Z"}
    events = {r["action"]: {"time": r["time"], "event": r.get("id") or digest(r)}
              for r in journal if times.get(r["action"]) == r["time"]}
    seal, = [r for r in journal if r["action"] == "settled" and r["time"] == times["settled"]]
    return {"run": JACKSON, "family": seal["name"], "round": seal["round"], "journalRevision": KICKOFF,
            "caseWindow": [times["member"], times["settled"]], "toolWindow": [START + "Z", END + "Z"],
            "completedCases": seal["byOutcome"]["reported"], "casesWithWatcherToolTelemetry": 1,
            "cleanExit": START + "Z", "merge": "984d1ec7da065acc6d0923175dcc6254e2a99f20",
            "mergedAt": "2026-12-07T08:03:00Z", "exitToMergeSeconds": 2649,
            "journalEvents": events, "watcherSession": WATCHER, "publicLogSha256": LOG,
            "toolCalls": calls, "watcherReport": "P151",
            "counts": {"manual-watcher-handover": 1, "user-wakeup": 1, "permission-denied": 0,
                       "permission-no-verdict": len(calls)}}


if __name__ == "__main__":
    print(json.dumps({"receipts": receipt_counts(), "jackson": historical()}, indent=2))
