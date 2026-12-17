#!/usr/bin/env python3
"""Review factory admissions, budgets, phase launches and session handovers without dispatching work."""
import argparse
import json
import re
from pathlib import Path
import subprocess
import sys
import time

from loop_review import PORTABLE, bundle, digest, edits, encode, engine, files, timing


def parser():
    """Build all command parsers for scripts and interactive help."""
    return _parser(None)


def _parser(selected):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = cli.add_subparsers(dest="command", required=True)

    def requested(name):
        # Keep the full list for argparse's diagnostics. Only an exact
        # command at argv[1] can use the shorter path. Imports stay static.
        if selected is None or name == selected:
            return name
        commands.add_parser(name, allow_abbrev=False)
        return None

    def bind(command, handler):
        # The public parser returns plain script arguments as before.
        if selected is not None:
            command.set_defaults(handler=handler)

    def register(name, adapter, *, direct=False):
        command = commands.add_parser(name, help=adapter.__doc__, allow_abbrev=False)
        adapter.arguments(command)
        bind(command, adapter.run if direct else lambda args: adapter.run(args, offline))
        return command

    if name := requested("series"):
        from loop_review import series
        register(name, series)
    if name := requested("select"):
        from loop_review import selection
        register(name, selection, direct=True)
    demo = commands.add_parser("demo", help="follow a runner fix across eight recorded fixture jobs", allow_abbrev=False)
    demo.add_argument("--html", type=Path, help="write an interactive offline walkthrough to a new file")
    if name := requested("tour"):
        from loop_review import tour
        register(name, tour)
    if name := requested("window"):
        from loop_review import window
        register(name, window)
    if name := requested("model-budget"):
        from loop_review import meter
        register(name, meter)
    if name := requested("paths"):
        from loop_review import paths
        register(name, paths)
    if name := requested("fork"):
        from loop_review import proof_fork
        register(name, proof_fork)
    if name := requested("consequences"):
        from loop_review import consequences
        register(name, consequences)
    if name := requested("controls"):
        from loop_review import controls
        control = register(name, controls)
        control.add_argument("--focus", type=Path, help="review a one-question fork. With --record alone, run the locally generated rule")
    if name := requested("control-cases"):
        from loop_review import control_cases
        register(name, control_cases)
    if name := requested("claims"):
        from loop_review import claims
        register(name, claims)
    if name := requested("turns"):
        from loop_review import turns
        register(name, turns)
    if name := requested("impact"):
        from loop_review import impact
        register(name, impact)
    if name := requested("review"):
        from loop_review import proposal
        register(name, proposal)
    if name := requested("audit-runner"):
        from loop_review import audit_runner
        register(name, audit_runner)
    call = commands.add_parser("check-call", help="repeat a runner or publisher regression", allow_abbrev=False)
    call.add_argument("case", type=Path, help="regression from audit-runner --save-call or control-cases")
    call.add_argument("--expect", required=True, help="trusted digest of the saved call")
    if not PORTABLE:
        call.add_argument("--source", type=Path, help="run a trusted local finite_review.py on the saved publisher cases")
        if name := requested("propose"):
            from loop_review import proposal_writer
            register(name, proposal_writer, direct=True)
        if name := requested("repair"):
            from loop_review import proposal_writer
            repair = commands.add_parser(name, allow_abbrev=False,
                                         help="test corrections against a signed review and later worker discrepancies")
            proposal_writer.repair_arguments(repair)
            bind(repair, proposal_writer.repair_run)
        if name := requested("combine"):
            from loop_review import proposal_writer
            combine = commands.add_parser(name, allow_abbrev=False,
                                          help="check two witnessed rules together and recover unsupported warnings")
            proposal_writer.combine_arguments(combine)
            bind(combine, proposal_writer.combine)
        if name := requested("publisher"):
            from loop_review import control_patch
            register(name, control_patch)
        if name := requested("draft-patch"):
            from loop_review import review_patch
            register(name, review_patch, direct=True)
        if name := requested("rehearse-inbox"):
            from loop_review.quorum import rehearse
            register(name, rehearse, direct=True)
        witness = commands.add_parser("witness", help="observe local runner answers under a fresh signing key", allow_abbrev=False)
        witness.add_argument("challenge", type=Path)
        witness.add_argument("--candidate", nargs=2, action="append", required=True, metavar=("PYZ", "SHA256"),
                             help="trusted reader and its independently checked digest, in order (repeatable)")
        witness.add_argument("--out", type=Path, required=True, help="private signed exchange journal")
        reader = commands.add_parser("reader", help="build the offline Python reader from the local checkout")
        reader.add_argument("out", type=Path)
        reader.add_argument("--runner-time", type=Path, help="include a trusted replacement jobs/runner_time.py as executable code")
        capture = commands.add_parser("capture", help="import committed specifications and collector receipts")
        capture.add_argument("history", type=Path)
        capture.add_argument("--rev", help="commit or branch (defaults to the committed workspace parent)")
        capture.add_argument("--inbox-audit", type=Path, help="account for every notification in a separate private JSON file")
        phases = commands.add_parser("phases", help="fork a recorded proof phase at an input change", allow_abbrev=False)
        phases.add_argument("--rev", required=True, help="exact commit carrying proof phase events")
        phases.add_argument("--stage", choices=["generate", "setup", "domain"], help="stage for the effort change")
        phases.add_argument("--effort", help="proposed effort for the selected stage")
        phases.add_argument("--generation", help="focus on one generation and restrict changes to it")
        phases.add_argument("--brief", type=Path, help="compare a replacement frozen brief for this generation")
        phases.add_argument("--expect", metavar="SHA256", help="require this digest of the complete phase report")
        phases.add_argument("--html", type=Path, help="write a standalone interactive phase review")
        phases.add_argument("--json", action="store_true", help="show each input and the first unsupported decision")
        branch = commands.add_parser("branch", help="draft, check or return a fresh test at one changed request", allow_abbrev=False)
        branch.add_argument("receipt", type=Path, help="time receipt or signed question review to verify against Git")
        branch.add_argument("--expect", help="use a signed question review with this exact SHA-256")
        branch.add_argument("--attempt", type=int, help="implementation in the signed review")
        branch.add_argument("--pick", type=Path, help="test a request from this budget choice on the signed parent")
        pick = branch.add_mutually_exclusive_group(required=True)
        pick.add_argument("--job", help="historical job ID")
        pick.add_argument("--question", help="one OWNER/REPO#PR@ASSESSMENT:ID with a single changed input")
        branch.add_argument("--result", help="return a fresh test observation by job ID")
        collection = branch.add_mutually_exclusive_group()
        collection.add_argument("--rev", help="exact commit with the collected result and its log")
        collection.add_argument("--wait", type=int, metavar="SECONDS",
                                help="find the receipt on the writer or checkout line, optionally waiting for collection")
        target = branch.add_mutually_exclusive_group(required=True)
        target.add_argument("--out", type=Path, help="write the submission draft or observation outside the checkout")
        target.add_argument("--check-job", type=Path, help="compare a draft or job declaration with the reviewed request")
        pack = commands.add_parser("pack", help="sign a review with job identities withheld", allow_abbrev=False)
        pack.add_argument("history", type=Path)
        pack.add_argument("receipt", type=Path)
        pack.add_argument("package", type=Path)
        pack.add_argument("--private", type=Path, required=True, help="separate, private file for later openings")
        pack.add_argument("--index", type=Path, help="also sign a separate index for selective disclosure")
        pack.add_argument("--promotion", help="compare against the local promotion tag at this exact commit")
    answer = commands.add_parser("answer", help="apply this runner's time rules to projected inputs", allow_abbrev=False)
    answer.add_argument("questions", type=Path)
    answer.add_argument("--out", type=Path, required=True, help="write the answers for a separate baseline reader")
    sim = commands.add_parser("simulate", help="check worker decisions and recovery", allow_abbrev=False)
    mode = sim.add_mutually_exclusive_group()
    if not PORTABLE:
        mode.add_argument("--workflows", action="store_true", help="replay the isolated workflow corpus and watcher exits")
        sim.add_argument("--recovery", action="store_true", help="only the five setup cases with --workflows")
        mode.add_argument("--failures", action="store_true", help="exercise interrupted delivery in the Rust engine")
        sim.add_argument("--every-batch", action="store_true",
                         help="interrupt the worker and its replacement in every batch with --failures")
        sim.add_argument("--inbox", type=Path, help="use a signed review for --failures instead of generated observations")
        sim.add_argument("--publisher", help="required publisher fingerprint for --inbox")
        sim.add_argument("--engine-journal", type=Path, help="require all simulated deliveries to reproduce these frames")
        sim.add_argument("--receipt", type=Path, help="use a reviewed proposal for the signed inbox")
        sim.add_argument("--batch", type=int, help="requests in each delivery batch for --failures (default 16)")
        sim.add_argument("--save-cut", type=Path, help="save the selected interruption of the signed inbox")
        sim.add_argument("--save-repair", type=Path, help="save the first repair of that issue with --every-batch")
        sim.add_argument("--out", type=Path, help="save the recovered simulated inbox journal")
    mode.add_argument("--capacity-forks", action="store_true", help="test counterproposals against hidden reservations")
    mode.add_argument("--capacity", action="store_true", help="include CPU, memory and early reservations")
    sim.add_argument("--seed", type=int, help="seed for generated cases (default 42)")
    sim.add_argument("--runs", type=int, help="number of generated schedules or interruptions (default 500)")
    sim.add_argument("--expect", metavar="SHA256", help="require this simulation report digest")
    sim.add_argument("--json", action="store_true", help="print simulation counts and source digests")
    if name := requested("capacity"):
        from loop_review import capacity_cli
        register(name, capacity_cli)
    workers = commands.add_parser("workers", help="check a worker ceiling at recorded admissions", allow_abbrev=False)
    workers.add_argument("history", type=Path, help="private history from admissions --save")
    workers.add_argument("--limit", required=True, type=int, help="proposed maximum concurrent workers")
    workers.add_argument("--allow", action="append", choices=("all", *engine.PURPOSES), help="intended changed purposes")
    workers.add_argument("--job", help="show the job, its peers and any unresolved simultaneous starts")
    workers.add_argument("--expect", metavar="SHA256", help="require this worker report digest")
    workers.add_argument("--json", action="store_true", help="print all decisions and group bounds")
    workers.add_argument("--check", action="store_true", help="fail on an established change outside declared purposes")
    workers.add_argument("--html", type=Path, help="chart this limit with alternative ceilings offline")
    if not PORTABLE:
        workers.add_argument("--package", type=Path, help="save the chart, reader and private history together")
    gate = commands.add_parser("admissions", help="review explicit job prerequisites at admission", allow_abbrev=False)
    gate.add_argument("history", type=Path, nargs="?" if not PORTABLE else None)
    if not PORTABLE:
        gate.add_argument("--rev", help="exact commit to import instead of a portable history")
        gate.add_argument("--promotion", help="check imported files against this locally promoted commit")
        gate.add_argument("--save", type=Path, help="save a private history from Git")
        gate.add_argument("--package", type=Path, help="make a private ZIP with the history, reader and HTML")
    gate.add_argument("--collect-before", choices=("all", *engine.PURPOSES), help="require collected passes for these consumers")
    gate.add_argument("--allow", action="append", choices=("all", *engine.PURPOSES), help="intended changed consumer purposes")
    gate.add_argument("--at", metavar="JOB", help="apply the gate from this job's admission second")
    gate.add_argument("--cutovers", action="store_true", help="compare every distinct recorded admission as a start time")
    gate.add_argument("--losses", choices=("result", "index"), help="simulate losing one result or shared index at a time")
    gate.add_argument("--keep-job", action="append", metavar="JOB", help="keep the original gate for this consumer")
    gate.add_argument("--time-review", type=Path, help="also evaluate the effects of this time review on the same jobs")
    gate.add_argument("--protect-time", action="store_true", help="derive gate exceptions needed to retain time changes")
    gate.add_argument("--expect", metavar="SHA256", help="require this admission report digest")
    gate.add_argument("--html", type=Path, help="save an interactive comparison with alternative gates")
    gate.add_argument("--focus", metavar="JOB", help="open a job in the browser or inspect a --losses source")
    gate.add_argument("--json", action="store_true", help="print the report with its evidence")
    gate.add_argument("--check", action="store_true", help="fail on surprises or unsupported time changes")
    case = commands.add_parser("check-sessions", help="check recorded expectations against this reader", allow_abbrev=False)
    case.add_argument("case", type=Path, help="reviewed regression case")
    case.add_argument("--history", type=Path, required=PORTABLE, help="use a portable history instead of the checkout journal")
    case.add_argument("--expect", metavar="SHA256", help="require this digest of the case")
    case.add_argument("--json", action="store_true", help="show all differences, code versions and counts")
    case.add_argument("--worker", type=Path, help="also reproduce the response in a worker observation")
    case.add_argument("--expect-worker", metavar="SHA256", help="require this digest of the worker observation")
    if not PORTABLE:
        case.add_argument("--collect", nargs=2, metavar=("JOB", "COMMIT"),
                          help="rebuild a worker observation from a collected test and its source")
        case.add_argument("--save-worker", type=Path, help="save the verified observation from --collect")
    sessions = commands.add_parser("sessions", help="replay and fork the watcher's session handovers", allow_abbrev=False)
    sessions.add_argument("history", type=Path, nargs="?" if not PORTABLE else None)
    if not PORTABLE:
        sessions.add_argument("--rev", help="import the queue journal from an exact commit")
        sessions.add_argument("--save", type=Path, help="save the private history imported with --rev")
    sessions.add_argument("--threshold", type=int, help="proposed compaction threshold in tokens")
    sessions.add_argument("--ranges", nargs=2, type=int, metavar=("LOW", "HIGH"),
                          help="compare every integer threshold in an inclusive interval, select one with --threshold")
    sessions.add_argument("--expect-ranges", metavar="SHA256", help="require this digest of all threshold ranges")
    sessions.add_argument("--phase", choices=("review", "domain", "all"), help="which labelled starts to change (default review)")
    sessions.add_argument("--at", type=int, help="first start to apply the change at, by journal position")
    sessions.add_argument("--allow", choices=("review", "domain", "all"), help="which changed handovers are intended")
    sessions.add_argument("--jobs", type=Path, nargs=2, metavar=("HISTORY", "RECEIPT"),
                          help="trace this branch into a time review at the same revision")
    sessions.add_argument("--through", type=int, help="last journal event to process, inclusive")
    sessions.add_argument("--snapshot", type=Path, help="save replay state through the last processed event")
    sessions.add_argument("--resume", type=Path, help="continue a compatible snapshot")
    sessions.add_argument("--pin", metavar="SHA256", help="trusted snapshot digest for --resume")
    sessions.add_argument("--audit", action="store_true", help="check a restart or all threshold ranges against full replay")
    sessions.add_argument("--expect", metavar="SHA256", help="require this digest of the complete report")
    sessions.add_argument("--html", type=Path, help="open the branch and alternative thresholds offline")
    sessions.add_argument("--save-case", type=Path, help="save expectations for check-sessions")
    sessions.add_argument("--json", action="store_true", help="show decisions and their dependencies")
    sessions.add_argument("--check", action="store_true", help="fail on surprises or a blocked job policy change")
    disclose = commands.add_parser("disclose", help="open one numbered job in a separate local file", allow_abbrev=False)
    disclose.add_argument("package", type=Path)
    disclose.add_argument("history", type=Path)
    disclose.add_argument("--private", type=Path, required=True)
    disclose.add_argument("--job", required=True, metavar="job-NNNNNN")
    disclose.add_argument("--out", type=Path, required=True)
    recheck = commands.add_parser("recheck", help="carry a review to a second capture and inspect the additions",
                                  allow_abbrev=False)
    recheck.add_argument("before", type=Path, help="original private history")
    recheck.add_argument("receipt", type=Path, help="saved review on the original history")
    recheck.add_argument("after", type=Path, help="new private history")
    recheck.add_argument("--expect", metavar="SHA256", help="require this digest for the new history")
    transfer = recheck.add_mutually_exclusive_group()
    transfer.add_argument("--save-update", type=Path, help="save only changed history inputs for another reader")
    transfer.add_argument("--from-update", action="store_true", help="the last input is an update, requires --expect")
    recheck.add_argument("--restore", type=Path, help="write the full target history after checking an update")
    recheck.add_argument("--json", action="store_true", help="show both receipts and changes by ID")
    recheck.add_argument("--save", type=Path, help="write the review on the new history")
    recheck.add_argument("--html", type=Path, help="open the changes on the new history in a standalone report")
    recheck.add_argument("--check", action="store_true",
                         help="fail on surprises, missing jobs, lost coverage or new passing crossings")
    for command, help_text in (("replay", "check recorded decisions against the pinned time rules"),
                               ("diff", "compare a proposed rule with reproduced decisions"),
                               ("verify", "reproduce a saved review or a signed package")):
        p = commands.add_parser(command, help=help_text, allow_abbrev=False)
        if command == "verify":
            p.add_argument("history", type=Path, nargs="?", help="history or signed package for a separate receipt")
        else:
            p.add_argument("history", type=Path)
        p.add_argument("--expect", metavar="SHA256", help="require a separately supplied history digest")
        p.add_argument("--json", action="store_true", help="print the full deterministic report")
        p.add_argument("--job", help="print a single job's decision and evidence as JSON")
        p.add_argument("--html", type=Path, help="write a standalone interactive review")
        if command == "verify":
            p.add_argument("receipt", type=Path, help="receipt or standalone signed package")
            p.add_argument("--challenge", type=Path, help="bind projected time questions to this exact review")
            p.add_argument("--witness", type=Path, help="verify the recorded runner exchanges on this review")
            p.add_argument("--expect-witness", metavar="SHA256", help="required witness key fingerprint")
            p.add_argument("--attempt", type=int, help="focus the implementation check on this one-based registered attempt")
            p.add_argument("--expect-program", metavar="SHA256", help="require this digest of the selected program")
            p.add_argument("--questions", type=Path, help="export distinct time rule inputs for a candidate runner")
            p.add_argument("--draft-rule", type=Path, help="write a proposed runner_time.py from a clean purpose rule")
            p.add_argument("--answers", type=Path, help="compare a separate runner's answers with this review")
            p.add_argument("--check-runner", action="store_true", help="compute answers with this reader’s own runner code")
            p.add_argument("--expect-answers", metavar="SHA256", help="require this digest of the answer file")
            p.add_argument("--inbox-journal", type=Path, help="replay shadow inbox deliveries on a numbered review")
            p.add_argument("--engine-journal", type=Path, help="also check the native frames for these inbox events")
            p.add_argument("--from-journal", type=Path, help="also require this earlier prefix and all its outputs")
            p.add_argument("--expect-journal", metavar="SHA256", help="require this digest of the inbox journal")
            p.add_argument("--branch", type=Path, help="attach a separately executed test observation")
            p.add_argument("--expect-branch", help="require this SHA-256 for the attached observation")
            p.set_defaults(against_git=False, restore=None)
            if not PORTABLE:
                p.add_argument("--against-git", action="store_true", help="also rebuild the history from the recorded commit")
                p.add_argument("--restore", type=Path, help="with --against-git, save a package proposal with original job IDs")
        p.add_argument("--save", type=Path, help="write a reproducible review receipt")
        if command in ("diff", "verify"):
            from loop_review import assessment
            p.add_argument("--assessment", type=Path, help="write a reader-bound assessment of worker time requests and warnings")
            p.add_argument("--expect-assessment", metavar="SHA256", help="require this exact assessment and interpretation")
            p.add_argument("--require", action="append", choices=assessment.QUESTIONS,
                           help="require this property of the whole time comparison (repeatable)")
            p.add_argument("--progress", action="store_true", help="compare stall decisions on recorded polls and step clocks")
            p.add_argument("--draft-preview", type=Path, help="write inactive runner observation settings for an earlier rule")
            p.add_argument("--publisher", help="require this SHA-256 fingerprint of the package signer")
            p.add_argument("--open", action="append", type=Path, help="verify and display a separate job opening (repeatable)")
            p.add_argument("--check", action="store_true", help="also exit 1 for unexpected differences or a failed test branch")
        if command == "diff":
            p.add_argument("--from-review", type=Path, help="verify and inherit an earlier proposal")
            p.add_argument("--sweep", type=Path, help="compare a JSON array of time policies on the same parent")
            p.add_argument("--expect-sweep", metavar="SHA256", help="require this digest of all policy comparisons")
            p.add_argument("--select", type=int, help="open one alternative by its one-based position in --sweep")
            p.add_argument("--reset", action="append", choices=("keep", "keep-job", "allow"),
                           help="clear this inherited list before applying edits (repeatable)")
            p.add_argument("--multiplier", type=float, help="multiple of the duration estimate (default 4)")
            p.add_argument("--floor", type=float, help="minimum default timeout in seconds (default 300)")
            p.add_argument("--warning", type=float, help="warn above this ratio to estimate (default 2)")
            p.add_argument("--keep", action="append", choices=engine.PURPOSES,
                           help="retain baseline rules for this purpose (repeatable)")
            p.add_argument("--keep-job", dest="keepJobs", action="append", metavar="ID",
                           help="retain baseline at this decision (repeatable)")
            p.add_argument("--allow", action="append", choices=(*engine.PURPOSES, "all"),
                           help="declare intended changes by purpose (repeatable, default none)")
            p.add_argument("--by-purpose", action="store_true", help="extend named exceptions to their recorded purposes")
            p.add_argument("--patch", type=Path, help="apply exceptions from the parent review or selection")
            p.add_argument("--expect-patch", metavar="SHA256", help="require this digest of the complete patch file")
    return cli


def proposal(args, history, sha, parent=None, *, package=None):
    if args.expect_patch is not None and not args.patch:
        raise ValueError("--expect-patch requires --patch")
    if args.from_review:
        parent = files.verify(args.from_review, history, sha)
    changes = args.reset or any(getattr(args, k) is not None for k in engine.DEFAULT)
    if args.sweep:
        from loop_review import budget_forks
        if args.by_purpose or args.patch or changes:
            raise ValueError("put each edit in the sweep including any exception and intent lists")
        if args.select is None and (args.job or args.html or args.save or args.draft_preview or args.open):
            raise ValueError("use --select N for a full review, openings, a draft or a saved receipt")
        return budget_forks.choose(history, sha, parent, args.sweep, args.select, args.expect_sweep, progress=args.progress)
    if args.select is not None or args.expect_sweep is not None:
        raise ValueError("--select and --expect-sweep require --sweep")
    if args.by_purpose:
        if not parent or args.patch or changes:
            raise ValueError("--by-purpose needs a parent review and no other policy edits")
        return files.review(history, sha, edits.by_purpose(parent), parent)
    if args.patch:
        if not parent or changes:
            raise ValueError("a patch needs its parent package or --from-review and no other policy edits")
        policy, preview = edits.read(args.patch, parent, package=package, publisher=args.publisher,
                                     pin=args.expect_patch)
        if policy == parent["policy"]:
            raise ValueError("empty exception proposal")
        report = files.review(history, sha, policy, parent)
        edits.check(report, preview)
        return report
    previous = parent["policy"] if parent else engine.DEFAULT
    result = {}
    clear = {"keepJobs" if key == "keep-job" else key for key in args.reset or ()}
    for k, old in previous.items():
        new = getattr(args, k)
        if k in clear:
            old = []
        if k in ("keep", "keepJobs"):
            result[k] = sorted(set(old + (new or [])))
        elif k == "allow":
            result[k] = sorted(set(new)) if new else old
        else:
            result[k] = old if new is None else new
    if result == previous:
        raise ValueError("specify a policy change or a new exception")
    return files.review(history, sha, result, parent)


def describe(report, evidence=None):
    s = report["summary"]
    print(f"History {report['historySha256']} at {report['revision']}")
    if evidence:
        state = "pinned" if evidence["pinned"] else "key not pinned"
        print(f"Signed import · {evidence['publisher']} ({state}) · {len(evidence['opened'])} of {s['total']:,} identities open")
        if evidence["signedReportSha256"] != edits.identity(report)["parentReportSha256"]:
            print("Local proposal on signed inputs. The publisher did not sign this fork.")
        print("Publisher attests to the import only. Worker results are recorded observations.")
        if evidence["promotion"]:
            tag = evidence["promotion"]
            print(f"Promotion {tag['commit']} · {len(tag['matches']):,} matching jobs · "
                  f"{len(tag['queueMatches']):,} with queue evidence · default run {tag['defaultRun']}")
        for alias, item in evidence["opened"].items():
            print("Opened", alias, "·", item["fact"]["id"])
    print(f"Baseline matched {s['plans']:,} job budgets, {s['warnings']:,} warning decisions and "
          f"{s['journals']:,} step progress journals.")
    if not evidence:
        print(f"{s['linkedBriefs']:,} jobs linked to a brief.")
    print(f"Assessed {s['assessed']:,}/{s['total']:,} jobs · {s['preserved']:,} preserved · {s['intended']:,} intended · "
          f"{s['unexpected']:,} unexpected · {s['unknown']:,} unknown · {s['violations']:,} baseline violations")
    partial = [row for row in report["rows"] if row.get("warningGap") and row["outcome"] != "unknown"]
    if partial:
        print(f"  {len(partial):,} assessed job budgets lack warning evidence · first {partial[0]['id']}")
    for reason, count in sorted(s["gaps"].items()):
        print(f"  {count:,} {reason}")
    if s["sourceGaps"]:
        print(f"  {s['sourceGaps']} source audit gaps")
    if inbox := report.get("inbox"):
        print(f"Inbox · {inbox['linked']:,} linked · flags changed for {inbox['changed']} · {inbox['open']} open · "
              f"{s['total']-inbox['linked']:,} without linked notifications")
        if inbox["first"]:
            print("First flag change ·", inbox["first"])
    if branch := report.get("fork"):
        print(f"Fork restored {len(branch['restored']):,} decisions to baseline and covered "
              f"{len(branch['coveredCrossings']):,} previous crossings ({branch['coveredPasses']:,} passes). "
              f"{len(branch['introducedCrossings']):,} new crossings.")
    if s["first"]:
        first = next(row for row in report["rows"] if row["id"] == s["first"])
        print(f"First difference in job ID order · {first['id']} ({first['purpose']})")
        if first["open"]:
            print(f"  Stall threshold {first['before']['timeout']:g}s → {first['after']['timeout']:g}s")
        else:
            print(" ", first["reason"])
    if s["firstUnexpected"] and s["firstUnexpected"] != s["first"]:
        print("First unexpected difference ·", s["firstUnexpected"])
    if s["open"]:
        print(f"{s['changedSteps']:,}/{s['steps']:,} recorded step thresholds changed. "
              f"{s['crossings']:,} jobs newly crossed one, including {s['crossingPasses']:,} historical passes.")
        if s["firstCrossing"]:
            print("First crossing ·", s["firstCrossing"])
        print(f"{s['open']:,} changed requests have no supported outcome. "
              f"Original elapsed time totaled {s['historicalSeconds']/3600:,.2f} job hours ({s['missingWall']} unknown).")
        print("Crossing a threshold starts stall checks. Cancellation, retries, cost and queue effects remain unknown.")


def offline(event, args):
    # A regression tripwire for this interpreter. No worker, plugin, shell or model adapter is needed.
    if event.startswith(("subprocess.", "socket.", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.system")):
        raise RuntimeError(f"external action during offline replay: {event}")


def source(revision, promotion=None):
    from loop_review import inbox_capture, published
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("expected an exact source commit")
    history, inbox, coverage = inbox_capture.at(revision)
    inbox_capture.describe(coverage)
    record = published.attest(history, promotion) if promotion else None
    return history, inbox, record


def pack(args):
    if args.private.resolve() == args.package.resolve():
        raise ValueError("the private file must be separate from the package")
    if args.index and args.index.resolve() in (args.private.resolve(), args.package.resolve()):
        raise ValueError("the index needs its own file")
    history, sha = files.load(args.history)
    original, inbox, record = source(history["revision"], args.promotion)
    if digest(encode(original)) != sha:
        raise ValueError("history differs from pinned Git tree")
    sys.addaudithook(offline)
    receipt = json.loads(args.receipt.read_bytes())
    package, private, index = bundle.seal_receipt(original, receipt, inbox, record, indexed=bool(args.index))
    shared, evidence = bundle.inspect(package)
    files.put(args.private, encode(private) + b"\n")
    files.put(args.package, encode(package) + b"\n")
    if args.index:
        files.put(args.index, encode(index) + b"\n")
    print(f"Signed {len(shared['rows']):,} jobs. Publisher fingerprint {evidence['publisher']}")
    print("Keep the private file and original history separate. Anyone with the source revision can recover "
          "every job name in order. Timings can also identify jobs.")


def signed_review(args, package, receipt):
    history = package["history"]
    sha = package["body"]["review"]["historySha256"]
    if args.expect and args.expect != sha:
        raise ValueError("projected history differs from supplied pin")
    if getattr(args, "against_git", False):
        bundle.authenticate(package, args.publisher)
        promoted = history.get("promotion") or {}
        original = source(history["revision"], promoted.get("commit"))
    sys.addaudithook(offline)
    signed, evidence = bundle.inspect(package, [bundle.read(p) for p in args.open or []], args.publisher)
    if args.command == "diff":
        report = proposal(args, history, sha, signed, package=package)
    elif receipt:
        report = files.verify(receipt, history, sha)
    else:
        report = signed
    if getattr(args, "against_git", False):
        restored = bundle.reconcile(package, evidence, report, *original)
        if args.restore:
            files.put(args.restore, encode(files.receipt(restored)) + b"\n")
        print("Reproduced the import and checked each opening against Git.", file=sys.stderr)
    return report, evidence, None


def attached(args, report):
    from loop_review import observation
    packet, _ = files.read(args.branch, args.expect_branch)
    key, = packet["links"]["jobs"]
    row = next((r for r in report["rows"] if r["id"] == key), None)
    if not row or not row["open"]:
        raise ValueError("branch needs its original changed request")
    if args.job and args.job != key:
        raise ValueError("branch belongs to a different job")
    saved = files.receipt(report)
    observation.check(packet, saved, row)
    if args.against_git:
        from loop_review import branch, capture
        job, _, _ = branch.recorded(capture.LocalTree(capture.ROOT, report["revision"]), key)
        rebuilt = branch.from_git(packet["revision"], saved, row, job, packet["fact"]["id"])
        if encode(packet) != encode(rebuilt):
            raise ValueError("branch observation differs from pinned Git result")
    return packet


def evaluate(args):
    """Keep the original script interface for callers that need just the review."""
    return _evaluate(args)[:3]


def _evaluate(args):
    if getattr(args, "expect_branch", None) and not args.branch:
        raise ValueError("--expect-branch needs --branch")
    if getattr(args, "restore", None) and not args.against_git:
        raise ValueError("--restore requires a signed package and --against-git")
    if args.command in ("verify", "diff"):
        path = args.history or args.receipt
        with path.open("rb") as stream:
            json_input = stream.read(1) == b"{"
        if json_input:
            document = bundle.read(path)
            if "body" in document:
                if getattr(args, "branch", None):
                    raise ValueError("attach a fresh branch to the review with original job identities")
                receipt = args.receipt if args.command == "verify" and args.history else None
                return (*signed_review(args, document, receipt), document)
        if args.open or args.publisher or getattr(args, "restore", None):
            raise ValueError("these options require a signed review package")
    if args.command == "verify" and args.against_git:
        from loop_review import capture
        revision = json.loads(args.receipt.read_bytes())["revision"]
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("expected an exact source commit")
        history = capture.at(revision)
        sha = digest(encode(history))
        if args.history:
            files.load(args.history, sha)
        if args.expect and args.expect != sha:
            raise ValueError("source history differs from supplied pin")
        print("Rebuilt from the pinned Git tree.", file=sys.stderr)
        if not args.branch:
            sys.addaudithook(offline)
    else:
        if not args.history:
            raise ValueError("supply a history, a signed package or --against-git")
        sys.addaudithook(offline)
        history, sha = files.load(args.history, args.expect)
    packet = None
    if args.command == "verify":
        report = files.verify(args.receipt, history, sha)
        if args.branch:
            packet = attached(args, report)
            if args.against_git:
                sys.addaudithook(offline)
    else:
        report = proposal(args, history, sha) if args.command == "diff" else timing.review(history, sha, engine.DEFAULT)
    return report, None, packet, history


def main():
    started = time.perf_counter()
    selected = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else None
    args = _parser(selected).parse_args()
    handler = vars(args).pop("handler", None)
    if args.command == "controls" and args.focus:
        from loop_review import control_focus
        return control_focus.run(args, offline)
    if args.command == "select":
        sys.addaudithook(offline)
    if handler is not None:
        return handler(args)
    if args.command == "demo":
        from loop_review import demo
        return demo.run(args, offline)
    if args.command == "check-call":
        from loop_review import call_case
        return call_case.run(args, offline)
    if args.command == "witness":
        from loop_review import exchange
        return exchange.run(args)
    if args.command == "reader":
        from loop_review.portable import reader
        raw = reader(args.runner_time)
        files.put(args.out, raw)
        if args.runner_time:
            print("This executable includes the supplied runner code. Use a separate trusted reader to judge its answers.")
        print(f"Wrote the offline Python reader · SHA-256 {digest(raw)}")
        return 0
    if args.command == "answer":
        from loop_review import implementation
        sys.addaudithook(offline)
        answers = implementation.answer(bundle.read(args.questions))
        files.put(args.out, encode(answers) + b"\n")
        print(f"Answered {len(answers['calls'])} rule and {len(answers['steps'])} step inputs · SHA-256 {digest(encode(answers))}")
        return 0
    if args.command == "recheck":
        from loop_review import recheck
        sys.addaudithook(offline)
        return recheck.run(args, describe)
    if args.command == "capture":
        from loop_review import capture
        if args.inbox_audit:
            from loop_review import inbox_capture
            if args.inbox_audit.resolve() == args.history.resolve():
                raise ValueError("use separate paths for the private audit and history")
            history, _, coverage = inbox_capture.at(args.rev)
            files.put(args.inbox_audit, encode(coverage) + b"\n")
            inbox_capture.describe(coverage)
        else:
            history = capture.at(args.rev)
        sha = files.save(args.history, history)
        print(f"Captured {len(history['jobs']):,} jobs at {history['revision']} · SHA-256 {sha}")
        return 0
    if args.command == "simulate":
        if not PORTABLE and args.recovery and not args.workflows:
            raise ValueError("--recovery requires --workflows")
        if not PORTABLE and args.workflows and (args.runs is not None or args.seed is not None):
            raise ValueError("the replay corpus is fixed and takes neither --runs nor --seed")
        if args.seed is None:
            args.seed = 42
        if args.runs is None:
            args.runs = 500
        if not PORTABLE:
            if args.failures:
                from loop_review import outbox
                sys.addaudithook(offline)
                return outbox.run(args)
            if args.every_batch or any(value is not None for value in (
                    args.inbox, args.publisher, args.receipt, args.batch, args.save_cut, args.save_repair,
                    args.out, args.engine_journal)):
                raise ValueError("delivery simulation options require --failures")
            if args.workflows:
                from loop_review import ROOT
                command = [sys.executable, str(ROOT / "verification/replay/replay_workflows.py")]
                if args.recovery:
                    command.append("--recovery")
                if args.json:
                    command.append("--json")
                if args.expect is not None:
                    command.extend(["--expect", args.expect])
                return subprocess.run(command).returncode
        if args.capacity_forks:
            from loop_review import capacity_calibration
            return capacity_calibration.run(args, offline)
        if args.capacity:
            from loop_review import capacity_simulation
            return capacity_simulation.run(args, offline)
        from loop_review import worker_simulation
        return worker_simulation.run(args, offline)
    if args.command == "workers":
        from loop_review import worker_cli
        return worker_cli.run(args, offline)
    if args.command == "admissions":
        from loop_review import admissions
        return admissions.run(args, offline)
    if args.command == "check-sessions":
        from loop_review import session_case
        return session_case.run(args, offline)
    if args.command == "sessions":
        from loop_review import sessions
        return sessions.run(args, offline)
    if args.command == "phases":
        from loop_review import phases
        return phases.run(args, offline)
    if args.command == "branch":
        from loop_review import branch
        return branch.run(args)
    if args.command == "pack":
        pack(args)
        return 0
    if args.command == "disclose":
        sys.addaudithook(offline)
        package = bundle.read(args.package)
        history, _ = files.load(args.history)
        opened = bundle.disclose(package, bundle.read(args.private), history, args.job)
        files.put(args.out, encode(opened) + b"\n")
        print("Wrote one private opening. It includes the original job identity, sources and available lineage.")
        return 0
    if args.command == "verify" and args.expect_answers is not None and not (args.answers or args.check_runner):
        raise ValueError("--expect-answers needs --answers or --check-runner")
    assess = args.command in ("diff", "verify") and (
        args.assessment is not None or args.expect_assessment is not None or args.require)
    if assess and args.command == "diff" and args.sweep and args.select is None:
        raise ValueError("choose one policy with --select for a time assessment")
    report, evidence, packet, inputs = _evaluate(args)
    if args.command == "diff" and args.sweep and args.select is None:
        if evidence:
            print("Signed import ·", evidence["publisher"], "·", "pinned" if evidence["pinned"] else "key not pinned",
                  file=sys.stderr)
        sys.stdout.buffer.write(encode(report) + b"\n")
        return int(bool(report["coverage"]["violations"] or args.check and any(r["unexpected"] for r in report["choices"])))
    assessment_failed = False
    if assess:
        from loop_review import assessment

        verdict, unmet = assessment.check(inputs, files.receipt(report),
                                          expected=args.expect_assessment, require=args.require or ())
        assessment_failed = bool(unmet) or not verdict["checks"]["consistent"]
        raw = encode(verdict)
        print("Time assessment · SHA-256", digest(raw), "· execution not authorized", file=sys.stderr)
        print(" · ".join(f"{name} {ok}" for name, ok in verdict["checks"].items()), file=sys.stderr)
        if verdict["requestMismatches"]:
            print("Baseline worker request identity differs for", *verdict["requestMismatches"], file=sys.stderr)
        if unmet:
            print("Unmet time requirements", ", ".join(unmet), file=sys.stderr)
        if args.assessment:
            files.put(args.assessment, raw)
    observed = None
    if getattr(args, "progress", False) or getattr(args, "draft_preview", None):
        from loop_review import progress, stalls
        observed = stalls.compare(report)
        if args.draft_preview:
            files.put(args.draft_preview, progress.settings(report))
            print("Observer settings only · no runner settings changed", file=sys.stderr)
    comparison = journal = exchanges = None
    if args.command == "verify":
        print("Review reproduced.", file=sys.stderr)
        if not args.witness and any(v is not None for v in (args.attempt, args.expect_program, args.expect_witness)):
            raise ValueError("witness fingerprints, attempts and program pins require --witness")
        if args.challenge or args.witness:
            from loop_review import implementation, witness
            if packet or args.job or args.inbox_journal or args.answers or args.expect_answers is not None:
                raise ValueError("use a whole review without a branch, inbox journal or separate answers")
            if args.witness:
                exchanges, comparison = witness.check(report, evidence, args)
            if args.challenge:
                request = witness.challenge(report, evidence)
                files.put(args.challenge, encode(request) + b"\n")
                print("Runner challenge · SHA-256", digest(encode(request)), file=sys.stderr)
        if (args.engine_journal or args.from_journal or args.expect_journal is not None) and not args.inbox_journal:
            raise ValueError("--engine-journal, --from-journal and --expect-journal need --inbox-journal")
        if args.inbox_journal:
            from loop_review import outbox
            if not evidence or args.answers or args.check_runner:
                raise ValueError("check an inbox journal against a numbered review without implementation answers")
            journal = outbox.compare(report, args.inbox_journal, args.from_journal, args.expect_journal,
                                     engine_journal=args.engine_journal)
        if args.questions or args.draft_rule or args.answers or args.check_runner:
            from loop_review import implementation
            if packet or args.job:
                raise ValueError("check the implementation on the whole review without branch or job selection")
            if not exchanges and (args.answers or args.check_runner):
                supplied = bundle.read(args.answers) if args.answers else None
                if args.check_runner:
                    answers = implementation.answer(implementation.recorded_questions(report, supplied))
                    if args.answers and encode(answers) != encode(supplied):
                        raise ValueError("supplied answers differ from the local runner rules or their code digests")
                else:
                    answers = supplied
                if args.expect_answers is not None and args.expect_answers != digest(encode(answers)):
                    raise ValueError("implementation answers differ from the supplied pin")
                comparison = implementation.compare(report, answers)
                comparison["locallyComputed"] = args.check_runner
            if args.draft_rule:
                files.put(args.draft_rule, implementation.draft(report))
                print("Draft only · review before using as jobs/runner_time.py", file=sys.stderr)
            if args.questions:
                questions = implementation.questions(report)
                files.put(args.questions, encode(questions) + b"\n")
                print("Rule inputs · SHA-256", digest(encode(questions)), file=sys.stderr)
    conflict = None
    if report["policy"]["keepJobs"]:
        from loop_review import implementation
        conflict = implementation.conflicts(report)
    if evidence and (args.job or args.json or args.html):
        print("Import key", evidence["publisher"], "·", "pinned" if evidence["pinned"] else "not pinned", file=sys.stderr)
    if args.job:
        row = next((r for r in report["rows"] if r["id"] == args.job), None)
        if row is None:
            raise ValueError("job is outside the recorded cohort")
        if evidence:
            detail = {k: evidence[k] for k in ("manifestSha256", "publisher", "pinned", "sourceChecked")}
            detail["signedReportSha256"] = evidence["signedReportSha256"]
            detail["reportSha256"] = digest(encode(report))
            if tag := evidence["promotion"]:
                detail["promotion"] = {k: v for k, v in tag.items() if k not in ("matches", "queueMatches")}
                detail["promotion"].update(jobMatched=args.job in tag["matches"], queueMatched=args.job in tag["queueMatches"])
            row = dict(row, opening=evidence["opened"].get(args.job), disclosure=detail)
        if packet:
            row = dict(row, freshBranch=packet, sourceChecked=args.against_git)
        if journal:
            item = next((r for r in journal["rows"] if r["job"] == args.job), None)
            row = dict(row, shadowDelivery=item, journalSha256=journal["journalSha256"])
            if "engineJournalSha256" in journal:
                row["engineJournalSha256"] = journal["engineJournalSha256"]
        if observed:
            row = dict(row, progress=next((r["steps"] for r in observed["rows"] if r["id"] == args.job), []))
        print(json.dumps(row, indent=2, sort_keys=True))
    elif args.json:
        full = dict(report, disclosure=evidence) if evidence else report
        if packet:
            full = dict(report, freshBranch=packet, sourceChecked=args.against_git)
        if exchanges:
            full = dict(full, witness=exchanges)
        if journal:
            full = dict(full, inboxJournal=journal)
        if conflict:
            full = dict(full, conflicts=conflict)
        if comparison:
            full = dict(full, implementation=comparison)
        if observed:
            full = dict(full, progress=observed)
        sys.stdout.buffer.write(encode(full) + b"\n")
    else:
        describe(report, evidence)
        if observed:
            stalls.describe(observed)
        if exchanges:
            witness.describe(exchanges)
        if journal:
            outbox.describe(journal)
        if conflict:
            print(implementation.explain(conflict))
        if comparison:
            implementation.describe(comparison)
        if packet:
            from loop_review import observation
            observation.describe(packet, source=args.against_git)
    if getattr(args, "save", None):
        files.put(args.save, encode(files.receipt(report)) + b"\n")
    if args.html:
        from loop_review import page
        files.put(args.html, page.render(report, evidence, branch=packet, checked=bool(packet and args.against_git),
                                         implementation=comparison, journal=journal, witness=exchanges, progress=observed).encode())
    print(f"Read, verify and render · {(time.perf_counter()-started)*1000:.0f} ms", file=sys.stderr)
    s = report["summary"]
    failed_branch = packet and packet["fact"]["status"] != "passed"
    if exchanges and not exchanges["ok"]:
        return 1
    if journal and not journal["complete"]:
        print("Incomplete inbox journal. Some supported deliveries remain open.", file=sys.stderr)
        return 1
    if comparison and (comparison["violations"] or comparison["differences"] or comparison["controls"]):
        return 1
    if comparison and args.check and (comparison["unasked"] or comparison["unaskedControls"]):
        return 1
    return int(bool(assessment_failed or s["violations"] or (getattr(args, "check", False) and (s["unexpected"] or failed_branch))))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ModuleNotFoundError as exc:
        if exc.name != "cryptography":
            raise
        sys.exit("loop: signed review packages require Python cryptography")
    except subprocess.CalledProcessError:
        sys.exit("loop: could not read the pinned Git tree")
    except (OSError, ValueError, RuntimeError, KeyError, IndexError, AttributeError, TypeError, OverflowError) as exc:
        sys.exit(f"loop: {exc}")
