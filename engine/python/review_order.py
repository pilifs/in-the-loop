"""Which timing decisions change under different readings of 'first'?

A shadow projection of public review records. No worker or model is run.
"""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from time import perf_counter

from itl import Choice, Claim, History, Node


def digest(raw):
    return sha256(raw).hexdigest()


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def micros(stamp):
    value = datetime.fromisoformat(stamp)
    if value.tzinfo is None:
        raise ValueError("expected an observation with a UTC offset")
    elapsed = value - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (elapsed.days * 86400 + elapsed.seconds) * 1000000 + elapsed.microseconds


def utc(stamp):
    micros(stamp)
    return datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat()


def receipt(root, attempt):
    job = attempt["job"]
    if not re.fullmatch(r"[0-9]{8}-[A-Za-z0-9_.+-]+", job):
        raise ValueError("invalid job ID")
    path = root / "verification/results" / job[:4] / job[4:6] / job[6:8] / job / "result.json"
    if not path.is_file():
        return None
    raw = path.read_bytes()
    record = json.loads(raw)
    if record["id"] != job or digest(raw) != attempt.get("receiptSha256"):
        raise ValueError(f"unbound receipt for {job}")
    if (record["status"] != attempt["status"]
            or "finishedAt" in attempt and record["finishedAt"] != attempt["finishedAt"]):
        raise ValueError(f"attempt differs from receipt for {job}")
    return record


def output(root, directory, path, record):
    """Read only an output bound by the named job in this assessment."""
    relative = PurePosixPath(path)
    if (relative.parts[:2] != ("runs", record["id"]) or ".." in relative.parts
            or relative.as_posix() != path):
        raise ValueError("expected a local job output")
    file = directory / path
    if not file.is_file():
        return None
    if not file.resolve().is_relative_to(directory.resolve()):
        raise ValueError("output outside assessment")
    key = file.relative_to(root).as_posix()
    pins = [out["sha256"] for out in record["outputs"] if out["path"] == key]
    raw = file.read_bytes()
    if pins != [digest(raw)]:
        raise ValueError(f"unbound output at {key}")
    return raw


def qualify(root, directory, review, record):
    if record is None:
        return "missing receipt"
    if record["status"] != "passed" or (record.get("fulfillment") or {}).get("state") != "fulfilled":
        return "unsuccessful or unfulfilled"
    job = record["id"]
    raw = output(root, directory, f"runs/{job}/execution.json", record)
    if raw is None:
        return "missing execution"
    run = json.loads(raw)
    if (run["job"], run["url"], run["revisions"]) != (job, review["url"], review["revisions"]):
        raise ValueError(f"execution outside review for {job}")
    if any(row["kind"] in ("finite", "target") for row in run["rows"]):
        return "eligible"
    if run["rows"] and all(row["kind"] == "caller-target" for row in run["rows"]):
        return "caller-target only"
    return "no finite or target row"


def citations(root, directory, review, records, label):
    """Follow each qualified question's cited sides, control and target receipts."""
    claims = {c["id"]: c for c in review["claims"]}
    if len(claims) != len(review["claims"]):
        raise ValueError("ambiguous repeated claim in review")
    for question in review.get("qualifiedQuestions", []):
        if question["verdict"] != "refuted":
            continue
        key = f"{label}#{question['id']}"
        paths = []
        if question.get("pairedReceipt"):
            paths.append(question["pairedReceipt"])
        for side in ("parent", "fix"):
            main = claims[question["id"]]["sides"][side]
            cited = question["sides"][side].get("receipt")
            if main.get("receipt") != cited:
                raise ValueError("qualified citation differs from the report")
            paths.append(cited)
            control = question.get("control")
            for answer in ([main, claims[control]["sides"][side]] if control else [main]):
                paths.append(answer.get("receipt"))
                if target := answer.get("targetQualification"):
                    paths.append(target.get("receipt"))
        refs = []
        for path in dict.fromkeys(paths):
            parts = PurePosixPath(path).parts if path else ()
            if len(parts) < 3 or (record := records.get(parts[1])) is None:
                continue
            raw = output(root, directory, path, record)
            if raw is not None:
                refs.append((parts[1], path, digest(raw)))
        yield key, refs, len(set(paths))


def capture(root):
    projects = root / "verification/projects"
    claims, choices, nodes, pins, facts = [], [], [], {}, {}
    reasons = Counter()
    collected, metrics, links, references = {}, {}, {}, {}
    excluded = 0
    other = 0
    for path in sorted(projects.rglob("review.json")):
        raw = path.read_bytes()
        review = json.loads(raw)
        if review.get("schema") != "project-pr-review/v1":
            other += 1
            continue
        label = path.parent.relative_to(projects).as_posix()
        pins[label] = [digest(raw)]
        if len(review["attempts"]) < 2:
            excluded += 1
            continue
        comparison = (path.parent / "comparison.json").read_bytes()
        pins[label].append(digest(comparison))
        submitted = micros(json.loads(comparison)["submittedAt"])
        records, rows, ranks = {}, [], {}
        selection = "select/" + label
        for attempt in review["attempts"]:
            job = attempt["job"]
            record = receipt(root, attempt)
            records[job] = record
            reason = qualify(root, path.parent, review, record)
            reasons[reason] += 1
            gap = reason if reason.startswith("missing") else None
            nodes.append(Node(job, kind="attempt", basis=reason, gap=gap,
                              sha256=attempt.get("receiptSha256") if record else None))
            value = "missing" if gap else "rejected"
            if record:
                finished = micros(record["finishedAt"])
                # A report can include a job from a prior registration.
                # Keep its clock for ordering without claiming a negative duration.
                facts[job] = dict(finished=utc(record["finishedAt"]), collected=utc(record["collected"]["at"]),
                                  beforeSubmission=finished < submitted,
                                  seconds=(finished - submitted) / 1000000 if finished >= submitted else None)
                if reason == "eligible":
                    value = finished
                    ranks[job] = micros(record["collected"]["at"])
            rows.append((job, value))
        choices.append(Choice(selection, rows, order="listed", basis="project attempt list and checked outputs"))
        collected[selection] = ranks
        elapsed = review["metrics"].get("timeToFirstUsefulSeconds")
        if elapsed is not None and (type(elapsed) not in (int, float) or elapsed < 0):
            raise ValueError("expected nonnegative reported seconds")
        metrics[selection] = elapsed
        claims.append(Claim(selection, [selection], verdict="first qualifying attempt"))
        for key, refs, count in citations(root, path.parent, review, records, label):
            references[key] = refs
            links[key] = list(dict.fromkeys(j for j, _, _ in refs))
            nodes.append(Node(key, links[key], kind="citation", basis="reported refutation and output pins",
                              sha256=digest(encode(refs)), gap=None if len(refs) == count else "unbound citation"))
            claims.append(Claim(key, [key], verdict="refutation citation"))
    if not choices:
        raise ValueError("no multi-attempt PR reviews in this checkout")
    source = dict(facts=facts, metrics=metrics, links=links, references=references, collected=collected,
                  reasons=dict(reasons), outside=excluded, otherSchemas=other, reports=pins)
    # Excluded project reports and selected claims have different units.
    # Commit their counts and the facts behind the display alongside the graph.
    history = History(nodes, claims, revision=revision(source), choices=choices)
    return history, source


def revision(source):
    return digest(encode(["itl-attempt-evidence/v1", source]))


def compare(h, source, withhold=()):
    if h.revision != revision(source):
        raise ValueError("attempt evidence differs from the selected projection")
    withhold = tuple(withhold)
    if any(key not in h.nodes or h.nodes[key].kind != "attempt" for key in withhold):
        raise ValueError("withhold an attempt from the selected cohort")
    finish = h.reselect("earliest", withhold=withhold)
    collection = h.reselect("earliest", ranks=source["collected"], withhold=withhold)
    baseline = h.fork(withhold=withhold).verify()
    rows = {}
    for key, metric in source["metrics"].items():
        previous = finish.decisions[key].previous
        facts = source["facts"].get(previous)
        observed = baseline.status(key) == "supported" and facts and facts["seconds"] is not None and metric is not None
        rows[key] = dict(previous=previous, reportedSeconds=metric,
                         compatible=(facts["seconds"] == metric if observed else None),
                         finish=asdict(finish.decisions[key]), collection=asdict(collection.decisions[key]))
    return rows, finish, collection


def replay(folder, *, expected, withhold=(), binary="itl"):
    """Verify the display inputs and both intended comparisons. No checkout needed."""
    raw = (folder / "evidence.json").read_bytes()
    source = json.loads(raw)
    source.pop("rows", None)
    with History.restore((folder / "history.json").read_bytes(), expected=expected, binary=binary) as h:
        rows, finish, collection = compare(h, source, withhold)
        if encode(dict(source, rows=rows)) != raw:
            raise ValueError("displayed assessment differs from replay")
        for name, result in (("finish", finish), ("collection", collection)):
            h.check((folder / (name + ".json")).read_bytes(), expected=result.question)
        return rows, finish, collection


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--save", type=Path, help="write a new directory with a private inventory and comparisons")
    cli.add_argument("--withhold", action="append", default=[], metavar="JOB", help="simulate missing evidence, retaining the underlying data")
    args = cli.parse_args()
    start = perf_counter()
    history, source = capture(Path(__file__).resolve().parents[2])
    with history as h:
        opened = perf_counter()
        rows, finish, collection = compare(h, source, args.withhold)
        compared = perf_counter()
        for name, result in (("finish", finish), ("collection", collection)):
            h.check(result.receipt())
            counts = Counter(s.status for s in result.decisions.values())
            print(f"{name} · {counts['changed']} changed · {counts['same']} same · {counts['unknown']} unknown")
            for key, decision in result.decisions.items():
                if decision.status == "changed" or decision.tied and not args.withhold:
                    label = key.split("/")
                    short = "/".join(label[1:4] + label[5:])
                    other = decision.proposed or "tie " + " ".join(decision.tied)
                    print(f"  {short} · {decision.previous} → {other}")
        print(f"{len(rows)} multi-attempt reviews · {source['outside']} other PR reviews outside comparison "
              f"· {source['otherSchemas']} other formats")
        print("Attempts", source["reasons"])
        print("Finishes before submission", sum(f["beforeSubmission"] for f in source["facts"].values()))
        matches = Counter(row["compatible"] for row in rows.values())
        print(f"List-order elapsed time · {matches[True]} agree · {matches[False]} differ · {matches[None]} unknown")
        for key in source["links"]:
            if finish.impact.status(key) != collection.impact.status(key):
                raise ValueError("citation support depends on the timing rule")
        intact = sum(finish.impact.status(k) == "supported" for k in source["links"])
        print(f"{intact}/{len(source['links'])} qualified refutations retain their checked file links under both rules")
        print("Private history SHA-256", h.pin)
        print(f"Open {(opened-start)*1000:.2f} ms · both comparisons {(compared-opened)*1000:.2f} ms")
        if args.save:
            import order_page
            files = {"history.json": h.export(), "finish.json": finish.receipt(),
                     "collection.json": collection.receipt(), "evidence.json": encode(dict(source, rows=rows))}
            pins = {name: digest(raw) for name, raw in files.items()}
            files["review.html"] = order_page.render(h, source, finish, collection, pins)
            args.save.mkdir(mode=0o700)
            for name, raw in files.items():
                (args.save / name).write_bytes(raw)
                print(name, digest(raw))


if __name__ == "__main__":
    main()
