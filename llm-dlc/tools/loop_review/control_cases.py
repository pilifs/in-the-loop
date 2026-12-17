"""Keep representative decisions and the first counterexamples from witnessed publisher edits."""
from collections import Counter
import json
from pathlib import Path

from . import bundle, control_focus, control_source, controls, corpus, digest, encode, files, finite_calls

SCHEMA = "factory-finite-cases/v1"


def arguments(p):
    p.add_argument("--evidence", nargs=2, required=True, metavar=("FILE", "SHA256"), help="original review inventory")
    p.add_argument("--reference", nargs=2, required=True, metavar=("FILE", "FINGERPRINT"),
                   help="signed exchange matching the registered proposal")
    p.add_argument("--against", nargs=2, action="append", default=[], metavar=("FILE", "FINGERPRINT"),
                   help="retain first differences on this same proposal (repeatable)")
    p.add_argument("--focus", type=Path, help="one-question proposal registered in all exchanges")
    p.add_argument("--allow", action="append", default=[], metavar="ROLE", help="original role declaration (repeatable)")
    p.add_argument("--out", type=Path, required=True, help="write a new private regression file")


def _decision(answer):
    return dict(verdict=answer["verdict"], sides=answer["sides"])


def _select(rows, labels, expected, others, target=None):
    """Select by observed behaviour. Always keep the intact call behind a failed omission."""
    if len(labels) != len(expected) or any(len(other) != len(labels) for other in others):
        raise ValueError("publisher regression needs an answer for every event")
    required, events, sources = [], [], []
    # The signed decoder expands repeated answers by reference. Intern
    # just their typed verdicts and sides, excluding explanatory prose.
    values = {}

    def value(answer):
        key = id(answer)
        if key not in values:
            values[key] = encode(_decision(answer))
        return values[key]

    group = -1
    for pos, (kind, detail) in enumerate(labels):
        if kind != "invariant":
            group += 1
        elif group < 0:
            raise ValueError("omission has no original question")
        if kind == "history":
            row = rows[detail]
            shape = [row["verdict"], row["control"] == row["id"], _decision(expected[pos])]
            events.append((group, encode(shape)))
            sources.append(None)
            if detail == target:
                required.append(group)
        elif kind in ("branch", "simulation", "probe"):
            required.append(group)
        if not others:
            continue
        original = value(expected[pos])
        for index, other in enumerate(others):
            if value(other[pos]) != original:
                events.append((group, encode([index, kind])))
                sources.append((index, pos))

    keep, first = corpus.regression([()] * (group + 1), required=required, witnesses=events)
    differences = [{} for _ in others]
    for offset in first:
        if sources[offset] is not None:
            index, pos = sources[offset]
            differences[index][labels[pos][0]] = dict(group=events[offset][0], call=pos,
                                                      actual=_decision(others[index][pos]),
                                                      expected=_decision(expected[pos]))
    return set(keep), differences


def freeze(data, sha, allow, reference, against, focus=None):
    calls = {}
    # The signed choice selects the proposal. Reconstruct the same alternatives and declaration first.
    report = controls.compare(data, sha, set(), allow, calls=calls)
    if focus is not None:
        control_focus.focus(report, focus)
    rows = report["rows"]
    primaries = list(control_source._primary(data, rows))
    inputs, labels = control_focus.questions(data, report, calls)
    request = digest(inputs)

    def verify(pair):
        path, pin = pair
        return control_source._verify(report, Path(path).read_bytes(), pin, request, labels)

    ref, expected = verify(reference)
    selected = report["selected"] = ref["registered"]
    exchanges, others = [], []
    for pair in against:
        meta, answers = verify(pair)
        if meta["registered"] != selected:
            raise ValueError("compare exchanges registered for the same control proposal")
        exchanges.append(meta)
        others.append(answers)
    if control_focus.score(report, primaries, ref, expected, labels):
        raise ValueError("the reference failed its registered proposal or an independent check")
    keep, differences = _select(rows, labels, expected, others, focus["target"] if focus else None)
    cases, group = [], -1
    groups = json.loads(inputs)
    for pos, (kind, detail) in enumerate(labels):
        if kind == "invariant":
            continue
        group += 1
        if group not in keep:
            continue
        i = detail if kind == "history" else detail["index"]
        row = rows[i]
        item = dict(group=group, call=pos, kind=kind, index=i, case=row["case"], id=row["id"],
                    reviewSha256=row["reviewSha256"], expected=_decision(expected[pos]),
                    inputs=finite_calls.v1.inputs(groups[group]).decode("ascii"))
        if kind == "probe":
            item.update(kind="simulation", test="Failed control checks · " + (", ".join(detail["failed"]) or "none"))
        elif kind == "simulation":
            item["test"] = detail["test"]
        else:
            origin = row if kind == "history" else detail
            item.update(job=origin["job"], receiptSha256=origin["receiptSha256"])
        cases.append(item)

    def identity(meta):
        return {k: meta[k] for k in ("witness", "journalSha256", "sourceSha256", "answersSha256")}

    choice = report["choices"][selected]
    return dict(schema=SCHEMA, revision=report["revision"], evidenceSha256=sha, inputsSha256=request,
                adapterSha256=files.source_digest(finite_calls.v1), require=choice["require"], allow=report["allow"],
                reference=dict(identity(ref), comparisonSha256=choice["sha256"]),
                against=[dict(identity(m), first=first) for m, first in zip(exchanges, differences, strict=True)],
                totalCalls=len(labels), cases=cases, **(dict(focus=focus) if focus else {}))


def run(args, offline):
    import sys

    sys.addaudithook(offline)
    bundle._hex(args.evidence[1])
    data, sha = files.read(*args.evidence)
    case = freeze(data, sha, set(args.allow), args.reference, args.against, bundle.read(args.focus) if args.focus else None)
    pin = files.save(args.out, case)
    counts = Counter(r["kind"] for r in case["cases"])
    print(f"Kept {counts['history']} historical pairs with their omission checks, "
          f"{counts['branch']} separate worker pairs and {counts['simulation']} simulations")
    for candidate in case["against"]:
        print("Compared", candidate["sourceSha256"], "· first differences in", ", ".join(candidate["first"]) or "none")
    print("Regression SHA-256", pin)
    return 0


def _plan(case):
    if (case["schema"] != SCHEMA or not case["cases"]
            or case["adapterSha256"] != files.source_digest(finite_calls.v1)):
        raise ValueError("expected a pinned finite regression for this adapter")
    groups, checks = [], []
    for row in case["cases"]:
        group = json.loads(row["inputs"])
        (claim, control), omissions = group
        if (finite_calls.v1.inputs(group).decode() != row["inputs"] or claim["id"] != row["id"]
                or control["id"] != claim["control"] or row["kind"] not in ("history", "branch", "simulation")
                or omissions is not (row["kind"] == "history")):
            raise ValueError("regression does not match its decision inputs")
        groups.append(group)
        checks.append((row, row.get("test", row["kind"]), row["expected"]))
        if omissions:
            checks.extend((row, name, dict(verdict="open", sides={}))
                          for name, _ in finite_calls.omissions(claim["id"] == control["id"]))
    return finite_calls.inputs(groups), checks


def check(case, source):
    """Only the explicit, trusted local source runs. No candidate code appears in the case file."""
    from . import exchange

    inputs, checks = _plan(case)
    raw = source.read_bytes()
    status, _, reply = exchange.observe(control_source._program(raw.decode()), inputs)
    if status != "returned":
        raise ValueError(f"finite regression process {status}")
    result = json.loads(reply)
    if encode(result) + b"\n" != reply:
        raise ValueError("noncanonical reply to the finite regression")
    actual = control_source._answers(result, digest(inputs), len(checks))
    if actual is None:
        row, test, _ = checks[result["stopped"]]
        raise ValueError(f"candidate stopped at {row['case']} · {row['id']} · {test} · {result['error']}")
    failed = [(row, test, target, _decision(d)) for (row, test, target), d in zip(checks, actual, strict=True)
              if encode(_decision(d)) != encode(target)]
    print("Local publisher SHA-256", digest(raw), "· required", ", ".join(case["require"]) or "original rule")
    print(f"{len(checks)-len(failed)}/{len(checks)} regression calls matched · full comparison {case['totalCalls']} calls")
    if failed:
        row, test, target, got = failed[0]
        print("First difference ·", row["case"], "·", row["id"], "·", test)
        print("Expected", encode(target).decode(), "· returned", encode(got).decode())
    return int(bool(failed))
