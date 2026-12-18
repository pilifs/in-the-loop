"""Inspect one frozen Pelican production. All operations are offline."""
import argparse
from collections import Counter, defaultdict
import os
from pathlib import Path
import re
import time

import press_history
from itl_inference import decode, encode, pin, require
from production import parse
import replay


def decision(choice):
    m = re.match(r"^\s*(KEEP|EDIT|OTHER)\b", choice, re.I | re.ASCII)
    return m.group(1).upper() if m else "unclear"


def trigrams(text):
    words = re.findall(r"\w+", text.casefold())
    return set(zip(words, words[1:], words[2:]))


def compare(pitch, peer, response):
    """A lexical check, independent of the opening label and of a reader's opinion."""
    new = trigrams(peer) - trigrams(pitch)
    body = re.sub(r"^\s*(KEEP|EDIT|OTHER)\b", "", response, flags=re.I | re.ASCII)
    shared = new & trigrams(body)
    return dict(label=decision(response), eligible=len(new), shared=len(shared),
                repeats=bool(shared) if new else None)


def locked(directory):
    h = press_history.verified(directory)
    run = decode((directory / "run.json").read_bytes())
    manifest = decode(press_history._checked(directory / "submission/manifest.json",
                                            h["submission"]["facts"]["manifest_sha256"]))
    require(run["manifest_sha256"] == h["submission"]["facts"]["manifest_sha256"], "changed production")
    raw = press_history._checked(directory / "events.jsonl", manifest["events_sha256"])
    events = {e["id"]: e for e in map(decode, raw.splitlines())}
    return h, run, manifest, events


def note(directory, event):
    raw = press_history._checked(directory / "calls" / (event["id"] + ".out"), event["output_sha256"])
    return parse(raw.decode(), "note")[1]


def analyze(directory, h, events):
    arms = defaultdict(Counter)
    stages, questions = Counter(), Counter()
    for row in events.values():
        if not row["ok"]:
            continue
        stages[row["stage"]] += 1
        if row["stage"] == "chair":
            questions[row["agent"]] += 1
        if row["stage"] != "response":
            continue
        pitch, peer = row["parents"][:2]
        result = compare(note(directory, events[pitch]), note(directory, events[peer]), note(directory, row))
        for group in [row["route"], row["route"] + "/" + row["model"]]:
            counts = arms[group]
            counts[result["label"]] += 1
            overlap = "unknown" if result["repeats"] is None else "shared" if result["repeats"] else "none"
            counts[result["label"] + "/" + overlap] += 1
        h.add("check/" + row["id"], "wording", "workshop/trigrams-v1", mode="derived",
              facts=dict(result, route=row["route"], model=row["model"], agent=row["agent"]),
              links=[("uses", "field/" + parent + "/choice", label)
                     for parent, label in [(pitch, "pitch"), (peer, "peer"), (row["id"], "response")]])
    return dict(stages=stages, followups=dict(Counter(n-1 for n in questions.values())), arms=dict(arms))


def private(path, raw):
    require(not path.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "keep private reviews outside the checkout")
    with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        f.write(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--browse", type=Path)
    parser.add_argument("--history", type=Path)
    args = parser.parse_args()
    tick = time.perf_counter()
    h, run, manifest, events = locked(args.directory)
    elapsed = time.perf_counter() - tick
    report = analyze(args.directory, h, events)
    report.update(events_sha256=manifest["events_sha256"], revision=h.revision, observations=len(h),
                  calls=len(events), verify_seconds=elapsed, analysis_seconds=time.perf_counter()-tick-elapsed)
    if args.history:
        private(args.history, h.export())
    if args.browse:
        wording = {r["id"].removeprefix("check/"): r["facts"] for r in h.rows() if r["kind"] == "wording"}
        data = dict(run=run, final=manifest["final_event"], events=list(events.values()), wording=wording,
                    events_sha256=manifest["events_sha256"])
        html = replay.viewer(data, template="live_view.html", marker="__REVIEW_DATA__").encode()
        private(args.browse, html)
        report["page_sha256"] = pin(html)
    print(encode(report).decode())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, TypeError, OSError, RecursionError):
        raise SystemExit("Verification or export failed. Check production locks and use new private paths.") from None
