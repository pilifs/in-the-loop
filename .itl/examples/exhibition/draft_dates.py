"""Review a small folder of invented exhibition drafts from the source checkout."""
import argparse
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "engine/python")]
import exhibit
from itl_support import Study

LABELS = HERE / "labels.json"
EDITION = "4e9c232cab49c40a532c7e99bb373327b89079fa13bbc840e2b61b8c9bbe020d"
QUESTIONS = {"catalog": exhibit.CATALOG, "print": exhibit.PRINT}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def read(path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields), sha256(raw).hexdigest()


def name(value):
    return isinstance(value, str) and value.isprintable() and bool(value.strip())


def check_ledger(data):
    require(isinstance(data, dict) and set(data) <= {"description", "works", "events"}
            and isinstance(data.get("description", ""), str),
            "expected an exhibition ledger with works and events")
    works, events = data.get("works"), data.get("events")
    require(isinstance(works, list) and works and all(map(name, works))
            and len(works) == len(set(works)), "expected distinct work names")
    require(isinstance(events, list) and events, "expected at least one event")
    for i, event in enumerate(events, 1):
        fields = {"seq", "id", "work", "year"}
        require(isinstance(event, dict) and fields <= event.keys()
                and type(event["seq"]) is int and event["seq"] == i
                and name(event["id"]) and event["id"] not in works and event["work"] in works,
                f"invalid sequence, ID or work at event {i}")
        if "copy_of" in event:
            fields.add("copy_of")
        else:
            fields.add("source")
            if "supersedes" in event:
                fields.add("supersedes")
        if event["year"] is None:
            fields.add("gap")
        else:
            require(type(event["year"]) is int, f"invalid year at event {i}")
        require(event.keys() == fields and all(name(event[k]) for k in fields - {"seq", "year"}),
                f"invalid original, copy, replacement or gap at event {i}")


def check_drafts(drafts, data):
    require(isinstance(drafts, list) and drafts, "expected a nonempty array of drafts")
    seen = set()
    last = len(data["events"])
    for i, draft in enumerate(drafts, 1):
        require(isinstance(draft, dict) and set(draft) == {"id", "work", "year", "rule", "cutoffs"}
                and name(draft["id"]), f"invalid fields or ID in draft {i}")
        key = draft["id"]
        require(key not in seen, f"duplicate draft ID {key!r}")
        seen.add(key)
        require(draft["work"] in data["works"], f"{key} has an unknown work")
        require(type(draft["year"]) is int, f"{key} needs an integer year")
        require(name(draft["rule"]) and draft["rule"] in QUESTIONS, f"{key} needs catalog or print")
        dates = draft["cutoffs"]
        require(isinstance(dates, list) and dates
                and all(type(n) is int and 1 <= n <= last for n in dates)
                and len(set(dates)) == len(dates),
                f"{key} needs a nonempty list of distinct event numbers from 1 to {last}")


def history(data, drafts):
    """Replay each prefix once and retain the requested cases under their own rules."""
    check_ledger(data)
    check_drafts(drafts, data)
    tracks = {(d["work"], d["rule"]): {} for d in drafts}
    for i in range(1, len(data["events"]) + 1):
        try:
            ledger = exhibit.project(data, i)
        except KeyError as exc:
            raise ValueError(f"missing or inactive reference {exc} at event {i}") from exc
        answers = {}
        for (work, rule), cases in tracks.items():
            if rule not in answers:
                question = dict(QUESTIONS[rule], examples=data["works"])
                answers[rule] = Study(ledger, question).answer()["cases"]
            cases[i] = answers[rule][work]
    return tracks


def consensus(values):
    outcomes = set(values)
    if len(outcomes) > 1:
        return "Unknown"
    return "Yes" if True in outcomes else "No"


def decision(draft, cases):
    """Only the listed starts are possible. Every event counts for continuity."""
    supported = {i: c.get("value") == str(draft["year"]) for i, c in cases.items()}
    breaks = {start: [i for i in supported if i >= start and not supported[i]]
              for start in sorted(draft["cutoffs"])}
    written = consensus(supported[start] for start in breaks)
    continuous = consensus(not lost for lost in breaks.values())
    now = "Yes" if supported[len(cases)] else "No"
    return written, continuous, now, breaks


def advice(written, continuous):
    if written == "Unknown":
        if continuous == "Unknown":
            return "Recover the date for both the original claim and continuity."
        return "Recover the date for the original claim only."
    if written == "No":
        return "Correction — the records did not support this claim when written."
    if continuous == "Unknown":
        return "Keep the original. Recover the date for continuity only."
    if continuous == "No":
        return "Keep the original. Do not claim uninterrupted support."
    return "Keep the original."


def cite(event):
    text = f'{event["id"]} ({event["source"]}) {event.get("gap", event["year"])}'
    if "supersedes" in event:
        text += f' replaces {event["supersedes"]}'
    return text


def report(data, drafts, ledger_sha, drafts_sha):
    tracks = history(data, drafts)
    events = {e["id"]: e for e in data["events"]}
    last = len(events)
    saved = ledger_sha == EDITION
    yield f'{"Exhibition labels.json" if saved else "Invented ledger"} SHA-256 {ledger_sha}'
    yield f"Drafts SHA-256 {drafts_sha}"
    yield "Events 1–4 reconstructed. Saved snapshots at 5–7." if saved else "All events reconstructed."
    yield "All legible active originals must agree. Catalog needs one named origin, print two."
    yield f"Each check runs from the writing date through event {last} (now), including both ends."
    yield "No means the evidence falls short. The year could still be true."
    for draft in drafts:
        work, rule = draft["work"], draft["rule"]
        written, continuous, now, breaks = decision(draft, tracks[work, rule])
        yield f'\n{draft["id"]} · Original claim — {work} qualifies for {rule} with year {draft["year"]}.'
        yield f"  When written {written} · Continuous {continuous} · Now {now}"
        yield f"  {advice(written, continuous)}"
        for start, lost in breaks.items():
            then = "No" if start in lost else "Yes"
            missing = ", ".join(map(str, lost)) or "none"
            yield f"  After {start} · {then} · Unsupported events — {missing}"

    for (work, rule), cases in tracks.items():
        yield f"\nEvidence · {work} · {rule}"
        for case, group in groupby(cases, key=cases.get):
            dates = list(group)
            span = str(dates[0]) if len(dates) == 1 else f"{dates[0]}–{dates[-1]}"
            result = case.get("value") or case["reason"]
            records = [cite(events[key]) for key in case["inputs"]]
            yield " · ".join([f"  {span}", result, *records])
        for event in events.values():
            if event["work"] == work and "copy_of" in event:
                yield f'  At {event["seq"]}, {event["id"]} copies {event["copy_of"]} and adds no origin.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drafts", type=Path, nargs="?", default=HERE / "dates.json",
                        help="JSON list of drafts (default dates.json)")
    parser.add_argument("--ledger", type=Path, default=LABELS,
                        help="invented ledger with the same shape as labels.json")
    args = parser.parse_args()
    try:
        data, ledger_sha = read(args.ledger)
        require(args.ledger.resolve() != LABELS.resolve() or ledger_sha == EDITION,
                "unexpected exhibition labels.json SHA-256")
        drafts, drafts_sha = read(args.drafts)
        print("\n".join(report(data, drafts, ledger_sha, drafts_sha)))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
