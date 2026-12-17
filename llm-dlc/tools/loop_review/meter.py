"""Recheck token reservations, then change a ceiling or planner prompt on four frozen operator reports."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import sys

from . import PORTABLE, ROOT, digest, encode, files, native

MAXIMUM = (1 << 53) - 1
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
    if doc.get("terminal_shadow"):
        restored = json.loads((base / "last-restore-check.json").read_bytes())
        if encode(restored) != encode(doc["terminal_shadow"]):
            raise ValueError("different final context measurement")


def _hash(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def _count(value):
    if type(value) is not int or not 0 <= value <= MAXIMUM:
        raise ValueError("expected an exact nonnegative operator count")
    return value


def reserve(settings, wire):
    if not _count(wire):
        raise ValueError("empty operator measurement")
    return _count(wire + _count(settings["metadataFramingAllowance"]) + _count(settings["maxOutputTokens"]))


def gate(limit, spent, reservation):
    return "admit" if reservation <= limit - spent else "refuse"


def baseline(profile, record):
    """Only the metered planner prefix. The terminal shadow precedes a request that never ran."""
    limit = _count(profile["budget"]["uncachedInputPlusOutputTokens"])
    settings = profile["oneRequest"]
    role = profile["roles"]["plan"]
    history = []
    spent = cached = output = 0
    session = None
    for n, r in enumerate(record["measured_completed_requests"], 1):
        if n == 1:
            session = r.get("nativeSessionSha256")
        reservation = reserve(settings, r["shadowWireBytes"])
        usage = r.get("tokens")
        if not isinstance(usage, dict) or not {"input_tokens", "cache_creation_input_tokens", "output_tokens",
                                               "cache_read_input_tokens"} <= usage.keys():
            raise ValueError("missing operator token count")
        for value in usage.values():
            _count(value)
        charge = usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["output_tokens"]
        if (_count(r["reservation"]) != reservation or gate(limit, spent, reservation) != "admit"
                or charge > reservation or not _hash(session) or not _hash(r.get("promptSha256"))
                or r["stage"] != "plan" or r["model"] != role["model"] or r["models"] != [role["model"]]
                or r["clientDisposition"] not in ("success", "error_max_turns")
                or r["nativeSessionSha256"] != session or _count(r["priorAssistantMessages"]) != n - 1
                or (n > 1 and r["promptSha256"] != digest(CONTINUE.encode()))
                or _count(r["assistantMessageCount"]) != 1 or r["previousVisibleBlockVerified"] is not True
                or r["nativeMode"] != ("--session-id" if n == 1 else "--resume")):
            raise ValueError(f"operator baseline failed at request {n}")
        history.append(dict(number=n, prior=n - 1, wire=r["shadowWireBytes"], reservation=reservation,
                            spent=spent, minimum=spent + reservation, prompt=r["promptSha256"], session=session,
                            restore=r.get("native_restore"), tools=_count(r["toolCalls"]), charge=charge,
                            cacheReads=usage["cache_read_input_tokens"], baseline="admit",
                            disposition=r["clientDisposition"], evidence=digest(encode(r))))
        spent += charge
        cached += usage["cache_read_input_tokens"]
        output += usage["output_tokens"]
    if (spent - output != _count(record["uncached_input_tokens"]) or cached != _count(record["cached_input_tokens"])
            or output != _count(record["output_tokens"]) or _count(record["unsettled_reservation"]) != 0):
        raise ValueError("model usage disagrees with ledger")
    if record["disposition"] == "token-budget":
        shadow = record["terminal_shadow"]
        reservation = reserve(settings, shadow["wireBytes"])
        expected = ("accepted", "priorSignalRestored", "priorToolResultIdRestored",
                    "promptPresent", "sessionMatched", "identityEncoding", "fakeKeyOnly")
        if (not all(shadow.get(k) is True for k in expected)
                or shadow.get("tools") != ["mcp__neutral_case__case_command"]
                or shadow["model"] != role["model"] or shadow["effort"] != role["effort"]
                or _count(shadow["maxOutputTokens"]) != settings["maxOutputTokens"]
                or _count(shadow["next_request"]) != len(history) + 1
                or _count(shadow["priorAssistantMessages"]) != len(history)
                or gate(limit, spent, reservation) != "refuse"
                or f"require {reservation} tokens; {limit - spent} remain." not in record["first_blocker"]):
            raise ValueError("last context measurement fails to reproduce the refusal")
        history.append(dict(number=len(history) + 1, prior=len(history), wire=shadow["wireBytes"],
                            reservation=reservation, spent=spent, minimum=_count(spent + reservation),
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


def _prefix(rows, limit, change=None):
    """Independent replay for the source reader. Stop before an edited measurement."""
    spent = 0
    for i, row in enumerate(rows):
        if i == change:
            return dict(kept=i, retained=spent, change="unmeasured")
        proposed = gate(limit, spent, row["reservation"])
        if proposed != row["baseline"]:
            return dict(kept=i, retained=spent, change="fresh" if proposed == "admit" else "stopped")
        if proposed == "admit":
            spent += row["charge"]
    return dict(kept=len(rows), retained=spent, change=None)


def _ranges(rows):
    # Check every observed minimum. A lower later minimum may never be
    # reachable without first clearing an earlier, larger reservation.
    intervals = []
    spent = kept = 0
    for start in sorted({0, *(r["minimum"] for r in rows)}):
        # Increasing the ceiling can restore a stopped prefix. A recorded
        # refusal is terminal and needs a new measurement once admitted.
        while kept < len(rows) and rows[kept]["charge"] is not None:
            row = rows[kept]
            if gate(start, spent, row["reservation"]) == "refuse":
                break
            spent += row["charge"]
            kept += 1
        prefix = dict(kept=kept, retained=spent, change=None)
        if kept < len(rows):
            if rows[kept]["charge"] is not None:
                prefix["change"] = "stopped"
            elif gate(start, spent, rows[kept]["reservation"]) == "admit":
                prefix["change"] = "fresh"
            else:
                prefix["kept"] += 1
        if intervals:
            if intervals[-1]["prefix"] == prefix:
                continue
            intervals[-1]["end"] = start - 1
        intervals.append(dict(start=start, end=MAXIMUM, prefix=prefix))
    return intervals


def _ledger(case, original):
    """Bind the detailed display rows to one complete account, including the portable reader."""
    rows, spent = case["rows"], 0
    for i, row in enumerate(rows, 1):
        reserve, charge = _count(row["reservation"]), row["charge"]
        if (_count(row["number"]) != i or _count(row["spent"]) != spent
                or _count(row["minimum"]) != spent + reserve
                or row["baseline"] != gate(original, spent, reserve)
                or (charge is None) != (row["baseline"] == "refuse")):
            raise ValueError("inconsistent reservation history")
        if charge is None:
            if i != len(rows):
                raise ValueError("request after a terminal refusal")
        else:
            if _count(charge) > reserve:
                raise ValueError("charge exceeds reservation")
            spent += charge
        yield reserve, charge
    if spent != _count(case["charged"]):
        raise ValueError("incorrect settled balance")


class Review:
    """One prepared collection of independent accounts for a family of proposals."""

    def __init__(self, original, cases):
        self.original, self._cases = _count(original), deepcopy(cases)
        keys = [c["key"] for c in self._cases]
        if not all(isinstance(k, str) and k for k in keys) or len(set(keys)) != len(keys):
            raise ValueError("expected distinct operator histories")
        histories = [list(_ledger(case, original)) for case in self._cases]
        self.table = native.Prepared({"Ledger": (original, histories)}) if native.library() else None

    def _edit(self, edit):
        if edit is None:
            return None, False
        n = edit["number"]
        if type(n) is int and n > 0 and _hash(edit["prompt"]):
            for i, case in enumerate(self._cases):
                if case["key"] == edit["case"] and n <= len(case["rows"]):
                    prompt = case["rows"][n - 1]["prompt"]
                    if prompt is not None:
                        return (i, n - 1), prompt != edit["prompt"]
        raise ValueError("choose an observed planner request for this prompt edit")

    def compare(self, limit, edit=None):
        """An unchanged prompt still needs a reachable position."""
        if type(limit) is not int or not 0 <= limit <= MAXIMUM:
            raise ValueError("choose a nonnegative exact token limit below 2^53")
        position, changed = self._edit(edit)
        where = position if changed else None
        if self.table:
            prefixes = self.table.query({"Balance": (limit, where)})
        else:
            prefixes = [_prefix(c["rows"], limit, where[1] if where and i == where[0] else None)
                        for i, c in enumerate(self._cases)]
        if prefixes is None or position and position[1] > prefixes[position[0]]["kept"]:
            raise ValueError("prompt unavailable behind an earlier change")
        reports, counts = [], Counter()
        for case, prefix in zip(self._cases, prefixes, strict=True):
            first = prefix["kept"] + 1 if prefix["change"] else None
            rows = []
            for row in case["rows"]:
                n = row["number"]
                reason = ("kept" if first is None or n < first else
                          prefix["change"] if n == first else "dependent")
                proposed = {"kept": row["baseline"], "fresh": "admit", "stopped": "refuse"}.get(reason)
                rows.append(dict(row, proposed=proposed, outcome=reason,
                                 blockedBy=first if reason == "dependent" else None,
                                 retainedCharge=row["charge"] if reason == "kept" else None))
                counts[reason] += 1
            reports.append(dict(case, first=first, retained=prefix["retained"], rows=rows))
        summary = {key: counts[key] for key in OUTCOMES}
        summary.update(decisions=sum(counts.values()), retained=sum(c["retained"] for c in reports),
                       unmetered=sum(not c["rows"] for c in reports))
        return dict(schema="factory-model-budget/v1", baseline=self.original, limit=limit,
                    edit=edit, cases=reports, summary=summary)

    def ranges(self):
        """Merge disjoint account intervals on their shared ceiling axis."""
        bands = (self.table.query({"Ranges": MAXIMUM}) if self.table
                 else (_ranges(c["rows"]) for c in self._cases))
        changes = {}
        for case, intervals in zip(self._cases, bands, strict=True):
            if self.table and encode(intervals) != encode(_ranges(case["rows"])):
                raise ValueError("ledger intervals differ from independent replay")
            for item in intervals:
                prefix = item["prefix"]
                changes.setdefault(item["start"], {})[case["key"]] = dict(
                    first=prefix["kept"] + 1 if prefix["change"] else None,
                    outcome=prefix["change"] or ("kept" if case["rows"] else "unmetered"),
                    retained=prefix["retained"])
        current, intervals = {}, []
        for start in sorted(changes):
            current.update(changes[start])
            if intervals:
                intervals[-1]["end"] = start - 1
            intervals.append(dict(start=start, end=MAXIMUM, cases=deepcopy(current)))
        baseline = self.compare(self.original)
        return dict(schema="factory-model-budget-ranges/v1", baseline=self.original,
                    baselineSha256=digest(encode(baseline)), summary=baseline["summary"], ranges=intervals)


def compare(original, cases, limit, edit=None):
    return Review(original, cases).compare(limit, edit)


def describe_ranges(report, sha):
    counts = report["summary"]
    print(f"{counts['decisions']} gates · {counts['unmetered']} reports without measurements")
    print("Inclusive ceilings · first change per metered report · retained tokens")
    for row in report["ranges"]:
        states = []
        for key, case in row["cases"].items():
            if case["first"] is not None:
                states.append(f"{key} #{case['first']} {case['outcome']}")
        retained = sum(case["retained"] for case in row["cases"].values())
        print(f"  {row['start']:,}–{row['end']:,} · {', '.join(states) or 'all gates kept'} · {retained:,}")
    print("Newly admitted requests have no measured reply or charge.")
    print("Ranges SHA-256", sha)


def arguments(p):
    p.add_argument("--ranges", action="store_true", help="show all token ceilings grouped by first change")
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


def variants(original, cases, report, *, review=None):
    review = review or Review(original, cases)
    # Show both sides of the narrowest cut and the refused request, even
    # when a custom prompt hides those measurements on the proposed path.
    limits = {original, report["limit"]}
    for case in cases:
        admitted = [r["minimum"] for r in case["rows"] if r["baseline"] == "admit"]
        for edge in [max(admitted, default=0), *(r["minimum"] for r in case["rows"] if r["baseline"] == "refuse")]:
            if edge:
                limits.update([edge - 1, edge])
    if report["edit"] != EXAMPLE_EDIT or report["limit"] != original:
        other = review.compare(original, EXAMPLE_EDIT)
        yield dict(report=other, sha=digest(encode(other)))
    for limit in sorted(limits):
        if limit != report["limit"] or report["edit"]:
            other = review.compare(limit)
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
    review = Review(original, cases)
    if args.ranges:
        choices = args.case, args.at, args.prompt, args.tokens, args.html
        if args.example_edit or args.check or any(v is not None for v in choices):
            raise ValueError("choose --ranges separately from a single comparison")
        result = review.ranges()
        sha = digest(encode(result))
        if args.expect is not None and args.expect != sha:
            raise ValueError("model budget ranges differ from the supplied pin")
        if args.json:
            print(encode(result).decode())
        else:
            describe_ranges(result, sha)
        return 0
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
    report = review.compare(original if args.tokens is None else args.tokens, edit)
    sha = digest(encode(report))
    if args.expect is not None and args.expect != sha:
        raise ValueError("model budget report differs from the supplied pin")
    if args.html:
        from . import meter_page
        files.put(args.html, meter_page.render(report, sha, list(variants(original, cases, report, review=review))).encode())
    if args.json:
        print(encode(report).decode())
    else:
        describe(report, sha)
    return int(args.check and report["summary"]["kept"] != report["summary"]["decisions"])
