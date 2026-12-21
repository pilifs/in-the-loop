"""Compare the effects of a worker budget and a publisher edit on the same project questions."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import PORTABLE, bundle, control_focus, control_source, controls, digest, encode, files, finite_forks, finite_paths
from . import finite_match, finite_worker, impact, precision, prepared_test, review_reference

SCHEMA = "factory-finite-consequences/v1"
WITNESS = "8d8a5d98863ee9bcdeaafa427cdf8d14f079532eceb65d23b3eff1e76a3dd8c0"
DETECTOR = "40656686638742710d61fdec0920b4d2dba13517281f31d31e190a8610661c49"
STATES = ("preserved", "intended", "unexpected", "blocked", "unknown", "outside")


def arguments(p):
    p.add_argument("--example", choices=tuple(review_reference.EXAMPLES),
                   help="parent worker review (default Tika detector, or Hop)")
    source = p.add_mutually_exclusive_group(required=PORTABLE)
    source.add_argument("--basis", type=Path, help="directory containing the four pinned private inputs")
    source.add_argument("--page", nargs=2, metavar=("FILE", "SHA256"), help="verify a complete private page before forking")
    p.add_argument("--share", type=Path, help="write a private HTML page with all replay inputs")
    p.add_argument("--carry", action="store_true", help="check the shared page’s signed branch as a prior experiment on a fork")
    if not PORTABLE:
        p.add_argument("--save-basis", type=Path, help="new private directory for the four replay inputs")
    choice = p.add_mutually_exclusive_group()
    choice.add_argument("--pick", type=Path, help="replace the budget choice with a pick on the same signed parent")
    choice.add_argument("--questions", nargs="+", type=int, help="plan a budget affecting these publisher indices")
    p.add_argument("--by", choices=precision.OPTIONS, help="group the changes for --questions (default prepared)")
    p.add_argument("--keep", nargs="+", type=int, help="protect the inputs to these other publisher indices")
    p.add_argument("--prefer", choices=finite_forks.PRIORITIES, help="priority for --questions (default questions)")
    p.add_argument("--save-pick", type=Path, help="write the checked budget choice to a new file")
    p.add_argument("--match", action="store_true", help="compare a full budget pick with prior worker experiments")
    p.add_argument("--experiment", nargs=2, action="append", metavar=("FILE", "SHA256"),
                   help="also check this prior experiment with --match or --forks (repeatable)")
    p.add_argument("--save-experiment", type=Path, help="export this checked branch and signed answer for later picks")
    p.add_argument("--branch", nargs=2, metavar=("FILE", "SHA256"), help="check a new measurement for the full pick")
    if not PORTABLE:
        p.add_argument("--record-answer", type=Path, help="witness the generated publisher draft on this new branch")
    p.add_argument("--answer", nargs=2, metavar=("FILE", "FINGERPRINT"), help="verify a separate publisher answer on the branch")
    p.add_argument("--focus", type=Path, help="replace the publisher proposal with a signed one-question fork")
    p.add_argument("--witness", nargs=2, metavar=("FILE", "FINGERPRINT"), help="signed answers for --focus")
    p.add_argument("--scope", type=Path, help="declare the additional worker effects in an exported scope")
    p.add_argument("--save-scope", type=Path, help="write the extra worker effects to a new declaration")
    p.add_argument("--verify", type=Path, help="compare a received HTML file with a fresh rendering")
    p.add_argument("--expect", help="require this digest of the complete comparison")
    p.add_argument("--check", action="store_true", help="fail on undeclared worker effects or verdict changes")
    p.add_argument("--html", type=Path, help="write a private interactive comparison")
    p.add_argument("--forks", action="store_true", help="offer and check budget forks over a local JSON lines pipe")
    p.add_argument("--json", action="store_true", help="print every question and outcome")


def _publisher(data, focus, witness):
    """Check the entire registered program exchange, including probes and both worker examples."""
    if focus:
        plan = bundle.read(focus)
        raw, key = files.content(witness[0]), witness[1]
    else:
        plan = json.loads(review_reference._example("tika-control.json"))
        raw, key = review_reference._example("tika-control.loop"), WITNESS
    calls = {}
    report = controls.compare(data, control_focus.INVENTORY, set(), set(), calls=calls)
    control_focus.focus(report, plan)
    inputs, labels = control_focus.questions(data, report, calls)
    meta, answers = control_source._verify(report, raw, key, digest(inputs), labels)
    primary = list(control_source._primary(data, report["rows"]))
    if control_focus.score(report, primary, meta, answers, labels):
        raise ValueError("publisher implementation failed its registered checks, inspect with controls --focus")
    pin = report["choices"][0]["sha256"]
    if not focus and pin != DETECTOR:
        raise ValueError("detector comparison differs from the reference")
    publisher = dict(comparisonSha256=pin, focus=plan, custom=bool(focus),
                     **{k: meta[k] for k in ("witness", "journalSha256", "sourceSha256", "invariants")})
    rows = report["rows"]
    outcomes = [dict(case=rows[indices[0]]["case"], indices=indices, before=before) for indices, before in primary]
    return publisher, rows, outcomes, meta


def _observation(target, rows, meta, name):
    """Join by the exact verified packet, never just by project, job name or a similar timeout."""
    raw = review_reference._example(name)
    packet, pin = files.unpack(raw, control_source.BRANCHES[name])
    if digest(encode(packet)) != pin:
        raise ValueError("noncanonical worker evidence")
    comparison = prepared_test.verify(packet, target)
    if comparison is None or prepared_test.failed(packet, comparison):
        raise ValueError("need a checked comparison on matching fresh observations")
    replay = comparison["replay"]
    if not replay["baselineChecked"] or replay["packetSha256"] != pin:
        raise ValueError("fresh comparison lacks its checked baseline")
    answers = [b for b in meta["branches"] if b["packetSha256"] == pin]
    by_index = {a["index"]: a for a in answers}
    indices = []
    for q in replay["questions"]:
        i, = [i for i in by_index if rows[i]["id"] == q["id"]]
        r, b = rows[i], by_index[i]
        prior = {s: side["finiteVerdict"] for s, side in q["sides"].items() if "finiteVerdict" in side}
        if (r["state"] != "blocked" or r["case"] != packet["directory"] or r["linked"] != q["index"]
                or r["causes"] != [packet["original"]] or r["job"] != packet["original"]
                or r["observationsSha256"] != comparison["before"]["observationsSha256"]
                or set(r["needs"]) != {replay["setup"], "job/" + packet["original"]}
                or b["job"] != replay["freshJob"] or b["receiptSha256"] != replay["receiptSha256"]
                or (b["before"], b["beforeSides"]) != (q["verdict"], prior)):
            raise ValueError("publisher answer differs from the verified worker branch")
        r.update(freshReason=b["reason"])
        indices.append(i)
    if len(answers) != len(set(indices)) or any(rows[i]["controlIndex"] not in indices for i in indices):
        raise ValueError("need a unique signed answer for each fresh question and control")
    fact = packet["fact"]
    observation = dict(indices=indices, revision=packet["revision"], rows=comparison["rows"],
                       stepSeconds=fact["steps"][0]["wall"], wallSeconds=fact["wall"],
                       replaySha256=comparison["replaySha256"],
                       **{k: replay[k] for k in ("originalJob", "freshJob", "candidateRequest", "freshRequest",
                                                 "packetSha256", "receiptSha256")})
    return observation, by_index


def _view(rows, primary, target, *, budget, publisher, fresh=None):
    """Unavailable input is a lack of evidence. An open verdict is an actual decision on supported inputs."""
    states, verdicts = [], []
    for i, row in enumerate(rows):
        answer = None
        if row["gap"]:
            state = "outside"
        elif budget and row["state"] != "available" and (not fresh or i not in fresh):
            state = "blocked" if row["state"] == "blocked" else "unknown"
        else:
            if fresh and i in fresh:
                answer = fresh[i]["verdict" if publisher else "before"]
            else:
                answer = row["proposed" if publisher else "verdict"]
            state = "preserved" if answer == row["verdict"] else "intended" if i == target else "unexpected"
        verdicts.append(answer)
        states.append(state)
    outcomes = []
    for item in primary:
        intents = {verdicts[i] for i in item["indices"]}
        outcomes.append(None if None in intents else control_source._outcome(intents))
    counts = Counter(states)
    return dict(verdicts=verdicts, states=states, counts={k: counts[k] for k in STATES}, outcomes=outcomes,
                assessed=sum(v is not None for v in outcomes))


class Review:
    """Hold the checked history and witnessed calls fixed across alternative budget choices."""

    def __init__(self, args, offline):
        if bool(args.focus) != bool(args.witness):
            raise ValueError("supply --focus and --witness together")
        self.example = args.example or "tika"
        self.witness = args.witness
        self.references = getattr(args, "experiment", None) or ()
        if args.basis:
            if not getattr(args, "record_answer", None):
                sys.addaudithook(offline)
            def source(name):
                return args.basis[name] if isinstance(args.basis, dict) else args.basis / name
            basis = [source(name) for name in ("history.loop", "inputs.loop")]
            data, _ = files.read(source("reviews.loop"), control_focus.INVENTORY)
        else:
            basis = review_reference._december(review_reference._example(self.example + "-review.ref"))
            data = controls._capture(impact.REVISION)
        self.review = finite_match.parent(self.example, basis)
        self.planner = precision.Planner(self.review)
        self.publisher, rows, self.primary, self.meta = _publisher(data, args.focus, args.witness)
        self.experiments = finite_match.Experiments(basis, self.example, self.review, self.meta)
        study = self.planner.study
        if args.basis:
            links, _ = files.read(source("links.loop"), finite_paths.LINKS)
        else:
            from . import finite_capture
            links = finite_capture.collect(study.history, rows)
            if not getattr(args, "record_answer", None):
                sys.addaudithook(offline)
        self.inputs = study.history, self.review.plan["page"]["inputs"], data, links
        self.joined = finite_paths.bind(data, study.start, rows, links)
        self._assume = None
        self.menu = finite_forks.Menu(self.planner, self.joined, self.primary)
        for reference in self.references:
            self.experiments.add(reference, self.publisher, self.menu)
        for i, row in enumerate(self.joined):
            decision = self.meta["decisions"].get(str(i))
            row.update(proposed=decision and decision["verdict"], reason=decision and decision["reason"])

    def save_basis(self, folder):
        from . import finite_exchange
        folder.mkdir(mode=0o700)
        for name, doc in zip(finite_exchange.BASIS, self.inputs, strict=True):
            files.save(folder / name, doc)

    def carry(self, report, branch, answer):
        if not answer:
            raise ValueError("--carry needs a verified branch with separate publisher answers")
        experiment = finite_match.export(report, branch, answer)
        reference = files.Embedded(files.frame(experiment)), digest(encode(experiment))
        self.experiments.add(reference, self.publisher, self.menu)
        self.references = [*self.references, reference]
        self._assume = None

    def _match(self, worker, rows, requests):
        def observe(origin, name):
            return _observation(origin, rows, self.meta, name)

        return self.experiments.compare(worker, rows, requests, observe)

    def assumptions(self):
        """Check direct candidate requests once on this parent, before ranking possible choices."""
        if self._assume is None:
            jobs = {case["originalJob"] for case in self.experiments.cases.values()}
            probe = self.menu.probe(jobs)
            if probe is None:
                return []
            rows, requests, _ = finite_paths.trace(probe.paths, self.joined, self.planner.study.ordered, probe.time["rows"],
                                                   projection=self.menu.projection)
            worker = finite_worker.target(self.review, probe, rows, requests)
            matches, answers = self._match(worker, rows, requests)
            if any(case["status"] == "blocked" and case["candidateRequest"] and
                   any(rows[i]["causes"] != [case["originalJob"]] for i in case["indices"]) for case in matches):
                raise ValueError("cannot score dependent experiments together")
            self._assume = sorted(answers)
        return self._assume

    def compare(self, pick=None, scope=None, *, match=False, branch=None, answer=None, record=None):
        packet = None
        if self.example == "tika":
            detector = json.loads(review_reference._example("tika-prepared.json"))
            if pick is None:
                pick = detector
            if encode(pick) == encode(detector):
                packet = "tika-detector-test.loop"
        elif pick is None:
            packet = "hop-test.loop"
        complete = pick is not None and pick.get("schema") in finite_forks.FULL
        if (match or branch) and not complete:
            raise ValueError("use --match or --branch with a full budget pick")
        alternatives, support = {}, {}
        if complete:
            ranked = pick["schema"] == finite_forks.EVIDENCE
            if ranked and not match:
                raise ValueError("use --match to check the evidence behind this plan")
            score = ranked or (match and pick["schema"] == finite_forks.PLAN and bool(self.experiments.imports))
            selection = self.menu.replay(pick, alternatives=alternatives, support=support,
                                         assume=self.assumptions() if score else None)
        else:
            selection = self.planner.replay(pick) if pick is not None else None
        target = prepared_test.Target(self.review, selection)
        graph, summary = target.graph, self.review.summary
        choice = graph["choices"][graph["selected"]]
        rows, requests, additional = finite_paths.trace(graph, self.joined, self.planner.study.ordered, target.rows,
                                                         projection=self.menu.projection)
        if complete:
            if (pick["reached"] != [i for i, row in enumerate(rows) if row["state"] == "blocked"]
                    or any(rows[i]["state"] != "available" for i in pick["keep"])):
                raise ValueError("budget choice differs from forward replay on all worker paths")
            additional = []  # The proposal explicitly declares the entire affected set.
        worker = dict(journalSha256=target.parent, witness=summary["fingerprint"], attempt=summary["selected"],
                      pick=pick, pathsSha256=selection.sha if selection else digest(encode(graph)),
                      summary=choice["summary"], plans=self.planner.study.original["summary"]["plans"],
                      jobs=len(target.rows), requests=requests, additional=additional, expanded=False)
        expansion = finite_paths.expansion(worker, self.publisher, rows, scope)

        observed, fresh = _observation(target, rows, self.meta, packet) if packet else (None, None)
        extra = {}
        if match or branch:
            target = finite_worker.target(self.review, selection, rows, requests)
        if match:
            extra["matches"], fresh = self._match(target, rows, requests)
        if support:
            # Check the forecast before adding any new branch answers.
            checked = _view(rows, self.primary, self.publisher["focus"]["target"], budget=True, publisher=True, fresh=fresh)
            actual = dict(unanswered=[i for i, state in enumerate(checked["states"]) if state == "blocked"],
                          missingPrimary=[i for i, value in enumerate(checked["outcomes"]) if value is None],
                          recovered=sorted(fresh))
            bundle._check(support[pick["priority"]], actual, "forecast of earlier evidence")
            extra["support"] = support
        measured = fresh
        if branch:
            imported, _ = files.read(*branch)
            extra["branch"], answers = finite_worker.attach(imported, branch[1], target, rows)
            if fresh and not fresh.keys().isdisjoint(extra["branch"]["indices"]):
                raise ValueError("choose one experiment per measurement, the new worker overlaps an earlier match")
            measured = {**(fresh or {}), **answers}
            if answer or record:
                from . import finite_answer
                signed = (files.content(answer[0]), answer[1]) if answer else None
                checked = finite_answer.review(self.publisher, rows, extra["branch"], imported, signed, record)
                extra["answer"] = checked
                fresh = {**(fresh or {}), **{a["index"]: a for a in checked["decisions"]}}
        views = {}
        pairs = [("original", "publisher", False, None, None), ("budget", "both", True, None, None)]
        if fresh or branch:
            pairs.append(("measured", "combined", True, measured, fresh))
        for before, after, changed, baseline, strict in pairs:
            views[before] = _view(rows, self.primary, None, budget=changed, publisher=False, fresh=baseline)
            views[after] = _view(rows, self.primary, self.publisher["focus"]["target"],
                                 budget=changed, publisher=True, fresh=strict)
        if alternatives:
            missing = [j for j, outcome in enumerate(views["budget"]["outcomes"]) if outcome is None]
            if missing != pick["affectedPrimary"]:
                raise ValueError("predicted primary outcomes differ from full replay")
            extra["plans"] = alternatives
        return dict(schema=SCHEMA, revision=graph["revision"], example=self.example, inventorySha256=control_focus.INVENTORY,
                    historySha256=graph["historySha256"], evidenceSha256=graph["evidenceSha256"],
                    linksSha256=finite_paths.LINKS, worker=worker, observation=observed, publisher=self.publisher,
                    rows=rows, views=views, primary=self.primary, expansion=expansion,
                    **extra, **(dict(routes=finite_forks.routes(self.planner.study, rows)) if complete else {}))


def _describe(report, pin):
    rows, views = report["rows"], report["views"]
    worker = report["worker"]
    focus = report["publisher"]["focus"]
    print(f"{worker['plans']:,}/{worker['jobs']:,} budgets checked · changed requests {len(worker['requests'])}")
    print("First changed request ·", worker["requests"][0]["id"])
    linked = sum(r["linked"] is not None for r in rows)
    extra = sum(r["linked"] is None and bool(r["needs"]) for r in rows)
    print(f"{linked:,} original worker paths + {extra} additional · {len(rows):,} published questions")
    if "routes" in report:
        pick = worker["pick"]
        if "plans" in report:
            print(f"{len(pick['targets'])} targets · {pick['by']} · priority {pick['priority']}")
            for key, plan in report["plans"].items():
                print(f"  {key:<10} · {len(plan['jobs'])} requests · {len(plan['reached'])} questions · "
                      f"{len(plan['affectedPrimary'])} primary outcomes affected before checking experiments")
                if "support" in report:
                    score = report["support"][key]
                    print(f"               Answers restored {len(score['recovered'])} · unanswered finite questions "
                          f"{len(score['unanswered'])} · unsupported primary outcomes {len(score['missingPrimary'])}")
            i = pick["targets"][0]
        else:
            i = pick["question"]
        print("First budget target ·", rows[i]["case"], "·", rows[i]["id"])
        print("Affected paths", len(pick["reached"]), "· explicitly protected", len(pick["keep"]))
        print("One path ·", " → ".join(report["routes"][str(i)]), "→", rows[i]["id"])
    if worker["additional"]:
        print("Outside declared budget scope ·", len(worker["additional"]), "additional questions")
        for i in worker["additional"][:3]:
            print(" ", rows[i]["case"], "·", rows[i]["id"])
    elif worker["expanded"]:
        print("Scope includes", len(worker["scope"]["additional"]), "additional worker effects")
    if observed := report["observation"]:
        print(f"Separate test · {observed['freshJob']} · {len(observed['rows'])} matching readings · "
              f"{observed['stepSeconds']:g}s on step · {observed['wallSeconds']:g}s overall")
    for case in report.get("matches", []):
        print(f"Earlier experiment · {case['freshJob']} · {case['status']} · {case['reason']}")
        if "experimentSha256" in case:
            print("  Experiment SHA-256", case["experimentSha256"])
            print("  Separate publisher witness", case["answer"]["witness"])
        if case["observation"]:
            print("  Original journal", case["journalSha256"])
            print("  Shared request context", case["contextSha256"])
            print("  Separate answers", len(case["indices"]), "· measured seconds", case["observation"]["wallSeconds"])
    if branch := report.get("branch"):
        from . import jvm_comparison
        print(f"New measurement · {branch['freshJob']} · pinned worker import")
        jvm_comparison.describe(branch)
        if answer := report.get("answer"):
            print("Separate publisher exchange ·", answer["witness"])
            print(f"  {len(answer['decisions'])} new decisions · {answer['invariants']} missing evidence checks")
        else:
            print("The signed publisher edit has no answers on the new measurement.")
    print("Publisher target ·", focus["case"], "·", focus["id"], "· accept", " or ".join(focus["acceptAny"]))
    for name, view in views.items():
        counts = view["counts"]
        print(f"  {name:<10} · " + " · ".join(f"{counts[k]} {k}" for k in STATES)
              + f" · {view['assessed']}/{len(report['primary'])} primary outcomes")
    final = views.get("combined", views["both"])
    for j, item in enumerate(report["primary"]):
        if item["before"] != final["outcomes"][j]:
            print("  PR", item["case"], "·", item["before"], "→", final["outcomes"][j] or "needs evidence")
    print("Comparison SHA-256", pin)
    print("The signed exchanges cover local processes. The worker receipts are imports. No policy changed.")


def _read(path):
    value = bundle.read(path)
    if not isinstance(value, dict):
        raise ValueError("expected a proposal object")
    return value


def run(args, offline):
    pick = _read(args.pick) if args.pick else None
    scope = _read(args.scope) if args.scope else None
    record = getattr(args, "record_answer", None)
    if args.experiment and not (args.match or args.forks):
        raise ValueError("use --experiment with --match or --forks")
    if (record or args.answer) and not args.branch:
        raise ValueError("publisher answers require a separate --branch FILE SHA256")
    if record and (args.answer or args.verify or args.share or args.expect is not None):
        raise ValueError("record the new answers first, then verify separately with --answer")
    if args.prefer == "evidence" and not args.match:
        raise ValueError("use --prefer evidence with --match")
    if not args.questions and any((args.by, args.keep, args.prefer)):
        raise ValueError("use --by, --keep or --prefer with --questions")
    if args.forks and any((args.branch, args.questions, args.save_pick, args.match, args.pick, args.scope, args.save_scope,
                           args.html, args.verify, args.share, args.check, args.json, args.expect is not None)):
        raise ValueError("use --forks separately from checking or displaying an individual pick")
    fork = bool(args.questions or args.pick or args.forks)
    if args.carry and not (args.page and fork and (args.forks or args.match)):
        raise ValueError("use --carry with --page and a new --match proposal or --forks")
    report = None
    branch, answer = args.branch, args.answer
    if args.page:
        from . import finite_exchange
        if (args.example or args.focus or args.witness or args.experiment or branch
                or (not fork and (args.match or scope is not None))):
            raise ValueError("--page supplies the original inputs, use --pick, --questions or --forks for a new choice")
        review, report, branch, answer = finite_exchange.open_page(args.page, Review, offline)
        print("Verified private comparison · SHA-256", args.page[1], file=sys.stderr)
        if args.carry:
            review.carry(report, branch, answer)
        if fork:
            report = branch = answer = None
    else:
        review = Review(args, offline)
    if args.save_experiment and not answer:
        raise ValueError("use --save-experiment with a checked branch and signed answer")
    if folder := getattr(args, "save_basis", None):
        review.save_basis(folder)
    if args.forks:
        finite_forks.serve(review, sys.stdin.buffer, sys.stdout.buffer)
        return 0
    if args.questions:
        plans = review.menu.plans(sorted(args.questions), args.by or "prepared", sorted(args.keep or []),
                                 assume=review.assumptions() if args.prefer == "evidence" else None)
        if missing := plans.get("unreachable"):
            raise ValueError(f"no eligible change under these constraints for publisher indices {missing}")
        pick = plans[args.prefer or "questions"]
    if report is None:
        report = review.compare(pick, scope, match=args.match, branch=branch, answer=answer, record=record)
    if record:
        sys.addaudithook(offline)
    raw = encode(report)
    pin = digest(raw)
    if args.expect is not None and pin != args.expect:
        raise ValueError("joint comparison differs from supplied pin")
    if args.save_pick and not report["worker"]["pick"]:
        raise ValueError("this review has no budget pick to save")
    if args.verify or args.html:
        from . import consequences_page
        page = consequences_page.render(report, pin, review.menu.data).encode()
        if args.verify and args.verify.read_bytes() != page:
            raise ValueError("received page differs from replay")
        if args.html:
            files.put(args.html, page)
    if args.share:
        from . import finite_exchange
        sha = finite_exchange.write(args.share, review, report, branch, answer)
        print("Complete private page · SHA-256", sha, file=sys.stderr)
    if args.save_experiment:
        sha = files.save(args.save_experiment, finite_match.export(report, branch, answer))
        print("Private experiment · SHA-256", sha, file=sys.stderr)
    if args.save_scope:
        if not report["expansion"]:
            raise ValueError("no further worker scope to declare")
        files.put(args.save_scope, encode(report["expansion"]) + b"\n")
    if args.save_pick:
        files.put(args.save_pick, encode(report["worker"]["pick"]) + b"\n")
    if args.json:
        sys.stdout.buffer.write(raw + b"\n")
    else:
        _describe(report, pin)
    branch = report.get("branch")
    different = branch and (not branch["matched"] or branch["replay"]["status"] != "checked")
    outside = report["worker"]["additional"] or report["publisher"]["focus"]["additional"]
    return int(bool(different or (args.check and outside)))
