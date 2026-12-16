"""Recheck token reservations, then change a ceiling or planner prompt on four frozen operator reports."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import PORTABLE, ROOT, digest, encode, files

OPERATOR = "lib/benchmark/external-upgrades/operator"
ORIGINAL = OPERATOR + "/claude-native-resume"
VERIFIED = ORIGINAL + "-results"
PROFILES = {
    ORIGINAL + "/claude-native-resume.json": "cd03b5ceb0524be99cc7f5e4a17c02d178edbc2e76fdaa0b05df0a3e85a66d25",
    VERIFIED + "/profile.json": "0e807f3e8fbbc629181131cd7ed6777d76461cfdc7c58eae4d3290639d7dc3a9",
}
REPORTS = {
    "verified": (VERIFIED, "u-d8e01af4", "3083c75cd1778d44d0a42b971d5a9d0ff520d662c431d4796b9418c636f4db81"),
    "original": (ORIGINAL, "u-d8e01af4", "358bc79113c66507320a3195444512bd79791e85ebecb5de61f8e509e5812ef3"),
    "verified-intake": (VERIFIED, "u-7b26f3c1", "2f8e17a66f0adc323d174102bc2cd9252be9b91d3dd05f669ed35ab269892c19"),
    "original-intake": (ORIGINAL, "u-7b26f3c1", "dd3b77c802aa94eb9779df42b3024e1b5558823d8e4b6efd0459bbf13b48f739"),
}
OUTCOMES = ("kept", "stopped", "fresh", "dependent", "unmeasured")

# Reconstructed from the public role_stage template and absent-artifact correction.
# Check the exact bytes against each resumed planner request before showing them.
CONTINUE = ("Continue your same native plan conversation from its previous results. Finish the required "
            "/case/work/plan.json in the isolated case. The required artifact has not yet appeared.")
EXAMPLE = CONTINUE + " State the first missing input."
EXAMPLE_EDIT = dict(case="verified", number=2, prompt=digest(EXAMPLE.encode()))


def location(folder, case):
    return f"{folder}/opening-reports/V0/{case}/operator.json"


def inputs():
    """Include only public, already sealed JSON. Never load operator code into the reader."""
    pins = dict(PROFILES)
    pins.update((location(d, c), sha) for d, c, sha in REPORTS.values())
    for path, pin in pins.items():
        name = Path(__file__).parent / "data" / path if PORTABLE else ROOT / path
        raw = __loader__.get_data(str(name))
        if digest(raw) != pin:
            raise ValueError(f"operator input differs from the frozen digest at {path}")
        yield path, raw


def _source(folder, roster):
    for name, pin in roster.items():
        path = ROOT / folder / name
        # The original profile shares broker.py and freeze_evidence.py with
        # its predecessor through relative links inside the operator tree.
        if not path.resolve().is_relative_to(ROOT / OPERATOR) or digest(path.read_bytes()) != pin:
            raise ValueError(f"operator source or evidence differs at {folder}/{name}")


def evidence(path, pin, doc):
    folder = Path(path).parent
    if ((ROOT / folder / "report.sha256").read_text().strip() != pin
            or json.loads((ROOT / folder / "seal.json").read_bytes())["report_sha256"] != pin):
        raise ValueError("operator seal differs")
    # The report is pinned before any evidence path is used.
    _source(folder / "evidence", {item["file"]: item["sha256"] for item in doc["evidence"]})
    base = ROOT / folder / "evidence"
    launch = (base / "product-launch.json").read_bytes()
    plan = json.loads(launch)
    if (digest(launch) != doc["launch_lock_sha256"]
            or any(plan[k] != doc[k] for k in ("build", "profile_sha256", "product_sha256", "environment_sha256",
                                                "staged_root_sha256", "checker_sha256"))):
        raise ValueError("launch or profile mismatch")
    if doc.get("terminal_shadow") and json.loads((base / "last-restore-check.json").read_bytes()) != doc["terminal_shadow"]:
        raise ValueError("different final context measurement")


def reserve(settings, wire):
    return wire + settings["metadataFramingAllowance"] + settings["maxOutputTokens"]


def gate(limit, spent, reservation):
    return "admit" if reservation <= limit - spent else "refuse"


def baseline(profile, record):
    """Only the metered planner prefix. The terminal shadow precedes a request that never ran."""
    limit = profile["budget"]["uncachedInputPlusOutputTokens"]
    settings = profile["oneRequest"]
    role = profile["roles"]["plan"]
    history = []
    spent = cached = output = 0
    session = None
    for n, r in enumerate(record["measured_completed_requests"], 1):
        session = session or r["nativeSessionSha256"]
        reservation = reserve(settings, r["shadowWireBytes"])
        usage = r["tokens"]
        charge = usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["output_tokens"]
        if (r["reservation"] != reservation or gate(limit, spent, reservation) != "admit"
                or any(type(v) is not int or v < 0 for v in usage.values()) or charge > reservation
                or r["stage"] != "plan" or r["model"] != role["model"] or r["models"] != [role["model"]]
                or r["clientDisposition"] not in ("success", "error_max_turns")
                or r["nativeSessionSha256"] != session or r["priorAssistantMessages"] != n - 1
                or (n > 1 and r["promptSha256"] != digest(CONTINUE.encode()))
                or r["assistantMessageCount"] != 1 or r["previousVisibleBlockVerified"] is not True
                or r["nativeMode"] != ("--session-id" if n == 1 else "--resume")):
            raise ValueError(f"operator baseline failed at request {n}")
        history.append(dict(number=n, prior=n - 1, wire=r["shadowWireBytes"], reservation=reservation,
                            spent=spent, minimum=spent + reservation, prompt=r["promptSha256"], session=session,
                            restore=r.get("native_restore"), tools=r["toolCalls"], charge=charge,
                            cacheReads=usage["cache_read_input_tokens"], baseline="admit",
                            disposition=r["clientDisposition"], evidence=digest(encode(r))))
        spent += charge
        cached += usage["cache_read_input_tokens"]
        output += usage["output_tokens"]
    if (spent - output != record["uncached_input_tokens"] or cached != record["cached_input_tokens"]
            or output != record["output_tokens"] or record["unsettled_reservation"] != 0):
        raise ValueError("model usage disagrees with ledger")
    if record["disposition"] == "token-budget":
        shadow = record["terminal_shadow"]
        reservation = reserve(settings, shadow["wireBytes"])
        if (not all(shadow[k] is True for k in ("accepted", "priorSignalRestored", "priorToolResultIdRestored",
                                                "promptPresent", "sessionMatched", "identityEncoding", "fakeKeyOnly"))
                or shadow["model"] != role["model"] or shadow["effort"] != role["effort"]
                or shadow["maxOutputTokens"] != settings["maxOutputTokens"]
                or shadow["next_request"] != len(history) + 1 or shadow["priorAssistantMessages"] != len(history)
                or gate(limit, spent, reservation) != "refuse"
                or f"require {reservation} tokens; {limit - spent} remain." not in record["first_blocker"]):
            raise ValueError("last context measurement fails to reproduce the refusal")
        history.append(dict(number=len(history) + 1, prior=len(history), wire=shadow["wireBytes"],
                            reservation=reservation, spent=spent, minimum=spent + reservation,
                            prompt=None, session=None, restore=shadow["nativeRestore"], tools=None, charge=None,
                            cacheReads=None, baseline="refuse", disposition=None, evidence=digest(encode(shadow))))
    return history


def load(verify=False):
    docs = {path: json.loads(raw) for path, raw in inputs()}
    profile, amendment = (docs[path] for path in PROFILES)
    base, updated = PROFILES.values()
    if amendment["baseProfileSha256"] != base:
        raise ValueError("operator amendment belongs to another budget")
    if verify:
        _source(ORIGINAL, profile["runnerSha256"])
        _source(VERIFIED, amendment["implementationSha256"])
    cases = []
    for key, (folder, case, pin) in REPORTS.items():
        path = location(folder, case)
        doc = docs[path]
        if doc["case_id"] != case or doc["profile_sha256"] != (base if folder == ORIGINAL else updated):
            raise ValueError("wrong report or operator profile")
        if verify:
            evidence(path, pin, doc)
        cases.append(dict(key=key, case=case, source=path, sha256=pin, stop=doc["disposition"],
                          profile=doc["profile_sha256"], charged=doc["uncached_input_tokens"] + doc["output_tokens"],
                          cacheReads=doc["cached_input_tokens"], rows=baseline(profile, doc)))
    return profile["budget"]["uncachedInputPlusOutputTokens"], cases


def compare(original, cases, limit, edit=None):
    """No proposal gets the next observed charge or measurement once it changes an input."""
    if type(limit) is not int or not 0 <= limit < 2**53:
        raise ValueError("choose a nonnegative exact token limit below 2^53")
    reports, counts = [], Counter()
    applied = False
    for case in cases:
        rows = []
        first, spent = None, 0
        for r in case["rows"]:
            n = r["number"]
            proposed, reason = None, None
            if edit and (case["key"], n) == (edit["case"], edit["number"]):
                if first or r["prompt"] is None:
                    raise ValueError("prompt unavailable behind an earlier change or at the last shadow")
                applied = True
                if edit["prompt"] != r["prompt"]:
                    reason = "unmeasured"
            if first:
                reason = "dependent"
            elif not reason:
                proposed = gate(limit, spent, r["reservation"])
                if proposed == r["baseline"]:
                    reason = "kept"
                else:
                    reason = "fresh" if proposed == "admit" else "stopped"
            charge = r["charge"] if reason == "kept" and proposed == "admit" else None
            rows.append(dict(r, proposed=proposed, outcome=reason, blockedBy=first, retainedCharge=charge))
            if reason != "kept" and first is None:
                first = n
            spent += charge or 0
            counts[reason] += 1
        reports.append(dict(case, first=first, retained=spent, rows=rows))
    if edit and not applied:
        raise ValueError("choose an observed planner request for this prompt edit")
    summary = {k: counts[k] for k in OUTCOMES}
    summary.update(decisions=sum(counts.values()), retained=sum(c["retained"] for c in reports),
                   unmetered=sum(not c["rows"] for c in reports))
    return dict(schema="factory-model-budget/v1", baseline=original, limit=limit,
                edit=edit, cases=reports, summary=summary)


def arguments(p):
    p.add_argument("--tokens", type=int, help="proposed ceiling on uncached input and generated tokens")
    p.add_argument("--case", choices=("original", "verified"), help="choose which planner prompt to edit")
    p.add_argument("--at", type=int, help="one-based request number for the edit")
    p.add_argument("--prompt", type=Path, help="compare the exact bytes of a proposed prompt")
    p.add_argument("--example-edit", action="store_true", help="change the first resumed prompt on the revised meter")
    if not PORTABLE:
        p.add_argument("--verify-source", action="store_true", help="also recheck operator files, seals and attachments")
    p.add_argument("--html", type=Path, help="compare the admission boundaries in a standalone review")
    p.add_argument("--expect", help="require this digest of the entire review")
    p.add_argument("--json", action="store_true", help="show all observations and gate decisions")
    p.add_argument("--check", action="store_true", help="require every available gate to stay unchanged")


def variants(original, cases, report):
    # Show both sides of the narrowest cut and the refused request, even
    # when a custom prompt hides those measurements on the proposed path.
    limits = {original, report["limit"]}
    for case in cases:
        admitted = [r["minimum"] for r in case["rows"] if r["baseline"] == "admit"]
        for edge in [max(admitted, default=0), *(r["minimum"] for r in case["rows"] if r["baseline"] == "refuse")]:
            if edge:
                limits.update([edge - 1, edge])
    if report["edit"] != EXAMPLE_EDIT or report["limit"] != original:
        other = compare(original, cases, original, EXAMPLE_EDIT)
        yield dict(report=other, sha=digest(encode(other)))
    for limit in sorted(limits):
        if limit != report["limit"] or report["edit"]:
            other = compare(original, cases, limit)
            yield dict(report=other, sha=digest(encode(other)))


def describe(report, sha):
    summary = report["summary"]
    print(f"Planner budget · {report['baseline']:,} → {report['limit']:,} tokens per case")
    print(f"{summary['decisions']} original gates reproduced across {len(report['cases'])} reports · "
          f"{summary['unmetered']} reports stopped before the first gate")
    for case in report["cases"]:
        print(f"  {case['key']} · {len(case['rows'])} decisions · {case['retained']:,}/{case['charged']:,} "
              f"charged tokens retained · original stop {case['stop']}")
        for r in case["rows"]:
            if r["number"] == case["first"] or r["baseline"] == "refuse" and not case["first"]:
                print(f"    Request {r['number']} · {r['baseline']} → {r['proposed'] or 'measure again'} · "
                      f"original need {r['spent']:,} + {r['reservation']:,} = {r['minimum']:,}")
    print(" · ".join(f"{summary[k]} {k}" for k in OUTCOMES))
    print("Only historical token accounting. No model answers reused. New costs and task results remain open.")
    print("Report SHA-256", sha)


def run(args, offline):
    sys.addaudithook(offline)
    verify = getattr(args, "verify_source", False)
    original, cases = load(verify)
    if verify:
        print("Source, seals and report attachments checked against local files.", file=sys.stderr)
    edit = EXAMPLE_EDIT if args.example_edit else None
    if any(v is not None for v in (args.case, args.at, args.prompt)):
        if edit:
            raise ValueError("choose the example or supply your own prompt edit")
        if not args.case or args.at is None or not args.prompt:
            raise ValueError("choose --case, --at and --prompt together")
        raw = args.prompt.read_bytes()
        if not raw.decode().strip() or b"\0" in raw:
            raise ValueError("expected a nonempty UTF-8 prompt")
        edit = dict(case=args.case, number=args.at, prompt=digest(raw))
    report = compare(original, cases, original if args.tokens is None else args.tokens, edit)
    sha = digest(encode(report))
    if args.expect is not None and args.expect != sha:
        raise ValueError("model budget report differs from the supplied pin")
    if args.html:
        from . import meter_page
        files.put(args.html, meter_page.render(report, sha, list(variants(original, cases, report))).encode())
    if args.json:
        print(encode(report).decode())
    else:
        describe(report, sha)
    return int(args.check and report["summary"]["kept"] != report["summary"]["decisions"])
