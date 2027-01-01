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

from itl import Arrival, Choice, Claim, History, Node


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


def normalized(run):
    return [{k: v for k, v in row.items() if k != "receipt"} for row in run["rows"]]


def qualify(root, directory, review, record, *, observations=None, executions=None):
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
        if observations is not None:
            observations.update(executionSha256=digest(raw), rowsSha256=digest(encode(normalized(run))))
        if executions is not None:
            executions[job] = raw.decode()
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


def capture(root, *, executions=None):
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
            outputs = {}
            reason = qualify(root, path.parent, review, record, observations=outputs, executions=executions)
            reasons[reason] += 1
            gap = reason if reason.startswith("missing") else None
            nodes.append(Node(job, kind="attempt", basis=reason, gap=gap,
                              sha256=attempt.get("receiptSha256") if record else None))
            value = "missing" if gap else "rejected"
            if record:
                finished = micros(record["finishedAt"])
                # A report can include a job from a prior registration.
                # Keep its clock for ordering without claiming a negative duration.
                facts[job] = dict(**outputs, started=utc(record["startedAt"]) if record.get("startedAt") else None,
                                  finished=utc(record["finishedAt"]), collected=utc(record["collected"]["at"]),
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
    source = dict(waitRule="itl-first-completion/v1", facts=facts, metrics=metrics, links=links, references=references, collected=collected,
                  reasons=dict(reasons), outside=excluded, otherSchemas=other, reports=pins)
    if executions is not None:
        source["fileRule"] = "itl-review-files/v1"
    # Excluded project reports and selected claims have different units.
    # Commit their counts and the facts behind the display alongside the graph.
    history = History(nodes, claims, revision=revision(source), choices=choices)
    _clocks(history, source)
    return history, source


def revision(source):
    return digest(encode(["itl-attempt-evidence/v1", source]))


def _clocks(history, source):
    """Check the ordering facts before either clock can select a winner."""
    facts = source["facts"]
    collected = {}
    for key, choice in history.choices.items():
        ranks = collected[key] = {}
        for job, rank in choice.candidates:
            if job not in facts and rank == "missing":
                continue
            fact = facts.get(job, {})
            if not fact.get("finished") or not fact.get("collected"):
                raise ValueError(f"missing clock for {job}")
            finish, seen = micros(fact["finished"]), micros(fact["collected"])
            if finish > seen or fact.get("started") and micros(fact["started"]) > finish:
                raise ValueError(f"inconsistent clocks for {job}")
            if type(rank) is int:
                if rank != finish:
                    raise ValueError(f"attempt rank differs from recorded finish for {job}")
                ranks[job] = seen
    if encode(collected) != encode(source["collected"]):
        raise ValueError("attempt ranks differ from recorded collection")


def compare(h, source, withhold=()):
    if h.revision != revision(source):
        raise ValueError("attempt evidence differs from the selected projection")
    _clocks(h, source)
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


def _boundary(choice, facts, withheld, clock):
    """Freeze the set already started at the first observed completion."""
    rows = {}
    for job, rank in choice.candidates:
        if job in withheld:
            return None, "withheld attempt"
        if rank == "missing":
            return None, "missing attempt evidence"
        fact = facts[job]
        if not fact.get("started"):
            return None, "missing start"
        start, finish, collected = (micros(fact[k]) for k in ("started", "finished", "collected"))
        if type(rank) is int and rank != finish:
            raise ValueError("attempt rank differs from its recorded finish")
        if not start <= finish <= collected:
            return None, "inconsistent clocks"
        rows[job] = (start, finish if clock == "finished" else collected, type(rank) is int)
    at = min(end for _, end, _ in rows.values())
    # A completion includes its own start. For a different receipt, a
    # co-timed start could have preceded or followed the boundary.
    if any(start == at < end for start, end, _ in rows.values()):
        return None, "start tied with the boundary"
    return (at, rows), None


def waits(history, source, *, withhold=(), binary="itl"):
    """Replay two clocks and two fixed priorities at the first completion.
    Historical attempts come from the pinned history. All choices here are
    shadow decisions. The citations remain a separate historical question.
    """
    if source.get("waitRule") != "itl-first-completion/v1" or history.revision != revision(source):
        raise ValueError("attempt evidence differs from the selected projection")
    _clocks(history, source)
    withheld = set(withhold)
    if any(k not in history.nodes or history.nodes[k].kind != "attempt" for k in withheld):
        raise ValueError("withhold an attempt from the selected cohort")
    facts = source["facts"]
    policies = {}
    for clock in ("finished", "collected"):
        boundaries = {k: _boundary(c, facts, withheld, clock) for k, c in history.choices.items()}
        for priority in ("listed", "newest"):
            cases, choices, arrivals, nodes, claims = {}, [], [], [], []
            for key, (boundary, gap) in boundaries.items():
                if gap:
                    cases[key] = dict(gap=gap)
                    continue
                cut, rows = boundary
                visible = [job for job, (start, _, _) in rows.items() if start <= cut]
                if priority == "newest":
                    visible.sort(key=lambda job: -rows[job][0])
                candidates = []
                initial = False
                for job in visible:
                    _, end, eligible = rows[job]
                    pending = end > cut
                    needs = [job]
                    if pending:
                        receipt = "receipt/" + job
                        needs.append(receipt)
                        nodes.append(Node(job, kind="start"))
                        nodes.append(Node(receipt, [job], kind="attempt", sha256=history.nodes[job].sha256))
                        arrivals.append(Arrival(key, job, receipt, end, eligible))
                    else:
                        nodes.append(history.nodes[job])
                    if eligible:
                        nodes.append(Node("bytes/" + job, needs, kind="artifact", basis="rows without receipt paths",
                                          sha256=facts[job]["rowsSha256"]))
                        initial |= not pending
                    candidates.append((job, "pending" if pending else end if eligible else "rejected"))
                choices.append(Choice(key, candidates, "listed", f"{clock}/{priority}", pass_bytes=initial))
                claims.append(Claim(key, [key]))
                if initial:
                    claims.append(Claim("rows/" + key, ["bytes/" + key]))
                cases[key] = dict(gap=None, cut=cut, visible=visible,
                                  outside=[k for k in rows if k not in visible],
                                  pending=[k for k in visible if rows[k][1] > cut])
            check = None
            if choices:
                with History(nodes, claims, choices=choices, arrivals=arrivals, revision=history.pin,
                             omitted=len(cases) - len(choices), binary=binary) as h:
                    # Keep first-completion/v1 reproducible. Assessments
                    # here never consume another assessment's selection.
                    proposal = h.reselect(wait_all=True, chain=False)
                    h.check(proposal.receipt(), expected=proposal.question)
                    check = json.loads(proposal.receipt())
                    for key, result in proposal.decisions.items():
                        case = cases[key]
                        view = proposal.windows.get(key)
                        delta = view.through - case["cut"] if view else 0
                        a, b = result.previous, result.proposed
                        same_file = facts[a]["executionSha256"] == facts[b]["executionSha256"] if a and b else None
                        same_rows = proposal.impact.status("rows/" + key) == "supported" if a else None
                        if a and same_rows != (facts[a]["rowsSha256"] == facts[b]["rowsSha256"]):
                            raise ValueError("row transfer differs from the selected observations")
                        case.update(previous=a, proposed=b, extraMicros=delta, sameRows=same_rows,
                                    sameExecution=same_file)
            policies[clock + "/" + priority] = dict(cases=cases, selection=check)
    return dict(schema="itl-first-completion/v1", parent=history.pin, policies=policies)


def replay(folder, *, expected, withhold=(), binary="itl"):
    """Verify the display inputs and all intended comparisons. No checkout needed."""
    withhold = tuple(withhold)
    raw = (folder / "evidence.json").read_bytes()
    source = json.loads(raw)
    source.pop("rows", None)
    with History.restore((folder / "history.json").read_bytes(), expected=expected, binary=binary) as h:
        rows, finish, collection = compare(h, source, withhold)
        if encode(dict(source, rows=rows)) != raw:
            raise ValueError("displayed assessment differs from replay")
        for name, result in (("finish", finish), ("collection", collection)):
            h.check((folder / (name + ".json")).read_bytes(), expected=result.question)
        if "waitRule" in source:
            checked = waits(h, source, withhold=withhold, binary=binary)
            if (folder / "waits.json").read_bytes() != encode(checked):
                raise ValueError("waiting comparison differs from replay")
        if "fileRule" in source:
            import review_files
            raw = (folder / "executions.json").read_bytes()
            executions = json.loads(raw)
            if encode(executions) != raw:
                raise ValueError("expected canonical execution inventory")
            checked = review_files.compare(h, source, executions, withhold=withhold, binary=binary)
            if (folder / "files.json").read_bytes() != encode(checked):
                raise ValueError("file comparison differs from replay")
        return rows, finish, collection


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--save", type=Path, help="write a new directory with a private inventory and comparisons")
    cli.add_argument("--withhold", action="append", default=[], metavar="JOB", help="simulate missing evidence, retaining the underlying data")
    cli.add_argument("--files", action="store_true",
                     help="compare later attempts and include all eligible execution files in any export")
    args = cli.parse_args()
    start = perf_counter()
    executions = {} if args.files else None
    checkout = Path(__file__).resolve().parents[2]
    if checkout.name == "core" and not (checkout / "lib/tools").is_dir():
        checkout = checkout.parent  # the engine's planned place is core/engine
    history, source = capture(checkout, executions=executions)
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
        started_waits = perf_counter()
        waiting = waits(h, source, withhold=args.withhold)
        waits_ms = (perf_counter() - started_waits) * 1000
        for mode, policy in waiting["policies"].items():
            total = lost = pending = filled = switched = 0
            for case in policy["cases"].values():
                total += 1
                if case["gap"]:
                    lost += 1
                elif case["pending"]:
                    pending += 1
                    filled += int(not case["previous"] and bool(case["proposed"]))
                    switched += int(bool(case["previous"]) and case["previous"] != case["proposed"])
            print(f"Wait · {mode} · {pending}/{total} with pending candidates · {filled} empty choices filled"
                  f" · switches {switched} · {lost} unknown")
        study = None
        if args.files:
            import review_files
            at = perf_counter()
            study = review_files.compare(h, source, executions, withhold=args.withhold)
            for rule, policy in study["policies"].items():
                cases = list(policy["cases"].values())
                changed = [row for row in cases if row["status"] == "changed"]
                unknown = sum(row["status"] == "unknown" for row in cases)
                alone = sum(row["eligible"] < 2 and row["status"] == "same" for row in cases)
                finite = sum(row["files"]["finite"] == "different" for row in changed)
                print(f"Files · {rule} · {len(changed)} switches in {len(cases)-alone-unknown} comparable"
                      f" · {finite} change finite rows · {alone} without an alternative · {unknown} unknown")
            print(f"File policies with replay {(perf_counter()-at)*1000:.2f} ms")
        print("Private history SHA-256", h.pin)
        print(f"Open {(opened-start)*1000:.2f} ms · two order comparisons {(compared-opened)*1000:.2f} ms"
              f" · four waiting scenarios with replay {waits_ms:.2f} ms")
        if args.save:
            import order_page
            files = {"waits.json": encode(waiting), "history.json": h.export(), "finish.json": finish.receipt(),
                     "collection.json": collection.receipt(), "evidence.json": encode(dict(source, rows=rows))}
            if study:
                files.update({"files.json": encode(study), "executions.json": encode(executions)})
            pins = {name: digest(raw) for name, raw in files.items()}
            files["review.html"] = order_page.render(h, source, finish, collection, pins, waiting, study)
            args.save.mkdir(mode=0o700)
            for name, raw in files.items():
                (args.save / name).write_bytes(raw)
                print(name, digest(raw))


if __name__ == "__main__":
    main()
