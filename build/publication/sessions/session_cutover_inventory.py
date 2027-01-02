"""Invented independent legacy projection, actual ITL replay and a fresh directory observer."""
from dataclasses import replace
from pathlib import Path
from contextlib import closing
from io import BytesIO
import sqlite3
import time

from factory import session_parity_fixture as old, session_store_fixture as stores
from factory.landing import session_parity as parity
from factory.services import session_archive as archive, session_archive_source as protected
from factory.services import session_archive_store as store, session_events, session_scale
from factory.services import session_store_parity as observer
from factory.services.session_cutover import Action, Import, Range, Shadow, Stop, STORES, need
from factory.services.session_archive_store import digest, encode


def readers():
    """New consumer of Q172's frozen supplement and Q175's request-bound writer."""
    from factory.session_occurrence_fixture import scene
    from factory.services import session_release, session_release_delivery
    from factory.services.session_capture import opaque, now

    layout = store.Layout(*(store.Location(opaque(), opaque(), 1, "fixture-" + name)
                            for name in ("sessions", "originals", "restricted")),
                          store.Location(session_release.location("replacement"),
                                         session_release.handle("disposable"), 1, "fixture-public"))
    with scene() as case, store.rehearsal(layout) as origin:
        case.primer(layout)
        case.rewrite()
        case.finish()
        reader = case.select()
        try:
            case.release_plan(reader)
        except session_release_delivery.Blocked:
            pass
        else:
            raise Stop("mixed release should be paused")
        refusals = 0
        for cut in (case.first, case.first_child, case.quiet, case.tail):
            try:
                case.grant(cut, "ordinary", layout.sessions)
            except session_events.Invalid:
                refusals += 1
        need(refusals == 4, "borrowed archive grant")
        _, request, target = case.grant(case.beta, "ordinary", layout.sessions)

        def current():
            return archive.Authority(case.owner.journal.read().view, {target["descriptor"]: "ordinary"},
                                     lambda _: False, lambda _: False)

        writer = protected.Writer(layout, origin, origin.reader, origin.writer, current)
        with case.select().archive_source(case.book, request, current, layout.sessions) as source:
            rows = writer.perform(request, source, writer.claim(60), attempt=opaque(), receipt=opaque(), occurred=now())
        case.prefix = case.owner.journal.append(*rows, expect=case.prefix.head)
        out = BytesIO()
        archive.Reader(layout, origin, origin.reader, current).restore(request, out)
        need(out.getvalue() == case.owner.verify(case.beta, materialize=True), "wrong exact occurrence")
        selected = case.select()
        expected = case.compare(selected)
        need(case.compare(case.read()) == expected, "reconstructed membership changed")
        corrected = case.correction(selected)
        return dict(members=len(expected[0]["members"]), refused=refusals, restored=out.tell(),
                    pendingBytes=expected[1]["pendingBytes"], afterCorrection=corrected.coverage()["history"]["occurrences"],
                    release="paused for unresolved obligations")


def _legacy(folder):
    docs, objects = old.example()
    # A reference from before capture descriptors existed remains a gap even on a perfect comparison.
    pin = old.write(folder, docs, objects)
    bundle = parity.Bundle(folder, pin)
    started = time.perf_counter_ns()
    audit = parity.audit(folder, pin)
    latency = time.perf_counter_ns() - started
    need(audit["status"] == "agrees", "legacy comparison gap")
    # Import source observations, never the candidate answer or object bodies.
    legacy = dict(protection=[], catalog=[], receipts=[])
    for name in bundle.sources:
        for item in parity._batches(bundle.load(name), bundle.cutoff):
            area = "catalog" if name in parity.CAPTURES else "protection"
            legacy[area].append([name, item])
            if "withdrawn" in item or "resealed" in item:
                legacy["protection"].append(["manifest", item])
    for role in parity.STORES:
        for page in bundle.load(role)["pages"]:
            legacy["receipts"].extend([role, entry] for entry in page["objects"])
    return legacy, pin, dict(baselineNs=latency, counts=audit["expected"], stores=audit["stores"],
                             payload=sum(map(len, objects.values())))


def _observations(trial, outcomes):
    """Independent schedule and bytes, with verification outcomes from direct physical reads."""
    for index, (n, stream, generation) in enumerate(((100, 10, 1), (200, 10, 1), (300, 20, 1), (400, 10, 2))):
        ref = stores.ref
        version = trial.history.versions[index]
        data = trial.schedule[index][2]
        cut = dict(repo=stores.REPO, session=ref(stream + 1), stream=ref(stream), generation=generation,
                   source=ref(n+50), boundary=len(data), observation=ref(n), cut=ref(n+1), normalizer=ref(51),
                   redaction=ref(52), decisions=ref(53), length=len(data), digest=digest(data))
        if n in (200, 400):
            cut["previous"] = ref(101 if n == 200 else 201)
        yield Action("capture", version.cut, "sealed", digest(encode(cut)))
        pins = [dict(cut=version.cut, activity=ref(n+22), authors=[], basis="unknown")]
        yield Action("commit", trial.history.commits[index], "accepted", digest(encode(pins)))
        target = dict(cut=version.cut, access="ordinary", purpose="archive", permission=1,
                      descriptor=ref(n+23), representation=ref(n+24), encoding="rendered",
                      length=len(data), digest=digest(data), destination=ref(1), environment=ref(50),
                      storeGeneration=1, receiptFormat="v1")
        yield Action("ordinary", version.cut, outcomes[version.request], digest(encode([version.request, target])))


def _drift(journal, prefix, observed, rule):
    """Independent incident script extending a verified prefix. No action leaves this comparison."""
    ref = stores.ref
    def record(n, kind, **facts):
        return session_events.event(kind, ref(n), repo=stores.REPO, occurred=stores.TIME,
                                    actor={"kind": "unknown"}, **facts)
    pins = [dict(cut=ref(101), activity=ref(600), authors=[], basis="unknown")]
    change = record(700, "CutCorrected", receipt=ref(108), reason="wrong-object")
    failed = record(701, "CutEffectAttempted", request=ref(106), descriptor=ref(123),
                    result="failed", previous=ref(107))
    pending = record(702, "CutBindingPrepared", revision="3"*40, attempt=ref(710), change=ref(720), pins=pins)
    refused = record(703, "CutGitObserved", revision="3"*40, attempt=ref(710), outcome="refused")
    script = [replace(a, state="failed") if a.stream == "ordinary" and a.identity == ref(101)
              else a for a in observed]
    script.extend([Action("correction", ref(700), "corrected", digest(encode(change["data"]))),
                   Action("attempt", ref(701), "failed", digest(encode(failed["data"]))),
                   Action("preparation", ref(710), "pending", digest(encode(pins)))])
    point = journal.append(change, failed, pending, expect=prefix.head)
    watch = Shadow()
    def check(items, point):
        return watch.compare(rule, point.head, items, point.view, complete=True, lag=0, coverage={})
    need(check(script, point)["fixtureSamples"] == 1, "incident mismatch")
    script[-1] = replace(script[-1], state="refused")
    point = journal.append(refused, expect=point.head)
    need(check(script, point)["fixtureSamples"] == 2, "refusal mismatch")
    gap = record(704, "CutGap", stream=ref(20), generation=1, previous=ref(301), reason="missing")
    point = journal.append(gap, expect=point.head)
    script.append(Action("gap", ref(704), "reported", digest(encode(gap["data"]))))
    seen = check(script, point)
    need(not seen["complete"] and not seen["missing"] and not seen["extra"], "gap missed")
    return seen["effects"]


def migrate(root):
    legacy, export, old_result = _legacy(root / "legacy")
    from factory.services import session_cutover
    rules = digest(encode([session_cutover.FORM, session_events.FORM, session_scale.FORM,
                           digest(session_events.KINDS.read_bytes()), digest(Path(session_cutover.__file__).read_bytes()),
                           "n1", "s1", "d1"]))
    shadow = Shadow()
    with stores.trial(lost=True) as trial, session_scale.rehearsal(stores.REPO, policy=rules) as journal:
        comparison = observer.Comparison(trial.history, trial.pin, trial.directory, trial.current)
        comparison.advance(3)
        saved = comparison.checkpoint()
        comparison = observer.Comparison(trial.history, trial.pin, trial.directory, trial.current,
                                         resume=saved.document, resume_pin=saved.pin)
        result = comparison.report()
        while not result["progress"]["done"]:
            result = comparison.advance(3)
        need(result["status"] == "verified", "actual sessions store differs")
        observed = list(_observations(trial, comparison.outcomes))
        events = tuple(trial.view.events.values())
        initial = journal.append(*events[:-9], expect=journal.read().head)
        position = session_scale.position(initial)

        def freeze(prefix):
            return Range(stores.BASE, stores.HEAD, export, rules, [(s, 1) for s in STORES], legacy, prefix)

        source = freeze(initial)
        db = root / "import.sqlite"
        start = time.perf_counter_ns()
        peak, batches = 0, 1
        with closing(sqlite3.connect(db)) as connection:
            first = Import(connection, create=True)
            step = first.advance(source, source.pin(), limit=7)
            peak = step["scratch"]
            try:
                first.advance(source, source.pin(), budget=1)
            except Stop:
                pass
            else:
                raise Stop("scratch exhaustion missed")
        final = journal.append(*events[-9:], expect=initial.head)
        need(session_scale.extends(position, final), "moved input")
        with journal.resume(position, catch_up=True) as reopened, closing(sqlite3.connect(db)) as connection:
            latest = freeze(reopened.read())
            replica = Import(connection)
            while True:
                last = replica.advance(latest, latest.pin(), limit=7)
                batches += 1
                peak = max(peak, last["scratch"])
                if not last["lag"]:
                    break
            def current():
                need(parity.audit(root / "legacy", export)["status"] == "agrees", "legacy export moved")
                return freeze(journal.read()).pin()
            replica.finish(latest, latest.pin(), current)
            view, counts, imported = replica.read(current, include_metadata=True)
            need(imported == legacy, "lost legacy evidence")
            elapsed = time.perf_counter_ns() - start
            need(not list(view.effects()), "unexpected outstanding effect")
            prior = trial.origin.counts.copy()
            coverage = {(a.stream, a.identity): "fixture." + a.stream for a in observed}
            def sample(items, lag=0, complete=True, version=rules):
                return shadow.compare(version, latest.pin(), items, view, lag=lag, complete=complete,
                                      coverage=coverage)
            clean = sample(observed)
            need(clean["fixtureSamples"] == 1 and sample(observed) == clean, "independent shadow differs")
            need(sample(observed, lag=1)["unexplained"] == 0 and sample(observed, complete=False)["unexplained"] == 0
                 and sample(observed[:-1])["extra"] == 1, "partial shadow counted")
            reset = sample(observed, lag=1, version=digest(b"changed"))
            need(not reset["fixtureSamples"] and not reset["coverage"], "rule change retained coverage")
            incidents = _drift(journal, final, observed, rules)
            try:
                replica.read(current)
            except Stop:
                pass
            else:
                raise Stop("stale view after incident")
            need(prior == trial.origin.counts, "shadow made an origin request")
        return dict(legacy=old_result, projectionBytes=db.stat().st_size, importNs=elapsed, batches=batches,
                    progress=counts, maxBatchBytes=peak, initialLag=step["lag"], arrivals=final.seq-initial.seq,
                    finalLag=last["lag"], shadow=clean, incidents=incidents, counterexamples=3, sessions=result,
                    directoryRequests=dict(trial.origin.counts), liveSamples=0)


def providers():
    """Observe providers independently of registrations and compare protected seals with replay."""
    from collections import Counter
    from dataclasses import asdict
    import json

    import capture_store
    import trace_cut
    from factory.session_archive_fixture import producer
    from factory.test_session_commits import identifier, line, put, say

    with producer() as case:
        owner = case.owner
        p = owner.providers
        sources = {}
        def add(path, client, role, render):
            put(path, render(0))
            sources[path] = client, role, render

        add(case.path, "claude", "main", lambda n: say(f"activity {n}"))
        add(p.claude / "alpha/subagents/child.jsonl", "claude", "child", lambda n: say(f"child {n}"))
        put(p.claude / "alpha/tool-results/tool.txt", b"private output")
        def rollout(n, sid, extra):
            meta = line(type="session_meta", payload=dict(cwd=str(owner.workspace), id=sid, **extra)) if n == 0 else b""
            return meta + line(type="event_msg", payload=dict(type="user_message", message=f"work {n}"))
        for n in (1, 2):
            sid = identifier(n)
            location = p.codex / "2026/12/01" / f"rollout-fixture-{sid}.jsonl"
            if n == 1:
                add(location, "codex", "main", lambda step, sid=sid: rollout(step, sid, {}))
            else:
                put(location, rollout(0, sid, dict(session_id=identifier(1))))
        with closing(sqlite3.connect(p.agy / "conversation_summaries.db")) as db:
            db.execute("CREATE TABLE conversation_summaries(conversation_id,workspace_uris,parent_conversation_id)")
            for n in (3, 4):
                db.execute("INSERT INTO conversation_summaries VALUES(?,?,?)",
                           (identifier(n), json.dumps([owner.workspace.as_uri()]), identifier(3) if n == 4 else None))
                location = p.agy / "brain" / identifier(n) / ".system_generated/logs/transcript_full.jsonl"
                add(location, "agy", "main" if n == 3 else "child",
                    lambda step: line(step_index=step, type="USER_INPUT", source="USER_EXPLICIT", content=f"case {step}"))
            db.commit()
        inventory = owner.providers.list()
        need({(i.path, i.client, i.role) for i in inventory.values() if not i.restricted} ==
             {(path, client, role) for path, (client, role, _) in sources.items()}, "incomplete provider census")
        restricted = {i.role for i in inventory.values() if i.restricted}
        need(restricted == {"helper", "tool-output"}, "missing private provider")
        observed, coverage, credits = [], Counter(), {}
        # A co-active initial capture, a silent end found at census, and a resumption.
        for sid in ("alpha", identifier(3)):
            owner.prompt(sid)
        for index in range(3):
            if index:
                for path, (_, _, render) in sources.items():
                    with path.open("ab") as output:
                        output.write(render(index))
            cuts = owner.reconcile(producer=identifier(1)) if index == 0 else owner.reconcile()
            need(len(cuts) == len(sources), "missing capture")
            for item in cuts:
                entry = inventory[item.name]
                data = {k: v for k, v in asdict(item.seal).items() if v is not None}
                need(item.seal.boundary == entry.path.stat().st_size, "input lag")
                owner.verify(item.seal.cut)
                observed.append(Action("capture", item.seal.cut, "sealed", digest(encode(data))))
                label = entry.client + "." + entry.role + ".capture"
                credits["capture", item.seal.cut] = label
                coverage[label] += 1
        need(owner.coverage()["covered"] == len(inventory), "original gap")
        for client in ("pi", "opencode"):
            path = p.offline / (client + ".jsonl")
            sid = "offline-" + client
            stream = "checkpoint/" + client
            for n in range(1, 4):
                data = b"".join(say(f"{client} item {i}") for i in range(n))
                put(path, data)
                prefix = capture_store.ProviderPrefix(path, sid, stream, client, len(data), digest(data),
                                                       digest(data), n, "1"*64, lambda rows, cursor: rows, lambda: None)
                identity = owner.offline(prefix)
                expected = trace_cut.snapshot(path, sid, stream, str.encode)
                restored = owner.checkpoints.restore(sid, digest(expected), identity)
                need(restored and restored[1] == expected, "wrong offline boundary")
                coverage[client + ".checkpoint"] += 1
        # No offline checkpoint or private helper was projected as a public activity.
        current = case.read().view
        result = Shadow().compare(digest(encode(["provider", session_events.FORM])), "synthetic", observed,
                                  current, complete=True, lag=0, coverage=credits)
        need(result["fixtureSamples"] == 1 and not list(current.effects()), "wrong observation inventory")
        return dict(observations=dict(coverage), privateOnly=len(restricted), effects=0, lag=0,
                    sealed=len(observed), unadmitted=len(observed), liveLifecycles=0)
