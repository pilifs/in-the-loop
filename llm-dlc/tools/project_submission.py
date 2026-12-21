"""Register a pinned comparison or routed reuse as a project submission."""
from __future__ import annotations
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

import dead_letter
import project_pr
import project_routing
import proof_line
import queue_state
import run_record
from project_pr import PULL, SUBMISSION_LOG as LOG
from queue_settings import LOOPS, Problem
from queue_state import QUEUE


def owns_phase(entry, run):
    queued = run["queue"]
    stage = queued["phase"]
    if entry.get("name") != queued["entry"] or entry.get("deadLetter") or entry.get("state") in ("done", "removed"):
        return False
    if commission := queued.get("wholeBrief"):
        ref = entry.get("wholeBrief") or {}
        claim = ref.get("claims", {}).get(stage) or {}
        return (ref.get("revision") == commission["revision"] and claim.get("run") == run["name"]
                and claim.get("input") == queued["input"] and not claim.get("landed"))
    return entry.get("runs", {}).get(stage) == run["name"] and entry.get("state") == stage


def reserve_cases(data, cases, run):
    """Check the whole set under the watcher lock before extending a parent's ownership."""
    parent_name = run["queue"]["entry"] if run else None
    for case in cases:
        other = next((e for e in dead_letter.everywhere(data) if case in e.get("ownedCases", [])
                      and e["name"] != parent_name and e["state"] not in ("removed", "done")), None)
        if other:
            raise Problem(f"{case} already belongs to parent {other['name']}")
        if run:
            owner = next((e for e in dead_letter.everywhere(data)
                          if e.get("project") == case and e["state"] != "done"), None)
            if owner:
                raise Problem(f"{case} already belongs to {owner['name']} ({owner['state']})")
    if run:
        parent = next((e for e in data["entries"] if owns_phase(e, run)), None)
        if parent is None:
            raise Problem(f"the {run['queue']['phase']} run {run['name']} no longer owns {parent_name}")
        owned = parent.get("ownedCases", [])
        added = [case for case in cases if case not in owned]
        if added:
            queue_state.update_entry(parent, ownedCases=[*owned, *added])


def batch_record(batch_id, urls, records):
    """Keep the input positions, including repeated URLs, at their resolved case identities."""
    import immutable
    by_url = {r["url"]: r for r in records}
    members = [{"position": i, "url": url, "case": str(project_pr.folder(by_url[url]))} for i, url in enumerate(urls, 1)]
    path = Path("verification/project-submissions") / batch_id / (proof_line.digest(members) + ".json")
    return path, immutable.encoded({"schema": "project-submission/v1", "members": members})


def submit_project(root: Path, argument: str, get=None, *, assessment=None, revision=None, audit=False, reuse_from=None, routing_index=None,
                   correction=None, inputs=None, pin_missing=False, resolved=None, merge_origin=None,
                   _said, commit, enclosing_run, is_pull_request_list, log, make_entry, now, on_the_line, own_reviews, pinned_pair, project_status, queued,
                   reported_for, shown, standing, watcher_root, who, withdrawn_submission, locked, Landed) -> list[dict]:
    """INPUTS (worker_view.inputs): the declared view of a delegated case, which decides what the comparison record
    names of earlier work, where an ordinary submission discovers it (`previousReport`: this report by its path,
    False for none, or None for discovery; `projectHints`: exactly these hint files, or None for discovery; `view`:
    the view's own record). An ordinary view that names assets gives only what it names, and None for the rest
    (since 2026-12-06): its hints are then recorded for an assessment too, which discovers none.
    PIN_MISSING: an assessment of a pair nobody has submitted yet records the pair first (pinned_pair)."""
    if assessment is not None:
        project_pr.assessment_key(assessment)
    if correction and (not assessment or reuse_from):
        raise Problem("a corrected subject or method needs its own assessment and fresh qualification")
    amendment = json.loads(Path(correction).read_bytes()) if correction else None
    if reuse_from and (not assessment or audit or not re.fullmatch("[0-9a-f]{40}", reuse_from)):
        raise Problem("select a reassessment key and full baseline commit for evidence reuse")
    if (revision or audit) and not assessment:
        raise Problem("select a reassessment key for a pinned replay or an optional audit")
    if argument.lower().startswith(("http:", "https:")):
        urls = [project_pr.canonical(argument)]
    else:
        path = Path(argument).expanduser()
        if not path.is_file() or not is_pull_request_list(source := path.read_text()):
            raise Problem("prove expects a public GitHub PR URL or a file listing PR URLs")
        urls = [project_pr.canonical(f"https://github.com/{owner}/{repo}/pull/{number}")
                for owner, repo, number in PULL.findall(source)]
    if resolved is not None and (len(urls) != 1 or resolved.get("url") != urls[0] or resolved.get("kind") != "landed"
                                 or not all(project_pr.SHA.fullmatch(str(resolved.get(k))) for k in ("before", "after"))):
        raise Problem("the discovery receipt must resolve this submitted URL and both landed commits")
    frozen = {}
    if routing_index is not None:
        index = json.loads(Path(routing_index).read_bytes())
        members = [r for r in index["positions"] if r["url"] in urls]
        if index.get("schema") != "project-generation-routing/v1" or [r["url"] for r in members] != urls:
            raise Problem("the routing generation has different PRs or input positions")
        frozen = {r["url"]: r for r in members}
        for r in members:
            if project_routing.digest(r["routing"]) != r["routingSha256"] or r["routing"]["revisions"] != r["revisions"]:
                raise Problem("a frozen source decision has different evidence or revisions")
    home = watcher_root(root)
    submitter = enclosing_run(root, home)
    run = run_record.owning_parent(home, submitter) if inputs is None else None
    parent_run = run["name"] if run else None
    batch_plans = {}
    phase = run["queue"]["phase"] if run else None
    if run and (commission := run["queue"].get("wholeBrief")):
        import brief_batch
        import batch_queue
        folder, roster = brief_batch.reopen(root, commission)
        if blocked := batch_queue.exclusion(home, queue_state.read(home), roster["positions"]):
            raise Problem(blocked)
        generation = brief_batch.generation(folder)
        authorized = (generation or roster)["positions"]
        batch_plans = {row["url"]: row for row in authorized if row["assessment"] == (assessment or "original")
                       and row.get("kind", "work") == "work"}
        if phase == "domain":
            setup = brief_batch.receipt(folder, "setup")
            if not setup or setup["seal"] != run["queue"]["input"]:
                raise Problem("the domain run needs its original sealed setup handoff")
            ready = {row["position"] for row in setup["positions"] if row["state"] == "ready"}
            batch_plans = {url: row for url, row in batch_plans.items() if row["position"] in ready}
        if any(url not in batch_plans for url in urls):
            raise Problem("the PR or assessment is outside this phase's runnable roster")
    if run and Path(run["folder"]).resolve() != root.resolve():
        raise Problem(f"register this case in the workspace of {parent_run}: {run['folder']}")
    if not run:
        root = home
    line = None  # the watcher's landed line, read when a new entry would be queued
    if (revision or correction) and len(set(urls)) != 1:
        raise Problem("a pinned revision selects one PR")
    result = []
    collector = None
    completed_files = []
    batch_id = proof_line.digest([urls, assessment] if assessment else urls)
    seen = set()
    for position, url in enumerate(urls, 1):
        if url in seen:
            continue
        seen.add(url)
        try:
            if assessment:
                try:
                    original = project_pr.lookup(root, url, revision or (batch_plans.get(url) or {}).get("revisions", {}).get("fix")
                                                 or (frozen[url]["revisions"]["fix"] if url in frozen else None))
                except project_pr.Problem:
                    if not pin_missing:
                        raise
                    original = pinned_pair(root, url, get or project_pr.github, **({"resolved": resolved} if resolved else {}))
                    if revision and not any(str(original.get(k, "")).startswith(revision) for k in ("after", "submittedHead")):
                        raise project_pr.Problem(f"the pull request resolves to {original.get('before')}..{original.get('after')}, "
                                                 f"not to the pinned revision {revision}") from None
                if original.get("blocker"):
                    raise project_pr.Problem(original["blocker"])
                record = {k: original[k] for k in ("schema", "url", "before", "after", "kind", "title", "submittedHead",
                                                   "targetTip", "method", "compare", "variant") if k in original}
                record["assessment"] = assessment
                if reuse_from:
                    record["reuseFrom"] = reuse_from
                missing = {"url": url, "assessment": assessment}
                for wanted in ({"parent": original["before"], "fix": original["after"]}, None):
                    stop = project_pr.folder({**missing, "requestedRevisions": wanted}) / "first-publication-stop.json"
                    if (root / stop).is_file():
                        record["discoveryStop"] = str(stop)
                        break
                record["previousReport"] = str(project_pr.folder(original) / "review.md")
                former = [json.loads(p.read_bytes()) for p in (root / project_pr.folder(original) / "assessments").glob("*/comparison.json")
                          if p.parent.name != assessment and (p.parent / "review.json").is_file()]
                if former:
                    prior = max(former, key=lambda r:r["submittedAt"])
                    record["previousReport"] = str(project_pr.folder(prior) / "review.md")
                if inputs is not None and inputs.get("previousReport") is not None:
                    # Under a view the earlier report is the one the view lists, by its own path, or none: never the
                    # latest other assessment's, which may be a sibling's and hidden from this worker. An ordinary
                    # view that lists none says nothing of it (None), and the report is the one found above.
                    record.pop("previousReport", None)
                    if isinstance(inputs.get("previousReport"), str):
                        record["previousReport"] = inputs["previousReport"]
            elif url in batch_plans and batch_plans[url]["revisions"]["fix"]:
                wanted = batch_plans[url]["revisions"]
                try:
                    record = dict(project_pr.lookup(root, url, wanted["fix"]))
                except project_pr.Problem:
                    record = project_pr.comparison(url, get or project_pr.github)
            else:
                record = dict(resolved) if resolved is not None else project_pr.comparison(url, get or project_pr.github)
        except project_pr.Problem as exc:
            if pin_missing and isinstance(exc, project_pr.Unreachable):
                raise   # a round's member (submit_member): an outage is nothing known about it, and no blocker of its own
            if assessment and revision:
                raise Problem(str(exc)) from None
            record = {"schema": "project-pr-comparison/v1", "url": url, "blocker": str(exc)}
        except (KeyError, TypeError, AttributeError) as exc:
            record = {"schema": "project-pr-comparison/v1", "url": url,
                      "blocker": f"incomplete GitHub comparison metadata; recover the missing revision field ({exc})"}
        if resolved and (record.get("before"), record.get("after")) != (resolved["before"], resolved["after"]):
            raise Problem("the registered comparison differs from the retained merge receipt")
        if assessment and record.get("blocker"):
            record["assessment"] = assessment
            if reuse_from:
                record["reuseFrom"] = reuse_from
            if url in frozen and all(frozen[url]["revisions"].values()):
                record["requestedRevisions"] = frozen[url]["revisions"]
        elif url in frozen and {"parent": record.get("before"), "fix": record.get("after")} != frozen[url]["revisions"]:
            raise Problem("the resolved comparison differs from the selected generation")
        if url in batch_plans and batch_plans[url]["revisions"]["fix"] and batch_plans[url]["revisions"] != {
                "parent": record.get("before"), "fix": record.get("after")}:
            raise Problem("the registered comparison differs from the commissioned position")
        directory = project_pr.folder(record)
        name = project_pr.run_name(record)
        made = None
        prepared_routing = None
        stood = None if parent_run else standing(root, directory)
        if not record.get("blocker") and not (root / directory / "comparison.json").is_file():
            prepared_routing = project_routing.assess(record, audit, get or project_pr.github)
        with locked(home) as data:
            path = root / directory / "comparison.json"
            if path.is_file() and record.get("kind") and json.loads(path.read_text()).get("kind") != record["kind"]:
                record["variant"] = record["kind"]
                directory, name = project_pr.folder(record), project_pr.run_name(record)
                path = root / directory / "comparison.json"
            reserve_cases(data, [str(directory)], run)
            if not path.is_file():
                if merge_origin:
                    record["mergeIntake"] = merge_origin
                if parent_run:
                    record["parentRun"] = parent_run
                previous = project_pr.history(root, url)
                record.update(submittedAt=datetime.now(timezone.utc).isoformat(timespec="microseconds"), entry=name)
                if previous and not assessment and (inputs or {}).get("previousReport") is None:
                    record["previousReport"] = str(project_pr.folder(previous[0]) / "review.md")
                elif not assessment and isinstance((inputs or {}).get("previousReport"), str):
                    record["previousReport"] = inputs["previousReport"]
                # The project's hints: discovered for an ordinary submission (every hint file of the repository on the
                # line), and exactly the declared ones for a case under a view, whatever the line holds beside them.
                declared = None if inputs is None else inputs.get("projectHints")
                hints = project_pr.project_hints(root, url) if declared is None else list(declared)
                if hints and (not assessment or declared is not None):
                    record["projectHints"] = hints
                if inputs is not None and inputs.get("view"):
                    record["view"] = inputs["view"]
                path.parent.mkdir(parents=True, exist_ok=True)
                files = [str(directory / "comparison.json")]
                if not record.get("blocker"):
                    routing = prepared_routing or project_routing.assess(record, audit, get or project_pr.github)
                    if url in frozen and routing != frozen[url]["routing"]:
                        raise Problem("the pinned source no longer reproduces the supplied generation")
                    import project_evidence
                    if amendment:
                        project_evidence.write(path.parent / "routing-before.json", routing)
                        routing = project_routing.amend(routing, amendment)
                        project_evidence.write(path.parent / "routing-correction.json", amendment)
                        files.extend(str(directory / n) for n in ("routing-before.json","routing-correction.json"))
                    record["routingSha256"] = project_routing.digest(routing)
                    project_evidence.write(path.parent / "routing.json", routing)
                    files.append(str(directory / "routing.json"))
                    if routing["decision"] != "scope":
                        record["setup"] = project_pr.setup_request(root, record)
                        if record["setup"].get("created"):
                            files.append(record["setup"]["request"])
                seed = path.parent / f"{name}-urls.md"
                note = (f"\nThe frozen routing decision is `{directory}/routing.json` "
                        f"with digest `{record['routingSha256']}`.\n" if record.get("routingSha256") else "")
                project_pr.atomic_text(seed, f"# Proof Workflow\n\n{url}\n\n## Pinned comparison in `{files[0]}`\n{note}")
                project_pr.atomic_text(path, json.dumps(record, indent=2) + "\n")
            else:
                record = json.loads(path.read_text())
                if inputs is not None and (record.get("view") or {}).get("sha256") != (inputs.get("view") or {}).get("sha256"):
                    raise Problem(f"{directory} was submitted under {'the view ' + record['view']['name'] if record.get('view') else 'no declared view'}"
                                  f", and this submission declares {'the view ' + inputs['view']['name'] if inputs.get('view') else 'none'}: "
                                  f"a comparison keeps the view it was submitted with, and another view is another assessment")
                seed = path.parent / f"{name}-urls.md"
                files = [str(directory / "comparison.json")]
                if record.get("routingSha256"):
                    routing = project_routing.checked(path.parent, record)
                    if url in frozen and (routing.get("supersedes") or record["routingSha256"]) != frozen[url]["routingSha256"]:
                        raise Problem("this assessment key is frozen to another source decision")
                    if routing.get("correctionSha256") != (project_routing.digest(amendment) if amendment else None):
                        raise Problem("this assessment key already has a different source correction")
                    if record.get("reuseFrom") != reuse_from:
                        raise Problem("this reassessment key is frozen to another evidence registration")
                    if assessment and routing["auditRequested"] != audit:
                        raise Problem("this reassessment key already has a different audit choice")
                    files.append(str(directory / "routing.json"))
                if record.get("setup", {}).get("created"):
                    files.append(record["setup"]["request"])
                if (not parent_run and not reuse_from and record.get("routingSha256") and routing["decision"] == "scope"
                        and any(e.get("project") == str(directory) and "publish" in e.get("done", [])
                                for e in dead_letter.everywhere(data))):
                    import project_review
                    if project_review.published_scope(path.parent, record):
                        result.append(project_status(root, url, selected=record))
                        continue
            if parent_run:
                # Only prepare explicitly requested reuse. The parent decides what to run and
                # reports the outcome in its closing message, including an unsuccessful proof.
                if reuse_from and record.get("reuseFrom") != reuse_from:
                    raise Problem("this reassessment key is frozen to another evidence registration")
                if reuse_from and not record.get("blocker"):
                    if not record.get("routingSha256"):
                        raise Problem("reusing evidence requires a frozen routing decision")
                    import immutable
                    import project_assessment
                    plan = project_assessment.register(root, record, routing, reuse_from)
                    project_assessment.recover_inputs(root, record, reuse_from)
                    immutable.publish(path.parent / "plan.json", immutable.encoded(plan))
                result.append(project_status(root, url, selected=record))
                continue
            reviews_before = project_pr.wrote(root / directory)  # what stands at the review's paths before this submission writes
            if assessment and record.get("blocker"):
                import project_review
                if record.get("reuseFrom") != reuse_from:
                    raise Problem("this reassessment key is frozen to another evidence registration")
                project_review.record_publication_stop(root, record, record["blocker"])
                own_reviews(root, name, directory, reviews_before)
                completed_files.append(str(directory))
            elif record.get("routingSha256") and (routing["decision"] == "scope" or reuse_from):
                import project_evidence
                import project_review
                import immutable
                try:
                    if reuse_from:
                        import project_assessment
                        plan = project_assessment.register(root, record, routing, reuse_from)
                        completed_files.extend(project_assessment.recover_inputs(root, record, reuse_from))
                    else:
                        plan = project_routing.source_plan(record, routing)
                    immutable.publish(path.parent / "plan.json", immutable.encoded(plan))
                    if routing["decision"] == "scope":
                        handover = project_evidence.handoff(root, record, {})
                    else:
                        handover = {"schema": "project-reuse-handoff/v1", "url": url, "assessment": assessment,
                                    "revisions": routing["revisions"], "routingSha256": record["routingSha256"],
                                    "reuse": plan["reuse"], "tasks": []}
                    immutable.publish(path.parent / "handoff.json", immutable.encoded(handover))
                    if reuse_from and collector is None:
                        collector = project_evidence.job_setup.queue_view()
                    project_review.publish(root, record, collector or {"jobs": []})
                except (project_evidence.job_setup.Problem, OSError, KeyError, ValueError) as exc:
                    project_review.record_publication_stop(root, record, str(exc))
                    own_reviews(root, name, directory, reviews_before)
                    completed_files.append(str(directory))
                    result.append(project_status(root, url, selected=record))
                    continue
                own_reviews(root, name, directory, reviews_before)
                handoff_stage = "reuse-handoff" if reuse_from else "source-handoff"
                generation = proof_line.digest([str(directory),record["routingSha256"],project_routing.digest(plan)])
                immutable.publish(path.parent / "admission.json", immutable.encoded({
                    "schema":"project-routing-admission/v1","case":str(directory),"generation":generation,
                    "assessment":assessment,"planSha256":project_routing.digest(plan),
                    "routingSha256":record["routingSha256"],"handoffSha256":project_routing.digest(handover),
                    "handoff":"reuse-handoff" if reuse_from else "source-handoff","newSetupTasks":0,"newProofJobs":0}))
                if not any(e["name"] == name for e in dead_letter.everywhere(data)):
                    queue_state.enqueue(data, {**queue_state.new_entry(name), "ended": now(), "added": record["submittedAt"],
                                            "project": str(directory), "source": str(seed), "copy": str(seed.relative_to(root)),
                                            "settings": {},
                                            "disposition": plan["route"]["kind"], "submission": {"batch": batch_id, "position": position}})
                    log(root, handoff_stage, name, project=str(directory), decision=record["routingSha256"])
                direct_entry = next(e for e in dead_letter.everywhere(data) if e["name"] == name)
                queue_state.assign_generation(direct_entry, generation)
                queue_state.transition(direct_entry, "publish-handoff", "queue", "assessment published", step=handoff_stage)
                if direct_entry["state"] != "done":
                    queue_state.transition(direct_entry, "complete", "queue", "direct handoff published")
                if reuse_from:
                    completed_files.append(str(directory))
                else:
                    commit(root, [str(directory), LOG], "Publish the project review from its registered evidence", record["url"])
            elif record.get("blocker"):
                review = directory / "review.md"
                if not (root / review).exists():
                    (root / review).write_text(project_pr.open_placeholder(record))
                    own_reviews(root, name, directory, reviews_before)
                files.extend([str(seed.relative_to(root)), str(review)])
                if not any(e["name"] == name for e in dead_letter.everywhere(data)) and not (root / LOOPS / f"{name}-brief.md").exists():
                    made = make_entry(root, data, seed, name=name, over={"generate": run_record.GENERATE_MODEL}, auto=("generate",))
                    queue_state.update_entry(made, project=str(directory), projectFiles=files)
            elif not any(e["name"] == name and e["state"] != "removed" for e in dead_letter.everywhere(data)):
                # Reported already, by the rule `next` settles an entry with: the review is on the landed line, in
                # state reported, for this pull request, these revisions and this assessment. Until 2026-12-03 any
                # reported review.json in the working copy counted, whatever it was a review of.
                line = line or Landed(root)
                if reported_for(record, line.json(str(directory / "review.json")))[0]:
                    result.append(project_status(root, url, selected=record))
                    continue
                written = root / LOOPS / f"{name}-brief.md"
                recover = written.is_file()
                if recover:
                    saved = subprocess.run(["git", "-C", str(root), "show", "HEAD:" + str(written.relative_to(root))],
                                           capture_output=True)
                    if saved.returncode or saved.stdout != written.read_bytes():
                        raise Problem("the previous generated brief must be committed before it can be resumed")
                    prose = written.read_text()
                    if any(value not in prose for value in (url, record["before"], record["after"], record["setup"]["request"])):
                        raise Problem("the existing generated brief is for different project inputs")
                if any(e["name"] == name and e["state"] == "removed" for e in data["entries"]):
                    raise Problem(f"{name} was removed from this queue; its comparison record is still available")
                made = make_entry(root, data, seed, name=name, over={"generate": run_record.GENERATE_MODEL}, recover=recover, auto=("generate",))
                if recover:
                    queue_state.update_entry(made, recoveredGeneration=str(written.relative_to(root)))
                # No review.md is written here. Until 2026-12-04 a five-line placeholder was ("Queued for brief
                # generation"), at the path the review is later published at: a run that submits from inside itself
                # publishes there in its own workspace, and three of three such landings on 2026-12-03 conflicted on
                # it. The submission's record is the comparison, the routing and the list, which no publication
                # writes; `report` says how the entry stands and where the review will be until there is one.
                queue_state.update_entry(made, project=str(directory), projectFiles=files)
            # The watcher may run next immediately. Publish queue state only after its inputs are committed.
            if made:
                queue_state.update_entry(made, submission={"batch": batch_id, "position": position, "queue": shown(root / QUEUE)})
                if submitter:
                    queue_state.update_entry(made, generatorRun={**submitter, "by": who(), "at": now()})
                older = {str(project_pr.folder(p)) for p in project_pr.history(root, url)
                         if not assessment and project_pr.folder(p) != directory}
                superseded = [prior for prior in dead_letter.everywhere(data) if prior is not made and prior.get("project") in older
                              and prior.get("supersededBy") != str(directory)]
                for prior in superseded:
                    prior["supersededBy"] = str(directory)
                try:
                    queued(root, made)
                except Problem as exc:
                    # Spring #37234's first submission (2026-12-03, 22:21Z) left its comparison, routing, setup
                    # request and a line of the log on the line, and no entry: the step after its commit failed, and
                    # the queue was never saved. Either the entry can be named, or nothing of the submission is left.
                    mine = [made["copy"], *made.get("projectFiles", [])]
                    if on_the_line(root, mine):
                        queue_state.update_entry(made, submissionNote=f"its inputs are committed; what followed the commit failed: {exc}")
                        _said(f"warn: {name} is queued, its inputs are committed, and what followed the commit failed: {exc}")
                    else:
                        queue_state.remove_entry(data, made)
                        for prior in superseded:
                            prior.pop("supersededBy", None)
                        left = withdrawn_submission(root, directory, name, stood, record)
                        raise Problem(f"{name} was not submitted, and nothing of it is left on the line or in the queue"
                                      + (f" (kept, as they were there before: {', '.join(left)})" if left else "")
                                      + f": {exc}") from None
            elif record.get("blocker") and not assessment:
                commit(root, [*files, LOG], f"Record the open project comparison for {url}", record["blocker"])
        result.append(project_status(root, url, selected=record))
    # The same URL list can later resolve to new heads. Retain each resolved batch and its original ordering.
    batch_path, batch_bytes = batch_record(batch_id, urls, result)
    import immutable
    immutable.publish(root / batch_path, batch_bytes)
    if not parent_run:
        commit(root, [str(batch_path), *completed_files, LOG], "Record the revision pairs and input order of a project submission",
               "Each input position names its immutable project comparison, including duplicates and unresolved entries.")
    for row in result:
        if parent_run:
            row.update(parentRun=parent_run, queueEntry=None)
        row["submissionBatch"] = batch_id
    return result
