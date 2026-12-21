"""Reconcile pinned ITL copies with independent, private exports. Never opens a live store."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import factory_events as factory
import evidence_match
import evidence_projection
import evidence_tags


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    value = dict(pairs)
    require(len(value) == len(pairs), "duplicate JSON field")
    return value


def _read_bytes(path):
    info = path.lstat()
    require(path.resolve() == path and stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and not info.st_mode & 0o077, "expected an owner-only regular file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        opened = os.fstat(fd)
        require(os.path.samestat(info, opened) and stat.S_ISREG(opened.st_mode) and opened.st_uid == os.getuid()
                and not opened.st_mode & 0o077, "expected an owner-only regular file")
        return source.read()


def read(path, pin=None):
    data = _read_bytes(path)
    require(pin is None or factory.digest(data) == pin, "independent input digest mismatch")
    return json.loads(data, object_pairs_hook=unique)


def private(folder):
    info = folder.lstat()
    require(folder.resolve() == folder and stat.S_ISDIR(info.st_mode)
            and info.st_uid == os.getuid() and not info.st_mode & 0o077, "expected a private directory")


def external(folder):
    default = Path.home() / ".local/state"
    states = (default / "itl", Path(os.environ.get("XDG_STATE_HOME") or default) / "itl")
    require(not any(folder.is_relative_to(p.resolve()) for p in states)
            and not any((p / ".git").exists() or (p / ".jj").exists() for p in (folder, *folder.parents)),
            "keep evidence outside checkouts and live ITL state")


def child(root, name):
    path = root / name
    require(not Path(name).is_absolute() and path.resolve() == path and path.is_relative_to(root)
            and path != root, "expected a relative path within this capture")
    return path


def checked_head(cli, copy, head, *, replay=False):
    def check(*args):
        p = subprocess.run([cli, *args], cwd=copy.parent, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
        require(not p.returncode, "failed snapshot verification")
        return p.stdout.strip()
    if replay:
        check("replay", copy)
    require(check("impact", "--head", "--offline", copy) == head.encode(), "snapshot head mismatch")


def validate_native(native, scope):
    """Validate independent record envelopes without rereading the journal snapshots."""
    require(isinstance(native, dict) and isinstance(native.get("calls"), list)
            and type(native.get("exhaustive")) is bool, "expected a call roster and explicit completeness")
    for section in ("calls", "turns", "plans", "jobs", "results", "legs", "sources", "history",
                    "editions", "deliveries", "registrations", "candidateAncestry", "javaReadback"):
        require(isinstance(native.get(section, []), list)
                and all(isinstance(r, dict) and isinstance(r.get("ref"), str) and r["ref"]
                        for r in native.get(section, [])), "invalid independent evidence")
    if "javaReadback" in native:
        import java_readback
        java_readback.validate(native)
    candidates = set()
    for pin in native.get("candidateAncestry", []):
        require(isinstance(pin.get("candidate"), str) and re.fullmatch("[0-9a-f]{40}", pin["candidate"])
                and re.fullmatch("[0-9a-f]{40}", pin["ref"]) and pin["candidate"] not in candidates
                and "included" in pin and (pin["included"] is None or type(pin["included"]) is bool),
                "invalid or duplicate candidate ancestry")
        candidates.add(pin["candidate"])
    for result in native.get("results", []):
        require("readinessVerdict" not in result or result["readinessVerdict"] in ("ready", "withheld", "none"),
                "invalid readiness verdict")
    for leg in native.get("legs", []):
        require(all(leg["brief"][k] == scope[k] for k in ("briefId", "revision", "definitionSha256")),
                "controller differs from scoped brief")


def load(path, cli):
    """The executable is chosen by the operator, never by the manifest."""
    path = path.absolute()
    external(path.parent)
    private(path.parent)
    manifest = read(path)
    require(manifest["schema"] == "itl-evidence/v1" and isinstance(manifest["scope"], dict)
            and manifest["scope"] and manifest["utc"], "expected a versioned capture and scope")
    require(cli.is_absolute() and cli.is_file() and factory.digest(cli.read_bytes()) == manifest["binary"],
            "supply the pinned, trusted executable")
    require(re.fullmatch("[0-9a-f]{64}", manifest["nativeSha256"]), "missing independent input digest")
    native = read(child(path.parent, manifest["native"]), manifest["nativeSha256"])
    validate_native(native, manifest["scope"])
    histories, rows, sources = [], {}, {}
    history = factory.Events(factory.ROOT, cli, timeout=45)
    for source in manifest["streams"]:
        stream = source["stream"]
        require(stream and stream not in sources and source["utc"]
                and source["status"] in ("verified", "busy", "pending", "denied", "missing", "unavailable")
                and source["priorImports"] in ("known", "excluded", "indeterminate"), "invalid stream boundary")
        sources[stream] = factory.fields(source, "status utc throughUTC head after priorImports role")
        if source["status"] != "verified":
            continue
        copy = child(path.parent, source["copy"])
        private(copy)
        pin = source["head"]
        require(stream == copy.name and re.fullmatch("[0-9a-f]{64}", pin), "invalid stream or head")
        checked_head(cli, copy, pin, replay=True)
        histories.append((stream, history, copy, pin))
        # A complete context can include older registrations, but only the
        # selected suffix establishes new activity at this cut.
        rows[stream] = history.read(at=pin, offline=copy)
        if source.get("after"):
            pages = history.pages(after=source["after"], at=pin, offline=copy)
            present = {r["id"] for page in pages for r in page["events"]}
            for row in rows[stream]:
                if row["id"] not in present:
                    row["_prior"] = True
    require(sources, "no source inventory")
    for section in ("calls", "turns", "plans", "legs"):
        require(all(r.get("stream") in sources for r in native.get(section, [])), "unknown native stream")
    report = dict(schema="itl-coverage/v1", scope=manifest["scope"], utc=manifest["utc"], streams=sources,
                  binary=manifest["binary"], nativeSha256=manifest["nativeSha256"],
                  sources=native.get("sources", []))
    return report, histories, rows, native


def analyze(report, streams, native):
    gaps = {}

    def gap(stream, row):
        gaps[stream, row["id"]] = dict(stream=stream, event=row["id"], source=row["source"], kind=row["kind"])

    chosen, projected = evidence_projection.project(streams, native, gap)
    work = evidence_match.reconcile(chosen, native, gap)
    # A managed brief must not absorb unrelated interactive sessions from
    # the same journal. A standalone report keeps their provenance distinct.
    report["nativeSessions"] = []
    if "legs" not in native:
        import native_session
        for stream, rows in chosen.items():
            sessions = native_session.reports([r for r in rows if not r.get("_prior")],
                                              on_gap=lambda row: gap(stream, row))
            report["nativeSessions"].extend(dict(stream=stream, **s) for s in sessions)
    findings = work["findings"]

    def issue(unit, subject, reason, expected, seen, link, resolve):
        findings.append(dict(unit=unit, subject=subject, reason=reason, expected=expected,
                             observed=seen, firstMissing=link, resolve=resolve))

    for name, item in report["streams"].items():
        if item["status"] != "verified":
            issue("source", name, item["status"], [name], [], "verified copy", "Capture this stream separately.")
    for source in report["sources"]:
        if source.get("status") in ("missing", "unavailable", "denied", "indeterminate"):
            issue("source", source["ref"], source["status"], [source["ref"]], [],
                  "independent record", "Obtain an authorized export with its own cutoff.")
    for session in report["nativeSessions"]:
        for boundary in session["gaps"]:
            issue("native session", session["invocation"], "unknown", [],
                  [dict(stream=session["stream"], event=boundary["event"])],
                  boundary["reason"], "Check the explicit hook identities and the next cut.")
    for row in gaps.values():
        issue("event", row["event"], "invalid", [], [row], row["kind"], "Inspect the rejected row at this head.")
    for leg in projected["controllers"]:
        if leg["state"] == "matched" and leg.get("expectedEnd") and not leg["ended"]:
            issue("leg", leg["expected"], "unknown", [leg["expected"]], [leg],
                  "controller end", "Verify both cutoffs against the independent completion.")
        if recording := leg.get("recording"):
            if recording.get("gap") or (leg["ended"] and not leg["selections"]):
                issue("leg", leg["expected"], "unknown", [leg["expected"]], [leg],
                      recording.get("gap") or "no bound selections",
                      "Check worker capabilities and the controller log before the next launch.")
        if leg["state"] != "matched":
            issue("leg", leg["expected"], leg["state"], [leg["expected"]], [leg],
                  "controller binding", "Check the controller command, brief revision and session.")
    for unit in ("clients", "plans"):
        data = projected[unit]
        for item in data["comparisons"]:
            if item["state"] not in ("matched", "shared fact"):
                issue(data["unit"], item["expected"], item["state"], [item["expected"]], [item],
                      data["unit"], "Check the independent attempt and its scoped inputs.")
        for ref in data["unmatched"]:
            issue(data["unit"], ref["event"], "unmatched", [], [ref], "independent call",
                  "Verify the call against a native record.")
    # A missing match alone says nothing about file access. Only a scoped
    # physical attempt can report a write error, including on a repeated check.
    for unit, attempts, key in (("dispatch", projected["clients"]["observations"], "event"),
                                ("plan", projected["plans"]["operations"], "finish"),
                                ("job", work["observations"], "start")):
        for item in attempts:
            if error := item.get("rosterError"):
                issue("receipt write", item[key], error, [], [dict(stream=item["stream"], event=item[key])],
                      unit, "Check the attempt directory from the observer's environment. Do not rerun the action.")
    for item in projected["clients"]["observations"]:
        if "legs" in native and not item["controllerBound"]:
            issue("turn", item["event"], "unknown", [], [factory.fields(item, "stream event")],
                  "controller selection", "Verify the exact controller input to this attempt.")
        if item.get("streamStatus") == "capture-failed":
            issue("turn", item["event"], "capture-failed", [],
                  [dict(stream=item["stream"], event=item["captureFailure"])],
                  "verified stdout", "Inspect the capture failure. Provisional counts cannot verify tools.")
            continue
        if (item.get("progress") or {}).get("comparison") == "mismatch":
            issue("progress", item["event"], "mismatch", [],
                  [dict(stream=item["stream"], event=item["progress"]["event"])],
                  "provisional totals", "Use the verified stream for tool counts.")
        if not item["binding"] or not item["supplied"] or not item["result"]:
            link = "supply" if not item["supplied"] else "binding" if not item["binding"] else "outcome"
            ended = item["result"] or not item["controllerBound"] or item["controllerEnded"]
            reason = "interrupted" if item["interrupted"] else "unknown" if ended else "pending"
            issue("turn", item["event"], reason, [], [factory.fields(item, "stream event")], link,
                  "Check a later pinned cut. An unfinished turn may still be running.")
    for item in projected["plans"]["operations"]:
        if item["outcome"] == "unconfirmed":
            issue("plan operation", item["event"], "unknown", [], [factory.fields(item, "stream event")],
                  "operation outcome", "Check the next cut for a matching operation result.")
    for item in projected["plans"]["observations"]:
        if not item.get("selection"):
            issue("plan", item["event"], "unknown", [], [factory.fields(item, "stream event")],
                  "turn input", "Look for a bound plan action at the selected registration.")
    for chain in projected["reviews"]:
        if chain["firstMissing"] and not chain.get("inapplicable"):
            issue("review", chain["job"], "unsupported", [chain["receipt"]],
                  [chain["result"]] if chain.get("result") else [], chain["firstMissing"],
                  "Verify the registration, execution and selected review or mark the workflow inapplicable.")
    if "javaReadback" in native:
        verified = {(r["job"], r["receipt"], r["sourceCommit"]) for r in work["results"] if r["state"] == "matched"}
        report["javaReadback"] = []
        for row in native["javaReadback"]:
            if (row["job"], row["receipt"], row["sourceCommit"]) not in verified:
                raise ValueError("Java readback has no matching collector observation")
            report["javaReadback"].append(row)
            if not row["judgments"]:
                issue("Java readback", row["job"], "unavailable", [row["receipt"]], [],
                      "matching published review", "Check the admitted plan, handoff and review at this cut.")
    # Independent exhibits remain inspectable and separate from observations.
    report["native"] = factory.fields(native, "calls turns plans legs registrations editions deliveries manifests")
    for finding in findings:
        refs = [r for r in finding["observed"] if isinstance(r, dict)]
        streams_used = {r["stream"] for r in refs if "stream" in r}
        finding["cutoffs"] = {s: factory.fields(info, "head utc status")
                              for s, info in report["streams"].items() if not streams_used or s in streams_used}
        finding["nativeSha256"] = report.get("nativeSha256")
    report.update(work, **projected, gaps=list(gaps.values()))
    import brief_evidence
    brief_evidence.attach_work(report)
    partial = findings or not work["counts"]["exhaustive"] or any(
        s["priorImports"] == "indeterminate" for s in report["streams"].values())
    report["status"] = "partial" if partial else "reconciled"
    report["reasons"] = dict(Counter(item["reason"] for item in findings))
    return report


def compare(first, later):
    """Keep both answers intact. Use stable scoped identities, never cross-stream time."""
    require(first["scope"] == later["scope"], "different comparison populations")

    def facts(report):
        refs = {}
        for session in report["nativeSessions"]:
            for item in session["events"]:
                refs["native", session["stream"], item["event"]] = session["invocation"]
        for leg in report["controllers"]:
            if leg.get("binding"):
                refs["binding", leg["stream"], leg["binding"]] = leg["expected"]
            if leg.get("end"):
                refs["controllerEnd", leg["stream"], leg["end"]["event"]] = leg["expected"]
            for name in ("results", "cycleDecisions", "compactionPolicy"):
                for item in leg.get(name, []):
                    refs[name, leg["stream"], item["event"]] = leg["expected"]
        for name in ("admissionRefusals", "queue"):
            for item in report.get(name, []):
                refs[name, item["stream"], item["event"]] = item.get("job") or item.get("subject") or "global"
        for item in report.get("commits", []):
            refs["candidate", item["stream"], item["request"]] = item["candidate"]
            for receipt in item["receipts"]:
                refs["writer", receipt["stream"], receipt["event"]] = item["candidate"]
            for assertion in item["assertions"] or ():
                refs["assertion", item["stream"], assertion] = item["candidate"]
        for row in report["observations"]:
            if row.get("start"):
                refs["start", row["stream"], row["start"]] = row["attempt"]
            if row.get("publication") != "unconfirmed":
                refs["call", row["stream"], row["event"]] = row["attempt"]
            for item in row["rows"]:
                refs["resolution", row["stream"], item["event"]] = item["job"]
        for result in report["results"]:
            for ref in result["observed"]:
                refs["result", ref["stream"], ref["event"]] = result["receipt"]
        for unit in ("clients", "plans"):
            for item in report[unit]["observations"]:
                stream = item["stream"]
                refs[unit, stream, item["event"]] = item["event"]
                for field in ("binding", "supplied", "interruption", "result"):
                    value = item.get(field)
                    if value:
                        refs[field, stream, value["event"] if isinstance(value, dict) else value] = item["event"]
                for field in ("policy", "progress"):
                    if event := (item.get(field) or {}).get("event"):
                        refs[field, stream, event] = item["event"]
                if failure := item.get("captureFailure"):
                    refs["capture failure", stream, failure] = item["event"]
                for event in item.get("toolEvents", []):
                    refs["tool", stream, event] = item["event"]
        for item in report["plans"].get("operations", []):
            if not item.get("prior"):
                refs["plan operation", item["stream"], item["event"]] = item["event"]
            if item.get("finish"):
                refs["plan outcome", item["stream"], item["finish"]] = item["event"]
        for row in report["reviews"]:
            if row.get("execution"):
                ref = row["execution"]
                refs["execution", ref["stream"], ref["event"]] = row["receipt"]
            for unit in ("judgments", "accepted"):
                for item in row.get(unit, []):
                    if "stream" in item and "event" in item:
                        refs[unit, item["stream"], item["event"]] = row["receipt"]
        return refs

    def independent(report, *, unmatched):
        known = {r["ref"] for r in report["calls"] if not unmatched or r["state"] != "matched"}
        known.update(ref for r in report["results"] if not unmatched or not r["observed"] for ref in r["refs"])
        for unit in ("clients", "plans"):
            known.update(r["expected"] for r in report[unit]["comparisons"]
                         if not unmatched or r["state"] not in ("matched", "shared fact"))
        known.update(r["ref"] for r in report.get("javaReadback", []))
        for unit in ("deliveries", "editions", "registrations"):
            known.update(r["ref"] for r in report["native"].get(unit, []))
        return known

    before, after = facts(first), facts(later)
    def difference(left, right):
        return [dict(unit=k[0], stream=k[1], event=k[2], subject=left[k]) for k in sorted(left.keys() - right.keys())]
    return dict(schema="itl-coverage-comparison/v1", baseline=first, later=later,
                newlyVisible=difference(after, before), noLongerVisible=difference(before, after),
                independentOnly=sorted(independent(later, unmatched=True)),
                newlyRecovered=sorted(independent(later, unmatched=True) - independent(first, unmatched=False)),
                newIndependentRecords=sorted(independent(later, unmatched=False) - independent(first, unmatched=False)))


def count(n, unit):
    return f"{n} {unit}" + ("" if n == 1 else "s")


def _submission_lines(report):
    # Only a controller-bound selection in the same stream can name a phase.
    phases = {(leg["stream"], leg["binding"]): leg["phase"]
              for leg in report["controllers"] if leg["state"] == "matched"}
    turns = {(t["stream"], t["event"]): phases.get((t["stream"], t.get("legBinding")))
             for t in report["clients"]["observations"] if t.get("controllerBound")}
    for row in report["commits"]:
        phase = turns.get((row["stream"], row["selection"])) or "unknown phase"
        included = (row["ancestry"] or {}).get("included")
        line = {True: "on admitted line", False: "outside admitted line", None: "ancestry unknown"}[included]
        links = row["assertions"]
        link = "unchecked" if links is None else "linked" if links else "unlinked"
        yield (f"  {row['candidate'][:12]} · {phase} submission · {line} · "
               f"writer outcome {row['writer']} · invocation {link}.")


def summary(report):
    c = report["counts"]
    reasons = report["reasons"]
    if report.get("controllers"):
        legs = report["controllers"]
        import brief_evidence
        from client_events import policy_text
        by_leg = brief_evidence.by_leg(report)
        yield f"Managed legs matched {sum(r['state'] == 'matched' for r in legs)} of {len(legs)}."
        for leg in legs:
            if leg["state"] != "matched":
                continue
            results = leg["results"]
            costs = [r["turnUsd"] for r in results if r["turnUsd"] is not None]
            steps = [r["steps"] for r in results if r["steps"] is not None]
            billed = f"${sum(costs):.2f} subtotal for {count(len(costs), 'priced result')}" if costs else "cost unknown"
            measured = f"{count(sum(steps), 'step')} for {count(len(steps), 'measured result')}" if steps else "steps unknown"
            yield (f"  {leg['phase']} · {count(leg['selections'], 'client selection')} · "
                   f"{count(len(results), 'recorded result')} · {billed} · {measured}.")
            markers = (leg.get("recording") or {}).get("workerFeatures")
            if markers:
                missing = sorted(name for name, present in markers.items() if not present)
                yield (f"    Worker source markers · {sum(markers.values())} of {len(markers)} present"
                       + (" · missing " + ", ".join(missing) if missing else "") + ".")
            else:
                yield "    Worker source markers unknown at launch."
            for t in by_leg[leg["stream"], leg["binding"]]:
                cycle = t["cycle"] if t.get("cycle") is not None else "?"
                yield (f"    {t['client']} {t.get('purpose') or 'turn'} {cycle} · "
                       f"{count(t['paired'], 'paired tool')} · {count(len(t['candidates']), 'candidate')} · "
                       f"{count(len(t['work']), 'verified receipt')}.")
                policy = t.get("policy")
                yield "      Launch · " + (policy_text(policy) if policy else "policy unobserved") + "."
                if status := t.get("streamStatus"):
                    yield f"      Claude stream · {status}."
                if progress := t.get("progress"):
                    yield (f"      Provisional · {progress['started']} started · {progress['finished']} finished · "
                           f"{progress['results']} results · {progress['comparison']}.")
            for decision in leg["cycleDecisions"]:
                yield f"    Cycle {decision['cycle']} · {decision['decision']} ({decision['basis']})."
            for policy in leg["compactionPolicy"]:
                yield f"    {policy['requested']} · {policy['outcome']}."
        if changes := report["queue"]:
            counts = Counter(row["scope"] for row in changes)
            yield (f"Queue history for this entry name · {counts['entry']} transitions · "
                   f"{counts['preparation']} preparation observations. Global transitions {counts['global']}.")
        else:
            yield "No accepted queue history for this entry in the selected snapshots."
    if commits := report.get("commits"):
        states = Counter(row["writer"] for row in commits)
        yield (f"{len(commits)} candidate submissions · {states['CommitLanded']} landed directly · "
               f"{states['SubmissionSatisfied']} satisfied · {states['ambiguous']} ambiguous · "
               f"{states['unconfirmed']} without a matching writer outcome.")
        included = sum((row["ancestry"] or {}).get("included") is True for row in commits)
        linked = sum(bool(row["assertions"]) for row in commits)
        checked = sum(row["assertions"] is not None for row in commits)
        yield f"{included} confirmed on the admitted line. Active invocation links on {linked} of {checked} checked."
        yield from _submission_lines(report)
        if suggestions := sum("suggestedLink" in row for row in commits):
            yield f"{count(suggestions, 'link suggestion')} for explicit review in the originating worktree."
    if c["unconfirmedSubmissions"]:
        yield f"{count(c['unconfirmedSubmissions'], 'submission attempt')} without a confirmed return."
    if c["missingCalls"]:
        yield (f"{count(c['knownCalls'], 'submission call')} independently confirmed. "
               f"{c['missingCalls']} missing from ITL. {count(c['writes'], 'write')} and "
               f"{count(c['reuse'], 'reuse')} observed. {count(c['verifiedResults'], 'result')} verified.")
    if reasons.get("conflict") or reasons.get("invalid"):
        yield f"{count(reasons.get('conflict', 0), 'conflict')} and {count(reasons.get('invalid', 0), 'invalid observation')}."
    if any(r["origin"] != "attributed" for r in report["results"]):
        yield "At least one originating turn is unknown or disputed."
    if report["nativeSessions"]:
        import native_session
        yield native_session.counts(report["nativeSessions"])
    clients = report["clients"]
    roster = (f"{count(clients['matchedFacts'], 'matched selection')} from {count(clients['knownCalls'], 'independent attempt')}."
              if clients["knownCalls"] else "No independent client attempt roster.")
    yield (f"{roster} {count(sum(t['paired'] for t in clients['observations']), 'paired tool call')}. "
           f"{count(report['plans']['facts'], 'plan fact')}.")
    if report["plans"].get("knownCalls"):
        yield (f"{count(report['plans']['matchedFacts'], 'matched plan fact')} from "
               f"{count(report['plans']['knownCalls'], 'independent plan call')}.")
    if operations := report["plans"].get("operations"):
        outcomes = Counter(row["outcome"] for row in operations)
        yield (f"{count(report['plans']['observedCalls'], 'plan operation')} started in scope. "
               + ", ".join(f"{n} {state}" for state, n in sorted(outcomes.items())) + ".")
    total = c["totalCalls"] if c["exhaustive"] else "unknown"
    yield (f"Submission total {total}. ITL observed {count(c['observedCalls'], 'call')} and "
           f"{count(c['resolutions'], 'resolution')}. {count(c['jobs'], 'job')}, {count(c['results'], 'result')}.")
    if report["results"]:
        verified = [r for r in report["results"] if r["state"] == "matched"]
        attributed = sum(r["origin"] == "attributed" for r in verified)
        # Never echo arbitrary receipt text. Keep the two common counts
        # visible even when zero and account for every other matched receipt.
        statuses = ("passed", "failed", "error", "timeout", "out-of-memory", "cancelled", "withheld")
        outcomes = Counter(r["status"] if r.get("status") in statuses else "unknown" for r in verified)
        breakdown = " · ".join(f"{outcomes[k]} {k}" for k in (*statuses, "unknown")
                               if outcomes[k] or k in ("passed", "failed"))
        yield (f"{len(verified)} independently matched receipts · {attributed} with a submitting turn · "
               f"{breakdown} · {c['executionRetries']} execution retries.")
        withheld = sum(r.get("readinessVerdict") == "withheld" for r in verified)
        if withheld:
            yield f"Readiness withheld on {count(withheld, 'matched receipt')} included above."
    decisions = sum(len(row.get("decisions", ())) for row in report["results"])
    if decisions or report.get("admissionRefusals"):
        yield (f"Admission history · {len(report['admissionRefusals'])} live refusal observations · "
               f"{decisions} prior decisions in receipts. These counts can overlap.")
    if finishes := report.get("runnerFinishes"):
        matched = sum(bool(row["receipts"]) for row in finishes)
        yield (f"{count(len(finishes), 'runner completion')}. {matched} linked to collected bytes. "
               f"{len(finishes) - matched} without a matching receipt in this interval.")
    if "javaReadback" in report:
        rows = report["javaReadback"]
        checked = [row for row in rows if row["judgments"]]
        yield (f"Separate Java readback · {len(checked)} of {len(rows)} receipts · "
               f"{count(sum(len(r['judgments']) for r in rows), 'reconstructed judgment')}.")
    if report["reviews"]:
        supported = Counter(row["strongest"] for row in report["reviews"])
        yield "Strongest journal evidence per chain · " + ", ".join(f"{n} at {level}" for level, n in supported.items())
    unmatched = Counter(f["unit"] for f in report.get("findings", []) if f["reason"] == "unmatched")
    if jobs := unmatched.pop("job", 0):
        yield f"{count(jobs, 'job')} without a resolved submission in ITL."
    if unmatched:
        labels = {"selection": "client selection", "plan": "plan fact", "call": "submission call"}
        yield "No independent match · " + " · ".join(
            count(n, labels.get(unit, unit)) for unit, n in sorted(unmatched.items())) + "."
    missing = Counter(r["firstMissing"] for r in report["reviews"] if r["firstMissing"] and not r.get("inapplicable"))
    if missing:
        yield "First missing review evidence in ITL · " + " · ".join(
            f"{stage} ({count(n, 'chain')})" for stage, n in sorted(missing.items())) + "."
    writes = Counter((f["firstMissing"], f["reason"]) for f in report.get("findings", [])
                     if f["unit"] == "receipt write")
    if writes:
        yield "Independent receipt writes · " + " · ".join(
            f"{n} {unit} {reason}" for (unit, reason), n in sorted(writes.items())) + "."
    yield report["status"].capitalize() + "".join(f" · {n} {k}" for k, n in reasons.items())


def build(paths, cli, out, *, rules=None, previous=None):
    """Publish the report and its tag file only after rechecking the immutable inputs."""
    out = out.absolute()
    external(out)
    inputs = [load(p, cli) for p in paths]
    require(not out.exists() and not out.is_symlink() and out.resolve() == out
            and not out.is_relative_to(factory.ROOT), "choose a new private folder outside the checkout")
    for path in paths:
        require(not out.is_relative_to(path.absolute().parent), "keep reports separate from source captures")
    import brief_evidence
    reports = []
    for report, histories, rows, native in inputs:
        reports.append(analyze(report, rows, native))
        brief_evidence.assertions(report, histories)
    if len(inputs) == 2:
        first = reports[0]["streams"]
        for stream, history, copy, head in inputs[-1][1]:
            old = first.get(stream, {})
            if old.get("status") == "verified":
                require(old.get("after") == reports[-1]["streams"][stream].get("after"),
                        "inconsistent lower bound")
                history.changes(after=old["head"], at=head, offline=copy, groups=1)
        answer = compare(*reports)
    else:
        answer = reports[0]
    with tempfile.TemporaryDirectory(prefix=".coverage-", dir=out.parent) as temp:
        folder = Path(temp)
        tags = folder / "tags.json"
        if inputs[-1][1]:
            if previous:
                raw = _read_bytes(previous.absolute())
                fd = os.open(tags, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as target:
                    os.fchmod(fd, 0o600)
                    target.write(raw)
            state = evidence_tags.update(tags, inputs[-1][1], rules=rules)
            reports[-1]["tags"] = dict(file=tags.name, scope="whole snapshots", sha256=state["sha256"],
                                       counts=dict(Counter(t["tag"] for t in state["tags"])))
        for _, histories, _, _ in inputs:
            for _, _, copy, head in histories:
                checked_head(cli, copy, head)
        lines = list(summary(reports[-1]))
        if len(inputs) == 2:
            lines.append(f"{len(answer['newlyVisible'])} newly visible records. "
                         f"{len(answer['independentOnly'])} independent-only references.")
        (folder / "report.json").write_text(json.dumps(answer, indent=2, sort_keys=True, allow_nan=False) + "\n")
        (folder / "summary.txt").write_text("\n".join(lines) + "\n")
        for file in folder.iterdir():
            file.chmod(0o600)
        folder.rename(out)
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("report", "compare"):
        action = actions.add_parser(name)
        action.add_argument("--itl", required=True, type=Path, help="trusted absolute path to the pinned itl")
        action.add_argument("--out", required=True, type=Path, help="new private folder for summary, JSON and tags")
        action.add_argument("--rules", type=Path)
        action.add_argument("--previous-tags", type=Path)
        if name == "report":
            action.add_argument("--manifest", required=True, type=Path)
        else:
            action.add_argument("--baseline", type=Path, required=True)
            action.add_argument("--later", type=Path, required=True)
    args = parser.parse_args()
    paths = [args.manifest] if args.action == "report" else [args.baseline, args.later]
    try:
        lines = build(paths, args.itl, args.out, rules=args.rules, previous=args.previous_tags)
    except evidence_tags.TagError as exc:
        parser.exit(1, f"Coverage tags unavailable. {exc}.\n")
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        # Neither native data nor diagnostics from the recorder belong on a public terminal.
        parser.exit(1, f"Coverage unavailable ({type(exc).__name__}). Check the private inputs and pins.\n")
    print(*lines, sep="\n")


if __name__ == "__main__":
    main()
