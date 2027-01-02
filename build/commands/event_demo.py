"""Exercise the local event path. Only run as a script in a trusted checkout."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import uuid

TOOLS = Path(__file__).resolve().parents[2] / "llm-dlc/tools"
ROOT = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
from factory_events import Events, Group, Java, digest, identity, job_activity


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def call(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


def remember(folder, stage, head):
    """Save the exact journal head so readers can revisit this stage in the final copy."""
    (folder / "heads" / stage).write_text(head + "\n", encoding="ascii")
    print(stage.replace("-", " ").capitalize(), "head", head)


def git(*args):
    return call("git", *args)


def commit(message, *files):
    if files:
        git("add", "--", *files)
    tree = git("write-tree")
    parent = ["-p", "HEAD"] if files else []
    tip = git("commit-tree", tree, *parent, "-m", message)
    git("update-ref", "HEAD", tip)
    return tip


def start(folder):
    os.umask(0o077)
    path = os.pathsep.join([str(Path(sys.executable).parent), str(Path(shutil.which("git")).parent), os.defpath])
    root = folder / "project"
    root.mkdir()
    os.environ.clear()
    os.environ.update(HOME=str(folder), TMPDIR=str(folder), PATH=path, XDG_STATE_HOME=str(folder / "state"),
                      ITL_ORIGINALS_OFF="1", VERIFY_MACHINE_CONFIG="", VERIFY_REPO=str(root),
                      GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="",
                      GIT_COMMITTER_NAME="Local", GIT_COMMITTER_EMAIL="local@example.invalid",
                      GIT_AUTHOR_NAME="Local", GIT_AUTHOR_EMAIL="local@example.invalid")
    os.chdir(root)
    git("init", "-q", "--template=", "--initial-branch=develop")
    base = commit("Local boundary")
    return root, base


def discovery(history, folder, pair):
    """Use the ordinary CLI with fixture responses and the retained comparison."""
    import discovery_events
    start, end, at = "2026-11-29T00:00:00Z", "2026-11-30T00:00:00Z", "2026-12-01T00:00:00Z"
    repo = dict(id=70001, name="apache/commons-io")
    pr = dict(number=879, url=pair["url"], baseRefName="master", headRefOid=pair["submittedHead"],
              baseRefOid=pair["targetTip"], merged=True, state="MERGED", mergedAt=start, updatedAt=start,
              commits=dict(totalCount=1), changedFiles=1, title="Fixture title",
              mergeCommit=dict(oid=pair["after"], parents=dict(totalCount=1, nodes=[dict(oid=pair["before"])])))
    replies = {
        "/repos/apache/commons-io": repo, "/repositories/70001": repo,
        "/repositories/70001/pulls?state=closed&sort=updated&direction=desc&per_page=50&page=1":
            dict(rows=[dict(number=879, repository=70001, merged=start, updated=start)], next=None),
        "details/70001/879": dict(name=repo["name"], rows=[pr]),
        "/search/issues?q=repo%3Aapache%2Fcommons-io%20is%3Apr%20is%3Amerged%20merged%3A2026-11-29T00%3A00%3A00Z..2026-11-29T23%3A59%3A59Z&per_page=100&page=1":
            dict(total=1, next=None, incomplete=False, rows=[dict(number=879, merged=start, url=pair["url"])]),
    }
    tape = folder / "replay.json"
    tape.write_text(json.dumps(dict(schema="github-merge-reads/v1", startedAt=at,
        reads={key: dict(at=at, endpoint=key, data=value) for key, value in replies.items()})))
    command = [sys.executable, TOOLS / "merge_discovery.py", "--state", folder / "discovery"]
    env = dict(os.environ, ITL_EVENT_CLI=history.executable)
    interval = ["--start", start, "--end", end]
    call(*command, "enroll", repo["name"], "--start", start, "--replay", tape, env=env)
    call(*command, "poll", "70001", "--replay", tape, env=env)
    call(*command, "reconcile", "70001", *interval, "--replay", tape, env=env)
    rows = history.read()
    call(*command, "reconcile", "70001", *interval, "--replay", tape, env=env)
    require(history.read() == rows and "Fixture title" not in json.dumps(rows), "unsafe discovery retry")
    native = json.loads(call(*command, "status", "70001", *interval, "--as-of", at))
    doc = discovery_events.status(rows, repo["id"], start, end, at)
    row, = doc["rows"]
    require(doc["rosterDigest"] == native["rosterDigest"] and doc["intervalCoverage"]["confirmed"] == 1
            and row["comparison"] == [pair["before"], pair["after"]] and row["consumerDisposition"] == "shadow",
            "recorded poll and independent search disagree")
    print("Discovery cut", doc["history"]["cut"], "selected by the fixture reviewer", row["event"])
    return row["event"]


def intake(history, folder, case, client):
    from factory.briefs import brief_inbox
    from factory.briefs import brief_queue
    from factory.briefs import brief_intake
    import intake_events
    from factory.briefs import intake_delivery

    observed = discovery(history, folder, case.pair)
    remember(folder, "discovery", history.changes()["head"])
    group = Group(history)
    name = "local-recheck"
    root = history.root
    require(root == folder / "project" == Path.cwd() and not (root / ".jj").exists(), "expected the demo repository")
    for source in (brief_queue.KINDS, brief_queue.PROMPT_TEMPLATE.format("aspirational-product")):
        Path(source).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, source)
    submitted = brief_inbox.INBOX / "manual/local-recheck.md"
    submitted.parent.mkdir(parents=True)
    submitted.write_text("# Recheck the retained Commons IO comparison.\n\n## Stopping point\nCheck the claim count.\n")
    submitted.with_suffix(".intake.md").write_text("Private advice for the fixture reviewer.")
    # The reviewer is scripted. Git plumbing replaces the site's jj commit service.
    # Intake still checks the preview, commits its exact paths and verifies each blob.
    api = SimpleNamespace(**vars(brief_queue))
    api.who = lambda: "fixture reviewer"
    api.person_or_watcher = lambda what: require(root == Path.cwd() == folder / "project", "outside the fixture")
    api.commit = lambda root, paths, title, body: commit(title, *paths)
    api.Landed = lambda root: SimpleNamespace(commit=git("rev-parse", "HEAD"))
    api.landed_bytes = lambda root, path, rev: subprocess.check_output(["git", "cat-file", "blob", rev + ":" + path])
    model = {"codex": "gpt-6.3-astra", "agy": "gemini-4-carbon", "claude": "claude-opus-5-6"}[client]
    args = api.queue_parser().parse_args(["intake", "preview", name, "--set", "client=" + client,
        "--set", "model=" + model, "--set", "effort=high", "--set", "session=new", "--set", "review=none"])
    view = brief_intake.prepare(api, root, api.read(root), args)[0]
    require(not intake_events.briefs(history.read()), "preview appeared as an admission")
    args.confirm = view["preview"]
    os.environ.update(ITL_EVENT_CLI=history.executable, ITL_EVENT_INPUT=observed)
    try:
        receipt = intake_delivery.apply(api, root, args, brief_intake.prepare)
        retry = intake_delivery.apply(api, root, args, brief_intake.prepare)
    finally:
        del os.environ["ITL_EVENT_CLI"], os.environ["ITL_EVENT_INPUT"]
    require(retry["alreadyAdmitted"] and retry["revision"] == receipt["commit"], "intake retry changed the selection")
    (folder / "admission.json").write_text(json.dumps(receipt))
    recorded = history.read()
    require("Private advice" not in json.dumps(recorded), "intake note entered the journal")
    report, = intake_events.briefs(recorded)
    admission = report["admission"]
    require(admission["commit"] == receipt["commit"] and observed in admission["inputs"]
            and all(view["settings"][k] == v for k, v in report["settings"].items())
            and all(view["origins"][k] == v for k, v in report["origins"].items()), "admission differs from review")
    intake_events.restore(group, root, name, receipt)
    require(group.flush() == [], "reimport changed the admission")
    print("Reviewed brief", name, "admitted at", receipt["commit"], admission["event"])
    return admission["event"], report["settings"]


def questions(root, url):
    from contextlib import redirect_stdout
    from io import StringIO
    import project_plan
    with redirect_stdout(StringIO()) as output:
        require(project_plan.main(["check", url], root=root) == 0, "plan check failed")
    return json.loads(output.getvalue())["questions"]


def provider(client):
    # Runs only inside this demo's explicitly selected client stand-in.
    import claim_events
    comparison, = Path("verification/projects").glob("**/comparison.json")
    checked = questions(Path.cwd(), json.loads(comparison.read_bytes())["url"])
    history, invocation = Events.launched()
    plan, = claim_events.claims(history.read())
    action, = plan["actions"]
    require(action["invocation"] == invocation and action["selection"] == os.environ["ITL_EVENT_INPUT"]
            and [c["claim"] for c in plan["claims"]] == [q["id"] for q in checked]
            and [c["event"] for c in plan["claims"]] == Path("claims.txt").read_text().splitlines(),
            "the job must count the registrations checked by this attempt")
    for _ in range(2):
        result = call(sys.executable, ROOT / "jobs/pipeline.py", "submit", "--manifest", "batch.json",
                      "--json")
        require(len(json.loads(result)["jobs"]) == 1, "expected one job")
    if client == "agy":
        from factory.clients import agy_standin
        return agy_standin.main()
    if client == "claude":
        require(sys.argv[1] == "-p" and sys.argv[3] == "--session-id", "unexpected Claude launch")
        session = sys.argv[4]
        log = Path(os.environ["CLAUDE_HOME"]) / (session + ".jsonl")
        log.parent.mkdir()
        tool = dict(type="tool_use", id="submit", name="Bash", input={"command": "fixture"})
        result = dict(type="tool_result", tool_use_id="submit", is_error=False)
        with log.open("w") as out:
            for row in [dict(type="system", subtype="init"),
                        dict(type="assistant", message=dict(role="assistant", content=[tool])),
                        dict(type="user", message=dict(role="user", content=[result])),
                        dict(type="result", subtype="success")]:
                print(json.dumps(dict(row, session_id=session)))
                if row["type"] in ("assistant", "user"):
                    print(json.dumps(dict(row, sessionId=session)), file=out)
        return 0
    from factory.clients import codex_standin
    return codex_standin.main()


def agent(history, folder, selected, plan, writer):
    # The foreground wrapper and the provider session have distinct identities.
    cli = history.executable
    client = plan["client"]
    require(client in ("codex", "agy", "claude") and plan["session"] == "new", "unexpected client plan")
    session = str(uuid.uuid4())
    runner = folder / "standin"
    runner.write_text(f"#!{sys.executable} -I\nimport runpy\nraise SystemExit(runpy.run_path({str(Path(__file__).resolve())!r})['provider']({client!r}))\n")
    runner.chmod(0o700)
    settings = dict(isolation="none", link=[], after_collect=[], handover="off", memory_floor="0",
                    readiness_dir=str(folder / "readiness"), workers=1, cpus=1, memory="1G", job_memory_max="512M")
    Path("verification").mkdir(exist_ok=True)
    Path("verification/pipeline.toml").write_text("[runner]\n" + "".join(
        f"{k} = {json.dumps(v)}\n" for k, v in settings.items()))
    manifest = json.loads((ROOT / "jobs/fixtures/batch-49.json").read_bytes())
    manifest.update(batch="event-check", title="Index retained evidence", rows=manifest["rows"][:1],
                    submitted={"by": "local client", "run": "local-recheck"})
    manifest["template"].update(title="Index registered claims", description="Count the retained registered claims.",
        steps=[dict(name="index", run="wc -l < claims.txt > count.txt", phase="build")], outputs=["count.txt"])
    Path("batch.json").write_text(json.dumps(manifest))
    prompt = "Check the registered claims, submit the manifest and confirm reuse."
    Path("instructions").write_text(prompt)
    import run_events
    from factory.briefs import writer_runs
    from unittest.mock import patch
    # The demo process stands in for the detached controller. Its writer
    # registers, reserves and acknowledges the leg before the client starts.
    run = writer_runs.Run(history.root, "local-recheck")
    queue = dict(entry=run.name, phase="domain")
    args = SimpleNamespace(queue_record=json.dumps(queue), prompt=prompt)
    command = writer_runs.register(writer, None, run, args)
    intent = command["id"]
    require(writer_runs.reserve(writer, run, command), "missing launch reservation")
    run.update(session=session, folder=str(history.root), launchIntent=intent, queue=queue,
               memberGeneration=command["payload"]["memberGeneration"])
    writer_runs.started(writer, run, intent, os.getpid())
    leg = run_events.record(writer, run, intent, history)
    require(run_events.record(writer, run, intent, history) == leg, "repeated start changed the binding")
    launch = history.changes()["head"]
    remember(folder, "launch", launch)
    prefix = [cli, "run", "--events-if-available", "--instructions", "instructions", "--label", "check the plan and submit twice"]
    settings = ["--model", plan["model"], "--effort", plan["effort"]]
    env = dict(os.environ, ITL_EVENT_REQUEST="index-claims", ITL_EVENT_INPUT=selected, ITL_EVENT_LEG=leg)
    env[client.upper() + "_HOME"] = str(folder / "provider")
    if client == "claude":
        import claude_events
        # Supply only the local executable. The loop already has this copy
        # of the stream, which it discards after checking the result.
        with tempfile.TemporaryDirectory(dir=folder) as scratch:
            stream = Path(scratch) / "turn"
            marker = Path(scratch) / "invocation"
            with stream.open("wb") as out:
                subprocess.run([*prefix, "--tools", "claude", "--", sys.executable, "-I",
                                TOOLS / "claude_events.py", "launch", "1", "cycle", "--notify", marker, runner, "-p", prompt,
                                "--session-id", session, *settings, "--output-format", "stream-json", "--verbose"],
                               env=env, stdin=subprocess.DEVNULL, stdout=out, check=True)
            step = marker.read_text(encoding="ascii")
            claude_events.confirm(history, step, 0, stream)
            require(not claude_events.confirm(history, step, 0, stream), "duplicate Claude confirmation")
    else:
        call(*prefix, "--", sys.executable, TOOLS / "agent_client.py", "run", "--client", client, "--session", session,
             *settings, prompt, env={**env, "AGENT_CLIENT_" + client.upper(): str(runner),
                 client.upper() + "_STANDIN_STATE": str(folder / "client"),
                 "CODEX_STANDIN_USAGE": "10,2", "AGENT_CLIENT_HOOKS": "off"})
    with patch.object(writer_runs, "release_host_budget"):
        writer_runs.ended(writer, run, intent, 0)
    run_events.record(writer, run, intent, history, ended=True)
    import client_events
    observed = history.read()
    require(prompt not in json.dumps(observed), "prompt text entered the journal")
    turn, = client_events.turns(observed)
    require(turn["client"] == client and turn["session"] == session and turn["supplied"] and turn["thread"]
            and turn["result"]["outcome"] == "success" and turn["promptSha256"] == digest(prompt.encode()),
            "missing client observations")
    started, = run_events.legs(history.read(at=launch), [])
    ended, = run_events.legs(observed, [turn])
    require(started["binding"] == leg and started["admission"] and not started["end"]
            and ended["end"]["outcome"] == "clean" and ended["command"] == intent
            and ended["turns"][0]["client"] == client and ended["turns"][0]["selection"] == turn["selection"],
            "controller and client disagree")
    require(turn["inputs"] == [selected, leg] and len(turn["submissions"]) == 2
            and turn["tools"][0]["exit"] == (0 if client == "codex" else None)
            and turn["tools"][0]["start"] and turn["tools"][0]["finish"], "incomplete turn activity")
    inv = turn["invocation"]
    rows = history.read(focus=inv, source_prefixes="jobs/", kinds="JobResolved")
    require([r["data"]["file_action"] for r in rows] == ["write", "reuse"], "missing submission observations")
    from factory.clients import agent_client
    import factory_events
    bound = session if client == "claude" else agent_client.binding(session, history.root)["thread"]
    require(bound == turn["thread"], "recorded client binding differs")
    # Only the synthetic client writes here. Use the ordinary capture receipt.
    # Provider lookup and original transcript archival stop at the local fixture.
    from capture_store import CaptureStore, capture_session
    import redactor
    from factory.older import sync
    os.environ.update(ITL_ORIGINALS_OFF="", ITL_ORIGINALS_HOME=str(folder / "archive"))
    try:
        pattern = {"codex": "sessions/*/*/*/rollout-*.jsonl", "claude": session + ".jsonl",
                   "agy": "brain/*/.system_generated/logs/transcript_full.jsonl"}[client]
        log, = (folder / "provider").glob(pattern)
        services = SimpleNamespace(
            traces=SimpleNamespace(transcript_of=lambda sid: log, sid_of=sync.sid_of, transcripts_of=sync.transcripts_of,
                                   seal_transcripts=lambda paths: None),
            state=SimpleNamespace(Redactor=lambda at: redactor.Redactor(([], "fixture"), {}), full_audit=lambda _: False))
        receipt = capture_session(services, writer, turn["thread"])
        store = CaptureStore()
    finally:
        os.environ["ITL_ORIGINALS_OFF"] = "1"
    (folder / "capture.json").write_text(json.dumps(receipt))
    for expected in (2, 0):
        group = Group(history)
        link = factory_events.import_capture(group, turn["result"]["event"], receipt, store)
        require(len(group.flush()) == expected, "unexpected capture import")
    captured, = client_events.turns(history.read())[0]["captureDetails"]
    require(captured["link"] == link and captured["cutId"] == receipt["cuts"][0]["cutId"]
            and captured["lines"] > 0, "missing sealed provider capture")
    return inv, rows


def release(group, writer, base, revision, folder):
    import finding_decisions
    import publication_guard
    import writer_events

    source = dict(path="verification/fixture.txt", revision=revision, claim="local-rounding")
    proposal = dict(source=source, title="Rounding at a tie", subject="Synthetic helper", summary="A tie rounds up.",
                    date="2026-12-14", assessor="fixture", review="reviewed", interpretation="intended",
                    surface="internal", impact="not-demonstrated", origin="unknown", upstream="unchecked",
                    action="hold", issues=[], fixes=[], public=True, lastTested=None, obligation="Round ties up",
                    prediction="Two", scope="One input", control="One rounds to one", reach="Fixture",
                    limits="Synthetic only", basis="Local example", rationale="Expected result",
                    search="No upstream", revisit="Rule changes", attack="no: the fixture rounds one fixed number offline",
                    checks=[dict(target="Fixture", result="source-only", detail="Tie rule", evidence="verification/fixture.txt")])
    _, decisions = finding_decisions.prepare(writer.root, [proposal], actor="local", rows={})
    (subject, decision), = decisions.items()
    writer_events.finding(group, subject, decision["assessments"])
    confirmation = decision["assessments"][-1]["revision"]
    with publication_guard.rehearsal(writer, base) as guard:
        for name, decision in [("summary.md", "clear"), ("held.md", "pending")]:
            guard.register("fixture/" + name, producer="writer_reviews", pin=revision,
                           inputs={"file/verification/fixture.txt": digest(Path("verification/fixture.txt").read_bytes()),
                                   "confirmation/local-rounding": confirmation},
                           outputs={name: Path(name).read_bytes()}, contributors=["fixture"],
                           answers={"fixture": decision})
        view = guard.project()
        require("held.md" not in view["paths"] and "summary.md" in view["paths"], "release selection changed")
        released = writer.call("cat-file", "blob", view["commit"] + ":summary.md")
        outputs = {"summary.md": released}
        destination = "viewer/local"
        authorization = guard.authorize(destination, outputs, generation=view["generation"], commit=view["commit"])
        guard.egress(authorization, destination, outputs, lambda: (folder / "published.md").write_bytes(released))
        return writer_events.disclosure(group, guard)


def time_registration(history, folder):
    """Measure one real local unittest, retaining the tested tree and the native timing."""
    from unittest.mock import patch
    sys.path.insert(0, str(ROOT / "lib/tools"))
    from build.checks import cost_inventory, cost_observations
    tree = git("rev-parse", "HEAD^{tree}")
    call(sys.executable, "-I", ROOT / "lib/tools/test_costs.py", "python", "test_registration.py",
         "--out", folder / "python.jsonl")
    with patch.dict(os.environ, {"ITL_EVENT_CLI": history.executable}):
        for _ in range(2):
            require(cost_observations.collect_raw(history.root, folder, "local-test", tree,
                                                  "demo", cost_inventory) == 1, "unexpected test count")
    shutil.copyfile(ROOT / cost_observations.BASELINE, history.root / cost_observations.BASELINE)


def preview_costs(history, folder):
    """The local estimate uses the outstanding request. Only the writer can settle it."""
    from unittest.mock import patch
    from build.checks import cost_events
    import test_costs
    request, = [r for r in history.read() if r["kind"] == "ProjectionRequested"
                and r["data"]["payload"]["handler"] == "test-costs"]
    dest = folder / "estimate.json"
    with patch.dict(os.environ, {"ITL_EVENT_CLI": history.executable, "ITL_EVENT_INPUT": request["id"]}):
        test_costs.write_estimate(history.root, dest)
    timing, asked, estimate = cost_events.observations(history.read())
    require(timing["kind"] == "TestTimingObserved" and timing["data"]["outcome"] == "passed"
            and asked["inputs"] == [request["id"]] and estimate["inputs"] == [asked["id"], timing["id"]]
            and estimate["data"]["inventorySha256"] == digest(dest.read_bytes()), "test estimate lost its inputs")
    print("Local estimate from one timing", estimate["id"])


def check_export(history, folder, result, tip):
    """Ask for the original count after the accepted line has moved on."""
    import project_evidence
    import factory_events
    job = result.receipt["id"]
    pipeline = ROOT / "jobs/pipeline.py"
    env = dict(os.environ, ITL_EVENT_CLI=history.executable, VERIFY_CGROUP_FILE=os.devnull)
    call(sys.executable, pipeline, "submit", "--purpose", "build", "--title", "Verify claim count",
         "--description", "Compare the count to the copy exported from the admitted receipt.",
         "--cpus", "1", "--memory", "128M", "--memory-limit", "256M", "--duration", "2s",
         "--run", f"cmp count.txt {result.directory}/outputs/count.txt", "--use-result", job,
         env=dict(env, ITL_EVENT_REQUEST="verify-count"))
    head = history.changes()["head"]
    remember(folder, "input-selection", head)
    pending, = [g for g in job_activity(history.read(at=head))[1]
                if any(r["request"] == "verify-count" for r in g["requests"])]
    pin = dict(job=job, canonicalCommit=tip, receiptSha256=digest(result.raw),
               result=identity("collector/" + job, digest(result.raw)))
    require(not pending["results"] and pending["requests"][0]["requestedResultInputs"] == [pin],
            "missing upstream selection before execution")
    commit("Check the exported result", "verification/jobs")
    call(sys.executable, pipeline, "run", "--rev", "HEAD")
    call(sys.executable, pipeline, "collect", "--json", env=env)
    group = Group(history)
    factory_events.job_result(group, project_evidence.JobOutput(history.root, pending["job"]))
    require(group.flush() == [], "reimport changed the observed export")
    return head, pending


def check_admission(roster, admission, brief):
    merge, = roster["rows"]
    require(merge["briefs"] == [dict(name="local-recheck", revision=1, event=admission["id"])]
            and merge["consumerDisposition"] == "shadow"
            and brief["admission"]["discoveries"][0]["event"] == merge["event"],
            "the brief and its shadow discovery no longer agree")


def review_publisher(writer, tip, command, admit):
    """Replace the site's jj submission service with local Git plumbing for one review."""
    def publish(authority, services, submission, before, files, message, *, fence, manifest, because):
        require(authority is writer and before == tip and submission == "review/" + command and not fence(None),
                "unexpected review submission")
        require(because == {tip}, "review did not follow the collected receipts")
        for name, data in files.items():
            path = Path(name)
            require(path.resolve().is_relative_to(writer.root), "review path outside fixture")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        revision = commit(message, *files)
        return admit(submission, revision, because=because, preparedManifest=manifest)

    return publish


def publish_review(history, folder, writer, base, case, result, local, submitted, job_commit):
    from factory.landing import commit_writer
    import project_evidence
    from factory.briefs import writer_attention
    from factory.landing import writer_effects
    import writer_events
    import writer_projections
    import writer_reviews
    from unittest.mock import patch
    from viewer_export.ledger_reader import coalesce_ledger_events

    def admit(label, tip, *, used=None, because=(), **extra):
        old = writer.ref(commit_writer.LINE)
        context = {"ITL_EVENT_CLI": history.executable}
        if used:
            context["ITL_EVENT_INPUT"] = used
        with patch.dict(os.environ, context):
            request = writer.request(label, old, tip, producer="fixture", because=because)
        attempt, = [row for row in writer_events.submissions(history.read()) if row["attempt"] == request["attempt"]]
        require(attempt["request"] and attempt["result"] is None and attempt["inputs"] == ([used] if used else []),
                "the submission was not observed independently of admission")
        receipt = writer.admit(request["attempt"], lambda *_: dict(
            bindings=[], changedPaths=writer.changes(old, tip), **extra))
        with writer.ledger() as db:
            writer.reconcile(db)
        return receipt

    job, = case.jobs
    original = project_evidence.JobOutput(ROOT, job)
    # The writer reopens this case's inputs from the selected commit.
    asset = Path(case.plan["route"]["asset"])
    target = json.loads((ROOT / asset / "target.json").read_bytes())
    members = [original.directory / "result.json", original.directory / "changes.diff",
               Path(case.path) / "handoff.json", Path("verification/batches") / (case.pair["entry"] + "-proof.json"),
               asset / "target.json", *(asset / path for path in target["preparation"]["capturedBuilds"].values())]
    for member in members:
        require(not member.is_absolute() and ".." not in member.parts, "unexpected retained input path")
        member.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / member, member)
    local_path = result.directory / "result.json"
    tip = commit("Collect local and retained receipts", *members, local_path, "verification/test-costs", "count.txt")
    admit("collect", tip, used=local)
    for consumer, handler in [("notify", writer_attention.landing), ("projections", writer_projections.schedule)]:
        work = writer_effects.work(writer, consumer, lambda e: handler(writer, e))
        require(work[0]["state"] == "done", f"{consumer} failed")
    require(admit("already-present", tip)["kind"] == "SubmissionSatisfied", "expected satisfied submission")
    with writer.ledger() as db:
        available, = [r for r in db.lookup() if r["kind"] == "ReviewEvidenceAvailable" and r.get("job") == job]
        records, deliveries = db.scan_events(), db.status()
        waiting = db.consumer_progress()
    # Import a scan before the review handler runs. Only the later, live scan
    # should trigger the progress refresh and its backlog summary.
    target = folder / "progress.json"
    writer_events.refresh(history, target, backlog=True)
    group = Group(history)
    links = writer_events.read_evidence_links(history, records, deliveries)
    pending_cut = writer_events.snapshot(group, records, deliveries, links=links)
    writer_events.flush_scan(group)
    require(not target.exists(), "import ran the progress handler")
    pending_head = history.changes()["head"]
    remember(folder, "review-pending", pending_head)
    requested, = writer_effects.work(writer, "review-intake", lambda e: writer_reviews.intake(writer, e),
                                     event=available["id"])
    require(requested["state"] == "done", "review intake failed")
    command = requested["result"]["reviewCommand"]

    publish = review_publisher(writer, tip, command, admit)
    with patch.object(writer_reviews.writer_outputs, "publish", publish):
        completed, = writer_effects.work(writer, "review", lambda e: writer_reviews.apply(None, writer, e))
    require(completed["state"] == "done", "review preparation or acceptance failed")
    with writer.ledger() as db:
        accepted = db.command(command)
        require(writer_reviews.covers(writer, accepted, available, git("rev-parse", "HEAD")),
                "published review did not cover the requested receipt")
        writer_reviews.cover_intake(writer, db, accepted)
    here = Java(history.root, history.root / case.path)
    here.register(group)
    here.collect(group)
    require(here.review_pin == accepted["answer"]["files"]["review.json"], "different review accepted")
    require(len(group.flush()) == 6, "review should add only its six conclusions")
    print("Accepted freshly prepared review", command)
    Path("summary.md").write_text("A tie rounds up.\n")
    Path("held.md").write_text("Private synthetic material.\n")
    Path("verification/fixture.txt").write_text("1.5 -> 2\n")
    revision = commit("Local disclosure fixture", "summary.md", "held.md", "verification/fixture.txt")
    admit("disclosure-fixture", revision)
    disclosures = release(group, writer, base, revision, folder)
    with writer.ledger() as db:
        records, deliveries = db.scan_events(), db.status()
        expected = db.consumer_progress()
    intake = [d for d in deliveries if d["consumer"] == "review-intake"]
    require(len(intake) == 2 and all(d["state"] == "done" for d in intake)
            and sum(d["detail"].get("state") == "covered" for d in intake) == 1, "incomplete review intake")
    links = {**disclosures, **writer_events.read_evidence_links(history, records, deliveries)}
    trigger = writer_events.snapshot(group, records, deliveries, links=links, live=True)
    preview_costs(history, folder)
    rendered = target.read_bytes()
    refresh = history.reaction(trigger, "consumer-progress")
    require(refresh["outcome"]["kind"] == "Completed"
            and refresh["outcome"]["data"]["sha256"] == digest(rendered), "refresh lost the delivered bytes")
    view = json.loads(rendered)
    require(view["consumers"] == expected, "writer consumer progress changed")
    completion = refresh["outcome"]["id"]
    summary = history.reaction(completion, "consumer-backlog")
    pending_counts = {c["consumer"]: c["outstanding"] for c in expected if c["outstanding"]}
    require(summary["outcome"]["kind"] == "Completed"
            and summary["outcome"]["data"] == dict(through=view["through"], pending=pending_counts),
            "pending counts differ from the writer")
    require(view["invalidations"] == json.loads(json.dumps(coalesce_ledger_events(records))), "viewer changed")
    import publication_guard
    rescanned = writer_events.disclosure(group, publication_guard.Guard(writer))
    require(rescanned == disclosures, "reopening disclosure changed the recorded support")
    writer_events.snapshot(group, records, deliveries, links=writer_events.read_evidence_links(history, records, deliveries))
    require(writer_events.flush_scan(group) == [], "writer import duplicated history")
    selection_head, selected_job = check_export(history, folder, result, tip)
    before = history.read()
    require("Private synthetic material" not in json.dumps(before), "held bytes entered history")
    releases = writer_events.releases(before)
    clear, pending, selection, delivery = releases
    require(clear["state"] == "clear" and pending["state"] == "pending"
            and clear["assessments"] == pending["assessments"]
            and clear["assessments"][0]["action"] == "hold"
            and list(selection["selected"].values()) == delivery["exactDecisions"] == [clear["decision"]]
            and delivery["manifest"] == commit_writer.key({"summary.md": digest((folder / "published.md").read_bytes())}),
            "delivery did not match its selection")
    target.unlink()
    copy = folder / "copy"
    copy.mkdir()
    archive = call(history.executable, "snapshot", copy)
    reader = Events(executable=history.executable)
    remember(folder, "final", reader.changes(offline=archive)["head"])
    require(reader.reaction(trigger, "consumer-progress", offline=archive) == refresh
            and reader.reaction(completion, "consumer-backlog", offline=archive) == summary
            and not target.exists(),
            "reopening the reaction changed the recorded outcome or rendered again")
    replay = reader.read(offline=archive)
    from build.checks import cost_events
    costs = [sys.executable, "-I", ROOT / "lib/tools/test_costs.py", "history",
             "--itl", history.executable, "--offline", archive, "--json"]
    timings = cost_events.observations(before)
    require(json.loads(call(*costs)) == timings and json.loads(call(*costs, "--at", pending_head)) == timings[:1],
            "offline cost view changed or included the later estimate")
    require(writer_events.releases(reader.read(offline=archive, **writer_events.RELEASE_EVENTS)) == releases,
            "offline release view changed")
    review, = [r for r in replay if r["kind"] == "ViewPublished"]
    attempts = writer_events.submissions(replay)
    require(attempts == writer_events.submissions(before), "offline submission view changed")
    collected, reused, published, _ = attempts
    edition, = published["result"]["reviews"]
    selected_input, = edition["receipts"]
    require(collected["inputs"] == [local] and collected["result"]["revision"] == tip
            and {r["job"] for r in collected["result"]["receipts"]} == {job, result.receipt["id"]}
            and reused["result"]["kind"] == "SubmissionSatisfied" and not reused["result"]["receipts"]
            and edition["case"] == case.path and edition["event"] == review["id"]
            and edition["reviewSha256"] == here.review_pin and selected_input["job"] == job,
            "writer lost the selected submission, its receipt bytes or accepted review")
    print("Collected two receipts in ITL", collected["result"]["event"])
    selected = history.read(offline=archive, focus=review["id"])
    require(sum(r["kind"] == "ClaimReviewed" for r in selected) == 6, "accepted review lost its evidence")
    prepared, = [r for r in selected if r["kind"] == "PrepareReview"]
    require(prepared["inputs"] == [here.registration, identity("writer/" + available["repository"], available["id"])],
            "review lost the selected job or registration")
    print("Accepted review in ITL", review["id"])
    roster = json.loads(call(sys.executable, TOOLS / "merge_discovery.py", "status", "70001",
                             "--history", archive, "--itl", history.executable, "--as-of", "2026-12-01T00:00:00Z"))
    require(roster["rows"][0]["event"] in {r["id"] for r in selected}
            and roster["lastCompleteFrontier"] == "2026-11-30T00:00:00Z", "review lost its discovery")
    import intake_events
    require(intake_events.briefs(before) == intake_events.briefs(replay), "offline brief projection changed")
    plan = call(sys.executable, TOOLS / "brief_queue.py", "intake", "show", "local-recheck",
                "--history", archive, "--itl", history.executable, "--at", pending_head)
    require(json.loads(plan)["revisions"] == intake_events.briefs(before), "offline intake decision changed")
    admission, = [r for r in selected if r["kind"] == "BriefAdmitted"]
    check_admission(roster, admission, intake_events.briefs(replay)[0])
    turns, jobs = job_activity(replay)
    live_turns, live_jobs = job_activity(before)
    require(jobs == live_jobs and turns == live_turns, "offline job or client projection changed")
    import claim_events
    require(claim_events.claims(before) == claim_events.claims(replay), "offline claim projection changed")
    import run_events
    legs = run_events.legs(replay, turns)
    require(legs == run_events.legs(before, live_turns), "offline controller projection changed")
    run_events.describe(legs)
    turn, = turns
    local_job, = [j for j in jobs if j["job"] == result.receipt["id"]]
    retained, = [j for j in jobs if j["job"] == job]
    receipt, = local_job["results"]
    original, = retained["results"]
    accepted_review, = original["acceptedReviews"]
    require("acceptedReviews" not in receipt and selected_input["result"] == original["event"]
            and len(original["outputs"]) == len(original["judgments"]) == 6
            and accepted_review["event"] == review["id"]
            and edition["judgments"] == accepted_review["judgments"] == [j["event"] for j in original["judgments"]],
            "the review must use the retained Java job and its six judgments alone")
    downstream, = [j for j in jobs if j["job"] == selected_job["job"]]
    checked, = downstream["results"]
    earlier_jobs = job_activity(reader.read(at=selection_head, offline=archive), downstream["job"])[1]
    require(earlier_jobs == [selected_job] and checked["status"] == "passed"
            and checked["resultInputsExported"] and checked["resultInputs"] == selected_job["requests"][0]["requestedResultInputs"]
            and receipt["consumers"] == [dict(job=downstream["job"], result=checked["event"],
                                               canonicalCommit=tip, exported=True)],
            "the second job lost its selected result or the runner's export acknowledgment")
    print("Verified exported count in", downstream["job"], "from", local_job["job"])
    require(len(turn["jobs"]) == 2 and legs[0]["turns"][0]["jobs"] == turn["jobs"]
            and not retained["requests"] and len(local_job["requests"]) == 2
            and all(t["job"] == local_job["job"] and [r["event"] for r in t["results"]] == [receipt["event"]]
                    for t in turn["jobs"])
            and all(r["turns"][0]["client"] == turn["client"] and r["turns"][0]["selection"] == turn["selection"]
                    for r in local_job["requests"]),
            "lost the client link to the shared result")
    tool, = turn["tools"]

    def offline(*args):
        return call(history.executable, *args, "--offline", archive, env=dict(os.environ, PATH=""))

    session = offline("show", "--tools")
    step = offline("show", turn["invocation"], "--tools")
    trace = offline("events", "--from", turn["invocation"])
    action, = turn["planActions"]
    def offline_turns(*args):
        return json.loads(call(sys.executable, "-I", TOOLS / "factory_events.py", "--itl", history.executable,
                               "turns", *args, "--offline", archive, "--json", env=dict(os.environ, PATH="")))

    require(offline_turns("--invocation", turn["invocation"]) == turns
            and legs[0]["turns"][0]["planActions"] == [action] and action["registration"] == here.registration
            and [e["job"] for e in action["executions"]] == [job]
            and [j["event"] for c in action["claims"] for j in c["judgments"]
                 if j.get("acceptedReviews") == [review["id"]]] == edition["judgments"],
            "the agent's plan check lost its registration, retained job or accepted sides")
    index = reader.sessions(offline=archive)
    recorded, = index["sessions"]
    linked_commit, = recorded["commits"]
    selection = reader.contributions(linked_commit, tools=True, offline=archive, at=index["head"])
    assertion, = selection["assertions"]
    require(linked_commit == job_commit and recorded["id"] == assertion["session"]
            and [i["id"] for i in recorded["invocations"]] == [turn["invocation"]]
            and not reader.sessions(offline=archive, at=submitted)["sessions"][0]["commits"],
            "session list lost the client or attributed a later commit before collection")
    linked, = offline_turns("--commit", job_commit)
    require(linked.pop("contribution") == dict(commit=job_commit, head=selection["head"],
                                               assertion=assertion["id"], session=assertion["session"])
            and linked == turn and assertion["invocation"] == turn["invocation"]
            and not reader.contributions(job_commit, offline=archive, at=submitted)["assertions"],
            "the bounded link did not lead to the submitting client")
    # The count check cites the independent collector receipt alongside
    # both resolutions. Following the client forward reaches the check
    # without attributing collection or the later export job to the client.
    kinds = ["PlanChecked", "JobResolved", "JobCollected", "ClaimCountChecked", "ViewPublished"]
    actions = [action["event"], *(r["event"] for r in local_job["requests"])]
    session_trace = reader.read(session=assertion["session"], offline=archive, at=submitted, kinds=kinds)
    commit_trace = reader.read(commit=job_commit, offline=archive, at=selection["head"], kinds=kinds)
    require([r["id"] for r in session_trace] == actions
            and [r["id"] for r in commit_trace] == [*actions, local, review["id"]]
            and receipt["event"] in commit_trace[-2]["inputs"], "lost the session path to the accepted review")
    print("Submission commit", job_commit)
    print("Checked plan from invocation", turn["invocation"])
    # A plan check cites application events and a process. Open each
    # reference at the submission head before following the later review.
    inputs = reader.inputs(action["event"], offline=archive, at=submitted)
    registration, caller, selected = inputs["inputs"]
    prior = reader.lookup([r["id"] for r in inputs["inputs"] if r["type"] == "event"],
                          offline=archive, at=inputs["head"])
    require(inputs["head"] == submitted and registration["id"] == here.registration
            and selected["id"] == turn["selection"]
            and caller == dict(id=turn["invocation"], type="invocation", session=recorded["id"])
            and prior[registration["id"]]["kind"] == "PlanRecorded"
            and prior[selected["id"]]["kind"] == "ContextSelected",
            "lost the registration, process or selection behind the plan check")
    context = offline("events", "inspect", turn["selection"])
    require(f'→ itl show {turn["invocation"]} --offline' in context
            and "full session → itl show " in step and turn["selection"] in step
            and action["event"] in step and all(r["submission"] in trace for r in local_job["requests"]),
            "cannot follow context selection to the submitting invocation")
    # The commit report includes the tool calls of its contributing
    # invocations. No per-step queries or provider access are needed.
    process, = selection["invocations"]
    reported, = process["turns"]
    call_record, = reported["tools"]
    require(process["session"] == assertion["session"] and process["id"] == turn["invocation"]
            and process["outcome"] == {"Exit": 0}
            and all(call_record[k] == tool[k] for k in ("tool", "start", "finish", "status", "exit"))
            and tool["finish"] in session, "session lost the client tool outcome")
    if turn["client"] == "claude":
        require(reported["basis"] == "stdout" and reported["result"] == turn["stream"],
                "session lost the foreground stream")
    else:
        require(reported["basis"] == "client" and reported["result"] == turn["result"]["event"]
                and all(reported[k] == turn[k] for k in ("selection", "supplied", "binding")),
                "session lost the client observations")
    earlier = offline("show", turn["invocation"], "--tools", "--at", submitted)
    automatic = reader.reactions(commit=job_commit, at=selection["head"], offline=archive)
    require([r["outcome"] for r in automatic] == [completion, summary["outcome"]["id"]]
            and reader.reactions(focus=turn["invocation"], offline=archive) == automatic
            and not reader.reactions(commit=job_commit, at=pending_head, offline=archive)
            and all(r["outcome"] in session and r["outcome"] in step and r["outcome"] not in earlier for r in automatic)
            and not reader.reactions(focus=turn["invocation"], at=submitted, offline=archive),
            "session lost the refresh or its follow-up")
    require(f'itl events inspect {tool["finish"]} --at {submitted}' in earlier
            and "→ itl why " not in earlier and "→ itl why " in session,
            "the earlier turn should precede the commit link")
    pending, = job_activity(reader.read(at=submitted, offline=archive))[0]
    check, = pending["planActions"]
    require(check["event"] == action["event"] and not check["executions"]
            and all(not c["judgments"] for c in check["claims"]), "premature evidence at submission")
    require(pending["jobs"] == [dict(j, results=[]) for j in turn["jobs"]],
            "the earlier turn should precede the matching receipt")
    from contextlib import redirect_stdout
    from io import StringIO
    from factory.older.sync_commands import writer as commands

    def status(*options):
        output = StringIO()
        with redirect_stdout(output):
            # No writer services are supplied. This command must require only the snapshot.
            require(commands.run(None, ["status", "--history", archive, "--itl", history.executable, *options]) == 0,
                    "offline progress unavailable")
        return json.loads(output.getvalue())

    earlier = status("--at", pending_head)
    require(earlier["consumers"] == waiting and earlier == status("--cut", pending_cut)
            and any(c["consumer"] == "review-intake" and c["outstanding"] == 2 for c in waiting)
            and not reader.reactions(at=pending_head, offline=archive), "review intake advanced on replay")
    rebuilt = status()
    require(rebuilt["consumers"] == expected and history.read() == before == replay, "replay changed history")
    target.write_text(json.dumps(rebuilt, sort_keys=True))
    require(json.loads(target.read_bytes()) == view, "rebuild changed the projection")
    print("Progress rebuilt from", archive)
    print("Pending", summary["outcome"]["data"]["pending"])
    print("Local delivery", (folder / "published.md").read_text().strip(), "Second item pending.")
    for row in replay:
        if row["kind"] == "ClaimReviewed":
            d = row["data"]
            print(d["claim"], d["side"], d["conclusion"], "·", row["id"])
        elif row["source"] == "reaction/consumer-progress":
            print("Automatic refresh", row["kind"], row["id"])
        elif row["source"] == "reaction/consumer-backlog":
            print("Backlog summary", row["kind"], row["id"])
    print(len(replay), "application events. Repeat import added zero.")


def advance(history, rows, cursor=None):
    """Keep the projection inputs and resume at a verified group boundary."""
    for page in history.pages(cursor):
        rows.extend(page["events"])
        cursor = page["through"]
    return cursor


def check_plan(history, case):
    """Use the generation command with no handoff, run directory or review in this checkout."""
    import claim_events
    directory = history.root / case.path
    directory.mkdir(parents=True)
    for name in ("comparison.json", "plan.json"):
        shutil.copyfile(case.directory / name, directory / name)
    os.environ["ITL_EVENT_CLI"] = history.executable
    try:
        checked = questions(history.root, case.pair["url"])
    finally:
        del os.environ["ITL_EVENT_CLI"]
    registered = []
    cursor = advance(history, registered)
    plan, = claim_events.claims(registered)
    require([c["claim"] for c in plan["claims"]] == [q["id"] for q in checked]
            and not plan["actions"] and not plan["executions"] and not any(c["reviews"] for c in plan["claims"]),
            "missing initial plan or premature result")
    print("Registered before setup", len(plan["claims"]), "claims", plan["revisions"][0]["event"])
    return [c["event"] for c in plan["claims"]], registered, cursor


def demo(folder, cli, client):
    root, base = start(folder)
    from factory.landing import commit_writer
    import factory_events
    writer = commit_writer.Authority(root)
    writer.initialize(base, "local-factory")
    history = Events(root, cli)
    (folder / "heads").mkdir()
    case = Java(ROOT, next((ROOT / "verification/projects/apache/commons-io/879").glob("*-*")))
    admitted, plan = intake(history, folder, case, client)
    require(plan["client"] == client, "unexpected client decision")
    group = Group(history)
    claims, observed, cursor = check_plan(history, case)
    remember(folder, "registration", cursor)
    Path("claims.txt").write_text("".join(c + "\n" for c in claims))
    selected = group.add("local-recheck", "selection", "ClaimsSelected",
                         {"sha256": digest(Path("claims.txt").read_bytes())}, admitted, *claims)
    group.flush()
    inv, rows = agent(history, folder, selected, plan, writer)
    job = rows[0]["data"]["returned"]["job"]
    cursor = advance(history, observed, cursor)
    submitted = cursor
    remember(folder, "submission", submitted)
    pending, = job_activity(observed)[0]
    checked, = pending["planActions"]
    require(checked["kind"] == "PlanChecked" and [c["event"] for c in checked["claims"]] == claims,
            "the agent checked different claims from the local count job")
    require([j["action"] for j in pending["jobs"]] == ["write", "reuse"]
            and all(j["job"] == job and not j["results"] for j in pending["jobs"]),
            "the turn should show both submissions before collection")
    Path("test_registration.py").write_text(
        "import unittest\nfrom pathlib import Path\nclass Registration(unittest.TestCase):\n"
        "    def test_three_claims(self): self.assertEqual(len(Path('claims.txt').read_text().splitlines()), 3)\n")
    job_commit = commit("Submit index", "verification/jobs", "verification/batches", "verification/pipeline.toml", case.path,
                        "batch.json", "claims.txt", "test_registration.py")
    time_registration(history, folder)
    call(cli, "link", "--invocation", inv, job_commit)
    print(call(cli, "show", inv))
    pipeline = ROOT / "jobs/pipeline.py"
    call(sys.executable, pipeline, "run", "--rev", "HEAD")
    call(sys.executable, pipeline, "collect", "--json", env={**os.environ, "ITL_EVENT_CLI": cli})
    import project_evidence
    result = project_evidence.JobOutput(root, job)
    require(result.receipt["status"] == "passed" and int(result.output("count.txt")) == len(claims),
            "index job failed or counted the wrong inputs")
    # Read the ordinary collector's observations before using the count.
    # Matching a reused submission to a receipt does not make it the cause.
    import job_events
    cursor = advance(history, observed, cursor)
    view, = job_events.progress(observed, job)
    execution, = view["results"]
    require(execution["receipt"] == digest(result.raw) and execution["collectedAt"] and
            execution["admittedAt"] and [r["event"] for r in view["requests"]] == [r["id"] for r in rows] and
            all(r["results"] == [execution["event"]] for r in view["requests"]), "job handoff incomplete")
    factory_events.job_result(group, result)
    require(group.flush() == [], "a retained receipt changed after collection")
    local = group.add("local-recheck", "use-count", "ClaimCountChecked",
                      dict(job=job, count=len(claims)), selected, checked["event"], execution["event"],
                      *(r["event"] for r in view["requests"]))
    require(case.register(group) == claims, "setup changed the claim identities")
    # Observe a collected execution before opening the retained review.
    import claim_events
    original, = (case.directory / "runs").glob("*/execution.json")
    case.execution(group, original.parent.name)
    group.flush()
    cursor = advance(history, observed, cursor)
    remember(folder, "execution", cursor)
    plan, = claim_events.claims(observed)
    retained, = job_activity(observed, original.parent.name)[1]
    receipt, = retained["results"]
    require(len(receipt["outputs"]) == 6 and "judgments" not in receipt and "acceptedReviews" not in receipt,
            "a worker output alone cannot establish a claim or an acceptance")
    require(all(len(c["attempts"]) == 2 and not c["reviews"] for c in plan["claims"]),
            "execution and review were not independent")
    print("Collected", original.parent.name, "before review")
    print("One local job, two requests.", job)
    publish_review(history, folder, writer, base, case, result, local, submitted, job_commit)
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--itl", type=Path, required=True)
    parser.add_argument("--keep", type=Path)
    parser.add_argument("--client", choices=("codex", "agy", "claude"), default="codex", help="local client stand-in")
    args = parser.parse_args()
    cli = args.itl.resolve(strict=True)
    if args.keep:
        folder = args.keep.resolve()
        require(not folder.is_relative_to(ROOT), "choose a directory outside this checkout")
        folder.mkdir(mode=0o700)
        demo(folder, cli, args.client)
    else:
        with tempfile.TemporaryDirectory(prefix="itl-factory-") as path:
            try:
                demo(Path(path).resolve(), cli, args.client)
            finally:
                os.chdir(ROOT)
