"""Reproduce a proposed citation list without reading the eventual review.

Only the final check reads the historical answer. The result is a draft,
never a publisher decision, a new verdict or permission to run work.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def read(raw):
    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate key")
        return fields
    value = json.loads(raw, object_pairs_hook=unique)
    encode(value)  # Reject non-finite numbers even in unselected fields.
    return value


def index(rows, fields=("id",)):
    result = {tuple(row[k] for k in fields): row for row in rows}
    if len(result) != len(rows):
        raise ValueError("ambiguous observation or question")
    return result


def request(spec):
    # The v2 job receipt includes JSON separators with spaces.
    return digest(json.dumps(spec, sort_keys=True, allow_nan=False).encode())


def observation(case, job, expected, package):
    receipt = read(package["receipt"])
    spec = receipt["job"]
    if (receipt["schema"] != "itl-job-result/v2" or receipt["id"] != job
            or receipt["status"] != "passed" or receipt["fulfillment"]["state"] != "fulfilled"
            or spec["spec"]["id"] != job or spec["sha256"] != expected or request(spec["spec"]) != expected):
        raise ValueError("wrong or unfulfilled worker request")
    path = f"{case}/runs/{job}/observations.json"
    raw = package["observations"].encode()
    pins = [(o["sha256"], o["bytes"]) for o in receipt["outputs"] if o["path"] == path]
    if encode(pins) != encode([(digest(raw), len(raw))]):
        raise ValueError("worker does not bind the observation file")
    return raw


def prepare(raw):
    """Consume only the snapshot before the intervening review."""
    data = read(raw)
    prior = read(data["review"])
    old, new = read(data["plan"]), read(data["nextPlan"])
    first_request, retry = read(data["firstRequest"]), read(data["request"])
    attempt, = prior["attempts"]
    first = attempt["job"]
    if (data["schema"] != "itl-before-return/v1" or prior["schema"] != "project-pr-review/v1"
            or prior["planSha256"] != digest(data["plan"].encode())
            or attempt["receiptSha256"] != digest(data["receipt"].encode())
            or any(data["case"] + "/runs" not in j["outputs"] for j in (first_request, retry))
            or first_request["case"] != retry["case"] or retry["supersedes"] != first or retry["id"] == first):
        raise ValueError("wrong earlier review, receipt or superseding request")
    for plan in (old, new):
        if (plan["schema"] != "project-review-plan/v1" or plan["url"] != prior["url"]
                or encode(plan["revisions"]) != encode(prior["revisions"])
                or encode(plan["claims"]) != encode(old["claims"])):
            raise ValueError("question registration changed")
    evidence = observation(data["case"], first, request(first_request), data)
    obs = read(evidence)
    if obs["schema"] != "public-observations/v1":
        raise ValueError("unknown observation interface")
    samples = index(obs["deployments"]["pins"]["observations"], ("id", "side"))
    registered = index(old["claims"])
    questions = index(prior["qualifiedQuestions"])
    if questions.keys() != registered.keys():
        raise ValueError("incomplete question inventory")
    selected, outside = [], []
    for key, row in questions.items():
        if row["verdict"] != "established":
            outside.append(row["id"])
            continue
        if any(encode(row[k]) != encode(registered[key][k]) for k in
               ("role", "statement", "domain", "basis", "falsifier", "expected", "control")):
            raise ValueError("review differs from registered question")
        if set(row["sides"]) != {"parent", "fix"} or row.get("pairedReceipt"):
            raise ValueError("expected a two-sided observation")
        for side, r in row["sides"].items():
            sample = samples.pop((row["id"], side), None)
            if (not sample or sample["prediction"] != "matched" or r["outcome"] != "matched"
                    or r["receipt"] != f"runs/{first}/observations.json"
                    or encode(r["observed"]) != encode(sample["outcome"])
                    or encode(r["observed"]) != encode(row["expected"][side])):
                raise ValueError("unmatched prediction, measurement or citation")
        selected.append(row)
    closed = index(selected)
    if not closed or samples or any(q["control"] and (q["control"],) not in closed for q in selected):
        raise ValueError("incomplete controls or unexplained observations")
    return encode(dict(schema="itl-citation-handoff/v1", parent=digest(raw), case=data["case"],
                       previous=first, job=retry["id"], request=request(retry),
                       plan=digest(data["nextPlan"].encode()), observations=digest(evidence),
                       questions=selected, outside=outside))


def resume(raw, response):
    """Only a checked handoff and one later worker output cross this boundary."""
    handoff = read(raw)
    packet = read(response)
    if handoff["schema"] != "itl-citation-handoff/v1" or packet["schema"] != "itl-worker-return/v1":
        raise ValueError("wrong handoff or response")
    job = handoff["job"]
    output = observation(handoff["case"], job, handoff["request"], packet)
    if digest(output) != handoff["observations"]:
        raise ValueError("the retry returned different observation bytes")
    for q in handoff["questions"]:
        for side in ("parent", "fix"):
            q["sides"][side]["receipt"] = f"runs/{job}/observations.json"
    return encode(dict(schema="itl-citation-draft/v1", handoff=digest(raw), response=digest(response),
                       rows=handoff["questions"], outside=handoff["outside"]))


def check(earlier, response, final, draft):
    """Compare the complete drafted rows with the held-out review."""
    handoff = prepare(earlier)
    if resume(handoff, response) != draft:
        raise ValueError("draft differs from replay")
    ticket, result = read(handoff), read(draft)
    observed = read(final)
    attempts = index(observed["attempts"], ("job",))
    prior = read(read(earlier)["review"])
    if (observed["url"] != prior["url"] or encode(observed["revisions"]) != encode(prior["revisions"])
            or observed["schema"] != "project-pr-review/v1" or observed["planSha256"] != ticket["plan"]
            or attempts[ticket["job"],]["receiptSha256"] != digest(read(response)["receipt"].encode())
            or attempts[ticket["previous"],]["receiptSha256"] != digest(read(earlier)["receipt"].encode())):
        raise ValueError("unbound final plan or attempts")
    rows = observed["qualifiedQuestions"]
    expected = [r for r in rows if r["verdict"] == "established"]
    other = [r["id"] for r in rows if r["verdict"] != "established"]
    if encode(expected) != encode(result["rows"]) or other != result["outside"]:
        raise ValueError("citation draft differs from held-out rows")
    before = index(prior["qualifiedQuestions"])
    changed = [r["id"] for r in rows if r["id"] in other
               and encode(r["firstOperation"]) != encode(before[r["id"],]["firstOperation"])]
    return dict(matched=[q["id"] for q in expected], outside=other, changedOperation=changed,
                observations=ticket["observations"], handoff=digest(handoff), draft=digest(draft))


def pinned(path, expected):
    if not path.is_file():
        raise ValueError(f"unknown · missing {path.name}")
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f"wrong pin for {path.name}")
    return raw


def replay(folder, *, expected):
    pins = read(pinned(folder / "citations.json", expected))
    if pins["schema"] != "itl-citation-check/v1":
        raise ValueError("unknown citation comparison")
    def load(name):
        return pinned(folder / name, pins["files"][name])
    earlier, response = load("before.json"), load("return.json")
    ticket = prepare(earlier)
    draft = resume(ticket, response)
    summary = check(earlier, response, load("final.json"), draft)
    if encode(summary) != encode(pins["summary"]):
        raise ValueError("draft differs from the recorded comparison")
    return summary


def main():
    cli = ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True, dest="stage")
    for stage, filename in [("prepare", "before.json"), ("resume", "handoff.json"), ("check", "citations.json")]:
        step = commands.add_parser(stage)
        step.add_argument("folder", type=Path)
        step.add_argument("--expect", required=True, help=f"independent SHA-256 of {filename}")
        if stage == "resume":
            step.add_argument("--response", required=True, help="independent SHA-256 of return.json")
        if stage == "check":
            step.add_argument("--draft", type=Path, help="also check a separately prepared draft")
    args = cli.parse_args()
    if args.stage == "prepare":
        name = "handoff.json"
        output = prepare(pinned(args.folder / "before.json", args.expect))
    elif args.stage == "resume":
        name = "draft.json"
        output = resume(pinned(args.folder / "handoff.json", args.expect),
                        pinned(args.folder / "return.json", args.response))
    else:
        summary = replay(args.folder, expected=args.expect)
        if args.draft:
            pinned(args.draft, summary["draft"])
        print(len(summary["matched"]), "matching citation rows · outside this rule", *summary["outside"])
        print("Changed first operation", *summary["changedOperation"])
        print("Historical publication still needs review.")
        return
    with (args.folder / name).open("xb") as f:
        f.write(output)
    print(name, digest(output))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Cannot verify citation comparison · {error}") from None
