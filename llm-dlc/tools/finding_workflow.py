"""Case-scoped investigation and local previews for review_candidates.py.

Private proof completion never depends on a finding. A prepared preview sees precisely
the files the calling domain agent can already see. Disclosure answers remain in
the private writer ledger, separate from recorded interpretations and filing choices.
"""
from __future__ import annotations

import contextlib
import json
from pathlib import Path

import finding_confirmation as fc
import finding_decisions as decisions
import finding_reports as reports
import review_candidates as candidates
import review_findings


def commands(sub):
    p = sub.add_parser("worklist", help="list Refuted claims, including registered and previously omitted items")
    p.add_argument("--case", help="repository path to the comparison or named assessment folder")
    p.add_argument("--prepare", action="store_true", help="qualify the case in scratch from its existing job receipts")
    p.add_argument("--json", action="store_true")
    p.add_argument("--all", action="store_true", help="include reused decisions and non-triggering candidates")
    p.add_argument("--disclosure", action="store_true", help="private disclosure inbox for a person at the terminal")
    p = sub.add_parser("disclose", help="save the current domain turn's private answer for the prepared evidence")
    p.add_argument("file", type=Path)
    p.add_argument("--case", required=True)
    p.add_argument("--confirmation", type=Path, help="validated request.json from this turn's existing preview")
    p = sub.add_parser("inspect", help="inspect one RC or a pinned proof source without an RC")
    p.add_argument("id", nargs="?")
    p.add_argument("--source")
    p.add_argument("--claim")
    p.add_argument("--rev")
    p = sub.add_parser("preview", help="validate, bind and render proposal(s) without a writer or publication")
    p.add_argument("file", type=Path)
    p.add_argument("--drafts", type=Path, help="private JSON mapping primary IDs to local report fields")
    p.add_argument("--output", type=Path, help="new folder outside the repository for local Markdown, HTML and request")
    p.add_argument("--prepare", metavar="CASE", help="qualify that assessment in scratch before preview")
    p = sub.add_parser("record", help="record a preview's frozen decision file with the integration writer")
    p.add_argument("file", type=Path)
    p = sub.add_parser("choice", help="record a person's filing decision")
    p.add_argument("id")
    p.add_argument("choice", choices=("pending", "reported", "declined", "handled"))
    p.add_argument("--why", required=True)
    p.add_argument("--issue")
    return {"worklist", "inspect", "preview", "record", "choice", "disclose"}


def load(path):
    return json.loads(path.read_bytes())


def scope(root, case):
    name = Path(case)
    if (not name.is_relative_to(candidates.PROJECTS) or ".." in name.parts
            or (root / name).resolve() != root.resolve() / name or not (root / name / "comparison.json").is_file()):
        raise ValueError("name the visible comparison folder under verification/projects")
    return name


@contextlib.contextmanager
def prepared(root, case, *, extra=(), inputs=None):
    """Use the normal frozen preparation without its installation or registration steps."""
    if not case:
        yield root
        return
    import project_evidence
    import project_pr
    import review_preparation
    from writer_workspace import scratch
    name = scope(root, case)
    pair = load(root / name / "comparison.json")
    if project_pr.folder(pair) != name:
        raise ValueError("case folder and comparison disagree")
    # The collector can have received the results on the canonical line while
    # the agent still owns a private parent. Use the existing two-pin reader.
    import writer_workspace
    if ((authority := writer_workspace.configured(root))
            and writer_workspace.jj(root, "workspace", "list", "-T", "if(current_workspace, name)").startswith("proof-line-")):
        import writer_staging
        from commit_writer import LINE
        prepared_pin, _ = writer_staging.current(authority)
        with writer_staging.candidate(authority, prepared_pin, authority.ref(LINE), name, inputs=inputs) as (members, review, _):
            if review.get("state") != "reported":
                raise ValueError("review pending. Recheck the worklist when the receipts arrive")
            stage = members.parents[len(name.parts) - 1]
            with visible_case(root, name, stage, extra=extra) as local:
                yield local
        return
    with scratch("finding-preview-") as tmp:
        dest = Path(tmp)
        frozen, stage = dest / "input", dest / "prepared"
        review_preparation.freeze(root, pair, project_evidence.job_setup.queue_view(), frozen)
        review, manifest = review_preparation.prepare(frozen, stage)
        if inputs is not None:
            inputs.update(snapshot=load(frozen / "input.json"), manifest=manifest)
        if review.get("state") != "reported":
            raise ValueError("review pending. Recheck the worklist when the receipts arrive")
        with visible_case(root, name, stage, extra=extra) as local:
            yield local


def _proposal_files(proposals):
    docs = proposals if isinstance(proposals, list) else [proposals]
    paths = []
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        if isinstance(doc.get("inputs"), list):
            paths.extend(p for p in doc["inputs"] if isinstance(p, str))
        if isinstance(doc.get("checks"), list):
            for check in doc["checks"]:
                ref = check.get("evidence") if isinstance(check, dict) else None
                if isinstance(ref, str) and not ref.startswith("https://"):
                    paths.append(ref.split("#", 1)[0])
        src = doc.get("source")
        if isinstance(src, dict) and isinstance(src.get("path"), str):
            paths.append(src["path"])
    out = []
    for path in paths:
        try:
            out.append(fc.checked_path(path))
        except ValueError:
            pass
    return out


@contextlib.contextmanager
def visible_case(root, name, stage, *, extra=()):
    """Build a small read-only input set. Never follow a stage symlink into a sibling checkout."""
    from writer_workspace import scratch
    with scratch("finding-inputs-") as tmp:
        tree = Path(tmp)
        def take(rel, source=root):
            p = source / rel
            if p.is_file() and p.resolve() == source.resolve() / rel:
                (tree / rel).parent.mkdir(parents=True, exist_ok=True)
                (tree / rel).write_bytes(p.read_bytes())
        for rel in (candidates.DECISIONS, candidates.REGISTER_PAGE):
            take(Path(rel))
        for path in candidates.pair_reviews(root, name):
            if path.parent != root / name:
                for suffix in ("comparison.json", "review.json", "plan.json"):
                    take(path.relative_to(root).with_name(suffix))
        for source in (stage / name).rglob("*"):
            if source.is_file() and "assessments" not in source.relative_to(stage / name).parts:
                take(source.relative_to(stage), stage)
        prior = candidates.decisions(tree)
        needed = set(extra)
        for review_path in candidates.pair_reviews(tree, name):
            rel_review = review_path.relative_to(tree).as_posix()
            review = load(review_path)
            for claim in review.get("claims") or []:
                side = ((claim.get("sides") or {}).get("fix") if isinstance(claim, dict) else None)
                if isinstance(side, dict) and isinstance(side.get("receipt"), str):
                    try:
                        needed.add(fc.resolve_receipt(rel_review, side["receipt"]))
                    except ValueError:
                        pass
        for row in candidates.candidates(tree, folder=name):
            old = prior.get(row["id"], {})
            inputs = decisions.latest(old).get("binding", {}).get("files", {})
            needed.update(inputs)
            needed.update(filter(None, fc.resolved_receipts(row).values()))
        for p in sorted(needed):
            checked = fc.checked_path(p)
            if not (tree / checked).is_file():
                take(Path(checked))
        yield tree


def investigation(row):
    result = {k: row.get(k) for k in ("id", "url", "assessment", "claim", "pullRequest", "current", "entry",
                                      "polarity", "review", "scope", "earlierReviews", "newestReview", "supersededBy")}
    d = row.get("confirmation")
    if not row["triggered"]:
        reason = "ad-hoc"
    elif row.get("needsReview") or (not d and row["stale"]):
        reason = "needs-review"
    elif d:
        reason = "reuse" if d["review"] == "reviewed" else d["review"]
    elif row.get("supersededBy"):
        reason = "revisited"
    elif not row["current"]:
        reason = "not-revisited"
    else:
        reason = "pending"
    return dict(result, reason=reason, triggered=row["triggered"],
                triggerReview=row.get("triggerReview"), triggerReason=row.get("triggerReason"), classification=(row.get("decision") or {}).get("classification"),
                next=d["revisit"] if d else "Inspect the obligation, supported caller, outcome and control")


def worklist(root, case=None, include_all=False):
    folder = scope(root, case) if case else None
    view = candidates.joined(root, folder=folder)
    rows = [r for r in view["candidates"] if not folder or Path(r["review"]).parent == folder]
    entries = [investigation(r) for r in rows]
    if not include_all:
        entries = [e for e in entries if e["reason"] not in ("ad-hoc", "reuse")]
    return {"coverage": fc.coverage(rows), "entries": entries, "problems": view["problems"]}


def inspect(root, args):
    if args.id and not any((args.source, args.rev, args.claim)):
        row = next((r for r in candidates.joined(root)["candidates"] if r["id"] == args.id), None)
        if not row:
            raise ValueError("unknown candidate " + args.id)
        return {"candidate": row, "inputs": fc.evidence(root, row, row.get("confirmation") or {"id": args.id}),
                "investigation": investigation(row)}
    if args.id or not all((args.source, args.rev, args.claim)):
        raise ValueError("supply an RC or --source, --rev and --claim together")
    src = {"path": args.source, "revision": args.rev, "claim": args.claim}
    key = fc.identity({"source": src})
    if not (root / args.source).is_file() or fc.file_digest(root, args.source) is None:
        raise ValueError("proof source is outside the current view")
    raw = decisions.verified_source(root, src)
    if raw != (root / args.source).read_bytes():
        raise ValueError("select the revision of the proof visible in this workspace")
    return {"source": src, "inputs": fc.evidence(root, None, {"source": src}), "decision": candidates.decisions(root).get(key)}


def preview(root, proposals, drafts=None, output=None, *, repo=None):
    """Render locally. Deliberately exclude unapproved GitHub copy from the writer request."""
    docs = proposals if isinstance(proposals, list) else [proposals]
    if not docs or not all(isinstance(d, dict) for d in docs):
        raise ValueError("expected one or more proposal objects")
    drafts = drafts or {}
    if not isinstance(drafts, dict) or not set(drafts).issubset({fc.identity(d) for d in docs}):
        raise ValueError("supply drafts only for the proposed subjects")
    docs = [{**d, **({"report": drafts[fc.identity(d)]} if fc.identity(d) in drafts else {})} for d in docs]
    view = candidates.joined(root)
    rows = {r["id"]: r for r in view["candidates"]}
    request, updated = decisions.prepare(root, docs, rows=rows, repo=repo)
    projected = {}
    markdown, bodies = {}, []
    cache = {}
    for row in view["candidates"]:
        if row["id"] in updated:
            row["decision"] = updated[row["id"]]
            fc.attach(root, row, cache=cache)
    fc.share_report_links(view["candidates"])
    for row in view["candidates"]:
        if row.get("confirmation"):
            projected[row["id"]] = fc.assessment(row)
    for d in docs:
        key = fc.identity(d)
        markdown[key] = reports.assessment(d)
        if d.get("report"):
            if key != d.get("primary", key):
                raise ValueError("render one draft per group using its primary ID")
            bodies.append((key, d["title"], reports.body(d)))
    result = {"assessed": list(markdown), "coverage": fc.coverage(view["candidates"]),
              "drafts": [k for k, _, _ in bodies], "viewer": {k: projected.get(k) for k in markdown}}
    if output is None:
        return dict(result, assessments=markdown, localDrafts=bodies)
    output = output.resolve()
    if output.is_relative_to(root.resolve()) or output.is_relative_to(candidates.REPO.resolve()):
        raise ValueError("keep local assessment drafts outside the checkout")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for key, text in markdown.items():
        (output / (key + ".md")).write_text(text)
    for key, title, body in bodies:
        (output / (key + ".title.txt")).write_text(title + "\n")
        (output / (key + ".body.md")).write_text(body)
    if bodies:
        (output / "drafts.html").write_text(reports.local_html(bodies))
    for name, value in (("request", request), ("preview", result)):
        (output / (name + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    entries = [investigation(r) for r in view["candidates"]]
    (output / "remaining.json").write_text(json.dumps([e for e in entries if e["reason"] not in ("ad-hoc", "reuse")],
                                                      ensure_ascii=False, indent=2) + "\n")
    return {"output": str(output), **{k:v for k,v in result.items() if k != "viewer"}}


def disclosure_inbox(root, include_all):
    from decisions_store import person_at_terminal
    from publication_guard import current
    if not person_at_terminal():
        raise ValueError("the global disclosure inbox requires a person at the terminal")
    guard = current(root)
    if not guard:
        raise ValueError("this repository is not protected")
    rows = guard.worklist()
    return {"coverage": guard.outstanding(),
            "machine": [r for r in rows if r["state"] == "pending"],
            "human": [r for r in rows if r["state"] == "held"],
            **({"settled": [r for r in rows if r["state"] in ("withdrawn", "clear")]} if include_all else {})}


def run(root, args):
    if args.command == "disclose":
        import finding_disclosure
        from publication_guard import current
        guard = current(root)
        if not guard:
            raise ValueError("no protected scope for this case")
        reply = load(args.file)
        request = load(args.confirmation) if args.confirmation else None
        inputs = {}
        with prepared(root, args.case, extra=decisions.files(request), inputs=inputs) as tree:
            item = finding_disclosure.assess(tree, args.case, **inputs, answer=reply, confirmation=request, repo=root)
            answer = finding_disclosure.record(guard, item, reply, request)
    elif args.command == "worklist" and args.disclosure:
        if args.case or args.prepare:
            raise ValueError("use --case FOLDER --prepare for a single producing turn")
        answer = disclosure_inbox(root, args.all)
    elif args.command == "worklist":
        if args.prepare and not args.case:
            raise ValueError("--prepare requires --case")
        from publication_guard import protected
        inputs = {} if args.prepare and protected(root) else None
        with prepared(root, args.case if args.prepare else None, inputs=inputs) as tree:
            answer = worklist(tree, args.case, args.all)
            if inputs is not None:
                import finding_disclosure
                item = finding_disclosure.assess(tree, args.case, **inputs)
                answer["disclosure"] = {"question": finding_disclosure.QUESTION, "triggers": item.triggers,
                                        "outputs": sorted(item.outputs), "answer": item.template()}
        if not args.json:
            for e in answer["entries"]:
                print(e["id"], e["triggerReason"] or e["polarity"], e["reason"], e["url"], e["claim"] or "question")
            for problem in answer["problems"]:
                print(problem)
            answer = {k: answer[k] for k in ("coverage", "disclosure")} if inputs is not None else answer["coverage"]
    elif args.command == "inspect":
        answer = inspect(root, args)
    elif args.command == "preview":
        proposals = load(args.file)
        extra = _proposal_files(proposals) if args.prepare else ()
        with prepared(root, args.prepare, extra=extra) as tree:
            answer = preview(tree, proposals, load(args.drafts) if args.drafts else None, args.output, repo=root)
    else:
        import sync
        import writer_projections
        from writer_workspace import configured
        authority = configured(root)
        if not authority:
            raise ValueError("record decisions through the configured integration writer")
        if args.command == "choice":
            answer = writer_projections.choose(sync.services(), authority, args.id, args.choice, args.why, args.issue)
        else:
            answer = writer_projections.confirm(sync.services(), authority, load(args.file), human=False)
    print(json.dumps(answer, ensure_ascii=False, indent=1))
    return 0
