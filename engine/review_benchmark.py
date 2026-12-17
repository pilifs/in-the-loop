"""Whole, pinned question forks through the ordinary script adapter. No worker or dispatch."""
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "llm-dlc/tools"))
from loop import offline  # noqa: E402
from loop_review import digest, encode, native, proposal, review_reference, scope_forks  # noqa: E402


def timed(call, count):
    elapsed = []
    for _ in range(count):
        start = perf_counter_ns()
        result = call()
        elapsed.append((perf_counter_ns() - start) / 1e6)
    return result, round(median(elapsed), 3)


def startup():
    """Measure a new interpreter through the first reply, including the separate test packet."""
    tool = Path(__file__).resolve().parents[1] / "llm-dlc/tools/loop.py"
    command = [sys.executable, str(tool), "review", "--example", "tika", "--forks"]
    query = encode(dict(target=[460, 461, 462, 463, 464], minimize="questions")) + b"\n"
    start = perf_counter_ns()
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        child.stdin.write(query)
        child.stdin.close()
        header, reply = child.stdout.readline(), child.stdout.readline()
        elapsed = perf_counter_ns() - start
        if child.stdout.read() or child.wait() != 0:
            raise ValueError("unexpected review process output or exit")
    ready, result = json.loads(header), json.loads(reply)
    if (not ready["complete"] or not ready["matched"] or ready["workerStatus"] != "passed"
            or ready["parentSha256"] != review_reference.JOURNAL
            or result["parentSha256"] != ready["parentSha256"] or result["sequence"] != 1
            or result["kind"] != "proposal" or not result["exact"]):
        raise ValueError("first reply did not reproduce the signed selection")
    print("first_process_ms", round(elapsed / 1e6, 3), "reply_sha256", digest(reply))


def calls(review, raw):
    """Replay all three rounds of the second signed edit on its fixed baseline."""
    from loop_review import witness

    _, _, records = witness.open_frames(raw, review_reference.WITNESS)
    answers = [event["answers"] for _, event in records if "answers" in event]
    if len(answers) != 6:
        raise ValueError("expected two complete attempts")
    apply = review.cases[1][1].apply
    pin = review.report["paths"]["sourceReportSha256"]
    trials = []
    for _ in range(11):
        replies = iter(answers[3:])
        start = perf_counter_ns()
        report, used = apply(lambda q: next(replies))
        trials.append((perf_counter_ns() - start) / 1e6)
        if len(used) != 3 or digest(encode(report)) != pin:
            raise ValueError("conditional calls differ from the signed source review")
        del report
    print("engine", "rust" if native.library() else "python", "warm_calls_ms", round(median(trials), 3),
          "round_sizes", [len(r["calls"]) + len(r["steps"]) for r in used], "source_sha256", pin)


def run(*, rounds=False):
    ref = review_reference
    source = ref._example("tika-review.ref")
    basis = ref._december(source)
    sys.addaudithook(offline)
    started = perf_counter_ns()
    raw = ref.restore(source, basis, ref.JOURNAL)
    review = proposal.verify(raw, expected=ref.JOURNAL, fingerprint=ref.WITNESS, selected=2)
    if not review.summary["complete"] or not review.summary["ok"]:
        raise ValueError("incomplete or failed signed parent")
    if rounds:
        return calls(review, raw)
    trials = scope_forks.Trials(review.cases[0][1])
    startup = (perf_counter_ns() - started) / 1e6
    study = trials.study
    if native.library() and (not trials.selected or not study.replay.index):
        raise ValueError("the reference history did not use both native budget indexes")
    keys = list(study.start["choices"]["original"]["changed"])
    questions = study.start["questions"]
    edits = [[key] for key in keys]
    sweep, latency = timed(lambda: study.ordered.sweep(edits, questions), 21)
    if sweep != [trials.index["users"][key] for key in keys]:
        raise ValueError("forward sweep differs from reverse paths")
    print("engine", "rust" if native.library() else "python", "parent_ms", round(startup, 3),
          "jobs", len(study.history["jobs"]), "nodes", len(study.ordered.keys),
          "linked", len(questions), "total", study.start["questionsTotal"])
    print("single_edits", len(edits), "sweep_ms", latency, "links", sum(map(len, sweep)),
          "sha256", digest(encode(sweep)))

    # Measure a complete fork receipt, including the commitments to both
    # sets of decisions. Check each against independent scalar replay.
    _, rule = trials.fork([460, 461, 462, 463, 464], "questions")
    policy = rule.projection(study.original)
    reference = encode(study.replay.full(policy))
    times = []
    for _ in range(5):
        start = perf_counter_ns()
        result = study.replay(policy)
        times.append((perf_counter_ns() - start) / 1e6)
        if encode(result) != reference:
            raise ValueError("fork decisions or receipt differ from full replay")
    print("receipt_ms", round(median(times), 3), "restored", result[1]["fork"]["restored"],
          "open", result[1]["summary"]["open"], "sha256", result[1]["reportSha256"])

    # Keep the 32nd-request full audit enabled. Compare every timed reply
    # with the audited result, excluding only the audit's optional digest.
    for name, target in (("Tika", [460, 461, 462, 463, 464]), ("Hop", None)):
        request = dict(target=target) if target else dict(reopen=["apache/hop#9538"])
        request.update(minimize="questions")
        audited = trials.request(dict(request, audit=True))
        pin = audited.pop("fullReportSha256")
        expected = encode(audited)

        def check():
            result = trials.request(request)
            if result.pop("fullReportSha256") not in (None, pin) or encode(result) != expected:
                raise ValueError("incremental result differs from full replay")

        _, ms = timed(check, 21)
        print(name, "median_ms", ms, "exact", audited["exact"], "full_sha256", pin)


def compare_signed():
    """Use the same parent for a repeated implementation and a different signed selection."""
    ref = review_reference
    original = ref._example("tika-review.ref")
    basis = ref._december(original)
    sys.addaudithook(offline)
    raw = ref.restore(original, basis, ref.JOURNAL)
    start = perf_counter_ns()
    compare = proposal.comparisons(raw, ref.JOURNAL, 1)
    print("engine", "rust" if native.library() else "python", "parent_ms", round((perf_counter_ns() - start) / 1e6, 3))
    for name, (pin, _, _, attempt) in ref.EXAMPLES.items():
        reference = ref._example(name + "-review.ref")
        audit = compare(reference, pin, attempt, audit=True)
        if not audit["ok"] or audit["sameScope"] != (name == "tika"):
            raise ValueError("expected a fully reproduced implementation")
        expected = encode(audit)

        def check():
            if encode(compare(reference, pin, attempt)) != expected:
                raise ValueError("paired comparison differs from full replay")

        _, ms = timed(check, 9)
        print(name, "reference_bytes", len(reference), "median_ms", ms, "comparison_sha256", digest(expected))


def follow():
    """Time progress on a complete in-memory journal, including the final EOF check."""
    import io

    ref = review_reference
    basis = ref._december(ref._example("tika-review.ref"))
    sys.addaudithook(offline)
    for name, (pin, key, _, attempt) in ref.EXAMPLES.items():
        raw = ref.restore(ref._example(name + "-review.ref"), basis, pin)

        def result(review):
            return digest(encode([review.summary, review.report, review.evidence]))

        expected = result(proposal.verify(raw, expected=pin, fingerprint=key, selected=attempt))
        times, progress = [], None
        cuts = [i + 1 for i, b in enumerate(raw) if b == 10]
        prefixes = [digest(raw[:end]) for end in cuts]
        for _ in range(9):
            replies, ticks = [], []

            def emit(row):
                replies.append(encode(row) + b"\n")
                ticks.append(perf_counter_ns())

            start = perf_counter_ns()
            review = proposal.follow(io.BytesIO(raw), emit, fingerprint=key, expected=pin, selected=attempt)
            rows = [json.loads(line) for line in replies]
            sha = digest(b"".join(replies))
            if (result(review) != expected or not rows[-1]["ok"] or not rows[-1]["final"]
                    or [row["bytes"] for row in rows[:-1]] != cuts
                    or [row["transcriptSha256"] for row in rows[:-1]] != prefixes
                    or any(row["final"] or "ok" in row for row in rows[:-1])
                    or progress not in (None, sha)):
                raise ValueError("progress differs from the signed history")
            progress = sha
            times.append((ticks[0] - start, ticks[-1] - ticks[0], ticks[-1] - start))
            del review
        first, remaining, total = (round(median(column) / 1e6, 3) for column in zip(*times))
        print("engine", "rust" if native.library() else "python", "case", name, "records", len(cuts),
              "registration_bytes", cuts[0], "tail_bytes", len(raw) - cuts[0], "registration_ms", first,
              "tail_ms", remaining, "total_ms", total, "progress_sha256", progress)


def launches():
    """Time the complete survey and check every launch against one full fork."""
    from loop_review import files, proof_fork

    root = Path.home() / ".cache/in-the-loop/loop-review"
    sys.addaudithook(offline)
    for name, pin in (("ordinary", proof_fork.REFERENCE), ("rounds", proof_fork.ROUND_REFERENCE)):
        path = root / (pin + ".loop")
        if not path.exists():
            raise ValueError("import both December cohorts with loop.py fork and loop.py fork --rounds first")
        evidence, _ = files.read(path, pin)
        if digest(encode(evidence)) != pin:
            raise ValueError("unexpected launch projection")
        start = perf_counter_ns()
        audited = proof_fork.survey(evidence, audit=True)
        expected = encode(audited)
        full = (perf_counter_ns() - start) / 1e6

        def check():
            if encode(proof_fork.survey(evidence)) != expected:
                raise ValueError("launch survey differs from the audited report")

        _, latency = timed(check, 11)
        print("engine", "rust" if native.library() else "python", "cohort", name,
              "eligible", audited["eligible"], "total", len(audited["rows"]),
              "linked", len(audited["questions"]), "median_ms", latency,
              "audit_all_ms", round(full, 3), "survey_sha256", digest(expected))


def _signed_turns(count, sessions, *, skip=None, join_after=None, launch=None):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from loop_review import turn_protocol, turns

    # Fresh local stand-ins. Each stream names its own exact predecessor.
    frames = [json.loads(line) for line in turns.example()[0][0].splitlines()]
    request = frames[0]["body"]["event"]["request"]
    reply = digest(b"stand-in reply")
    previous, receipts = {}, []
    for i in range(count):
        session = i % sessions
        thread = digest(encode(["thread", session]))
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        q = dict(request, launch=None, session=digest(encode(["session", session])), parent=previous.get(session),
                 resume=thread if session in previous else None, attempt=1 + i // sessions)
        if launch:
            q["launch"] = launch(i)
        elif join_after is not None and i >= join_after:
            q["launch"] = dict(run=digest(encode(["pair", session // 2])), leg=1, cycle=i + 1, kind="cycle")
        events = [["thread", thread], ["start"], ["message", reply], ["complete"]]
        result = dict(events=events, elapsedNs=7, exit=0, answer=reply, success=True, stream=digest(encode(events)))
        pair = [dict(request=q, before=turn_protocol.request_id(digest(public), q))]
        if skip is None or i % skip:
            pair.append(dict(result=result, assessment=turn_protocol.assess(q, result)))
        raw, parent = b"", None
        for n, event in enumerate(pair):
            body = dict(schema=turn_protocol.FRAME, witness=public.hex(), previous=parent,
                        sequence=n, unixNs=i * 2 + n, event=event)
            line = encode(dict(body=body, signature=key.sign(encode(body)).hex()))
            raw += line + b"\n"
            parent = digest(line)
        previous[session] = digest(raw)
        receipts.append(raw)
    return receipts


def turn_updates():
    """Time complete signed imports and short updates against a separate full scan."""
    from loop_review import merkle, turns

    sys.addaudithook(offline)
    width, prefix = 8, 4096
    receipts = _signed_turns(prefix + 17 * width, 64, skip=width)
    log = turns.Publisher()
    start = perf_counter_ns()
    log.append(0, receipts[:prefix])
    packet = log.interruptions()
    initial = (perf_counter_ns() - start) / 1e6
    packets = [(packet, turns._cut(packet["root"]))]
    elapsed = []
    for first in range(prefix, len(receipts), width):
        start = perf_counter_ns()
        gaps = log.append(first, receipts[first:first + width])
        part = log.interruptions(first)
        raw = encode(dict(packet=part, rootSha256=turns._cut(part["root"]), count=log.count,
                          historySha256=log.history_sha256))
        elapsed.append((perf_counter_ns() - start) / 1e6)
        if any(gaps) or len(part["selected"]) != 1 or part["selected"][0][0] != first:
            raise ValueError("unexpected selection")
        packets.append((part, turns._cut(part["root"])))

    start = perf_counter_ns()
    rows, pin = turns.history(receipts)
    table = merkle.Index([[int(row["status"] != "complete"), row["receiptSha256"]] for row in rows])
    root, ids, hidden = table.since(len(rows) - width, 1)
    selected = [[i, [json.loads(line) for line in receipts[i].splitlines()]] for i in ids]
    last = dict(schema=turns.INTERRUPTIONS, root=root, since=len(rows) - width, hidden=hidden, selected=selected)
    rebuilt = encode(dict(packet=last, rootSha256=turns._cut(root), count=len(rows), historySha256=pin))
    full = (perf_counter_ns() - start) / 1e6
    report, combined = turns.follow(packets)
    if raw != rebuilt or report["unconfirmed"] * width != len(rows) or combined != log.interruptions():
        raise ValueError("incremental output differs from full replay")
    print("engine", "rust" if native.library() else "python", "receipts", len(rows), "batches", len(elapsed),
          "width", width, "initial_ms", round(initial, 3), "append_and_issue_ms", round(median(elapsed), 3),
          "last_from_scratch_ms", round(full, 3), "last_bytes", len(raw), "matches", report["unconfirmed"])


def _submissions(prefix, sessions, unique):
    """A fixed private inventory with later contenders for some of its coordinates."""
    from loop_review import files, turn_protocol

    def run(i):
        session = i % sessions
        return f"session-{session}" if i < prefix else f"pair-{session // 2}"

    def launch(i):
        if i >= unique:
            i = prefix + i - unique
        return dict(run=turn_protocol.identity("run", run(i)), leg=1, cycle=i + 1, kind="cycle")

    jobs = [dict(id=f"job-{i:06d}", run=run(i), status="failed" if i % 5 == 0 else "passed",
                 submissionTurn=dict(leg=1, cycle=i + 1, sessionSha256=digest(encode(["session", i % sessions]))),
                 submissionThreadSha256=digest(encode(["thread", i % sessions]))) for i in range(unique)]
    raw = files.frame(dict(schema=files.HISTORY, jobs=jobs, revision="a" * 40, sourceGaps=0))
    return (files.Embedded(raw), raw[:64].decode()), launch


def prompt_updates(*, linked=False):
    """One signed parent, then joins between previously independent sessions."""
    from loop_review import turns

    sys.addaudithook(offline)
    width, prefix = 8, 4096
    unique = prefix + 9 * width
    jobs, launch = _submissions(prefix, 64, unique) if linked else (None, None)
    receipts = _signed_turns(prefix + 17 * width, 64, skip=256, join_after=prefix, launch=launch)
    edits = [dict(at=2 + i * 2, prompt=digest(encode(["replacement", i]))) for i in range(8)]
    proposals = []
    for mask in range(256):
        group = [e for i, e in enumerate(edits) if mask >> i & 1]
        proposals.append(group if len(group) > 1 else next(iter(group), None))

    def full(end):
        return encode(turns.SignedTurns(receipts[:end]).sweep(proposals, jobs=jobs))

    start_open = perf_counter_ns()
    history = turns.SignedTurns(receipts[:prefix])
    opened = perf_counter_ns()
    watch = history.watch(proposals, jobs=jobs)
    ready = perf_counter_ns()
    del history
    elapsed = []
    for first in range(prefix, len(receipts), width):
        end = first + width
        start = perf_counter_ns()
        watch.append(first, receipts[first:end])
        raw = encode(watch.sweep())
        elapsed.append((perf_counter_ns() - start) / 1e6)
        if linked:
            # The first repeated cycle originally had no close. Its
            # missing thread gives way to ambiguity, never to a match.
            collisions = max(end - unique, 0)
            unreadable = 16 if collisions else 17
            report = json.loads(raw)["jobs"]
            if (report["summary"]["linked"] != min(end, unique) - collisions - unreadable
                    or len(report["unlinked"].get("ambiguous cycle", [])) != collisions
                    or len(report["unlinked"]["missing thread commitment"]) != unreadable):
                raise ValueError("a missing thread or competing cycle changed the expected counts")
        if (first == prefix or linked and end == unique) and raw != full(end):
            raise ValueError("update differs from full sweep")
    start = perf_counter_ns()
    expected = full(len(receipts))
    rebuilt = (perf_counter_ns() - start) / 1e6
    if raw != expected:
        raise ValueError("final update differs from full sweep")
    result = json.loads(raw)
    if result["baseline"]["unconfirmed"] != 17 or result["choices"][-1]["fresh"] != len(edits):
        raise ValueError("missing incomplete observations or fresh requests")
    if linked:
        print("submission_counts", result["jobs"]["summary"], "ambiguous", len(result["jobs"]["unlinked"]["ambiguous cycle"]),
              "last_lost", result["choices"][-1]["lostJobs"], "passes", result["choices"][-1]["lostPasses"])
    print("engine", "rust" if native.library() else "python", "prefix", prefix, "choices", len(proposals),
          "batches", len(elapsed), "width", width, "open_ms", round((opened - start_open) / 1e6, 3),
          "prepare_ms", round((ready - opened) / 1e6, 3), "append_and_encode_ms", round(median(elapsed), 3),
          "last_from_scratch_ms", round(rebuilt, 3), "last_bytes", len(raw), "unconfirmed", 17)


def prompt_sweep():
    """A long chain. Check every alternative against known suffixes and ordinary forks."""
    from loop_review import turns

    sys.addaudithook(offline)
    size = 4096
    receipts = _signed_turns(size, 1)
    changes = [dict(at=n, prompt=digest(encode(["replacement", n]))) for n in range(1, size, 16)]
    proposals = [[edit, dict(at=size, prompt=digest(b"last"))] for edit in changes]
    start = perf_counter_ns()
    history = turns.SignedTurns(receipts)
    opened = (perf_counter_ns() - start) / 1e6

    def sweep():
        return history.sweep(proposals)

    start = perf_counter_ns()
    initial = sweep()
    prepare = (perf_counter_ns() - start) / 1e6
    result, elapsed = timed(sweep, 7)
    if initial != result:
        raise ValueError("inconsistent sweep")

    def individual():
        return [len(history.changes(p)) for p in proposals]

    lengths, separate = timed(individual, 3)
    for i, (p, row, length) in enumerate(zip(proposals, result["choices"], lengths, strict=True), 1):
        n = p[0]["at"]
        expected = dict(number=i, proposal=p, first=n, fresh=1, recorded=n - 1, dependent=size - n, unknown=0)
        if row != expected or length != size - n + 1:
            raise ValueError("incorrect downstream counts")
    for i in (0, 127, 255):
        report = history.compare(proposals[i])
        turns.check_choice(result, i + 1, report)
    print("engine", "rust" if native.library() else "python", "signed_turns", size,
          "bytes", sum(map(len, receipts)), "proposals", len(proposals), "affected", sum(lengths),
          "open_ms", round(opened, 3), "prepare_and_sweep_ms", round(prepare, 3),
          "sweep_ms", elapsed, "enumerate_ms", separate, "choices_sha256", digest(encode(result["choices"])))


def prompt_forks():
    """Retain a decoded parent and change eight prompts on four sessions per trial."""
    from loop_review import turn_protocol, turns

    sys.addaudithook(offline)
    rows = []
    signer, reply, old = map(digest, (b"adapter", b"reply", b"original"))
    sessions = 1024
    for i in range(16_384):
        q = dict(session=digest(encode(i % sessions)), launch=None, prompt=old, attempt=i // sessions + 1)
        rows.append(dict(number=i + 1, signer=signer, request=q, gap=False, reply=reply,
                         before=turn_protocol.request_id(signer, q)))
    proposals = [
        [dict(at=1 + offset + j + k * sessions, prompt=digest(encode([offset, j, k])))
         for k in (4, 9) for j in range(4)]
        for offset in range(0, 512, 4)
    ]
    start = perf_counter_ns()
    forks = turns.Forks(rows)
    prepared = (perf_counter_ns() - start) / 1e6
    expected = []
    for edit in proposals:
        roots = [e["at"] for e in edit[:4]]
        expected.append([dict(number=n + k * sessions, outcome="dependent" if k else "fresh",
                              blockedBy=n if k else None, after=None if k else turn_protocol.request_id(
                                  signer, dict(rows[n - 1]["request"], prompt=edit[j]["prompt"])))
                         for k in range(12) for j, n in enumerate(roots)])
    def trial():
        return [forks.changes(edit) for edit in proposals]

    if trial() != expected:
        raise ValueError("incorrect prompt dependencies")
    actual, elapsed = timed(trial, 7)
    if actual != expected or forks.changes(proposals[-1], audit=True) != expected[-1]:
        raise ValueError("retained replay differs from the expected changes")
    print("engine", "rust" if native.library() else "python", "turns", len(rows), "proposals", len(proposals),
          "prepare_ms", round(prepared, 3), "batch_ms", elapsed, "changes_sha256", digest(encode(actual)))


def prompts():
    """Time the prompt survey on decoded stand-in commitments with known dependencies."""
    from loop_review import turns

    sys.addaudithook(offline)
    request, reply = digest(b"request"), digest(b"reply")
    for sessions in (256, 1):
        tape = [(i % sessions, None, False, request, request, reply) for i in range(1024)]
        wanted = [list(range(i + 1, 1025, sessions)) for i in range(1024)]
        turns.prompt_survey(tape)
        result, latency = timed(lambda: turns.prompt_survey(tape), 11)
        if result != dict(supported=1024, lostReplies=wanted):
            raise ValueError("a prompt change crossed or skipped a context")
        print("engine", "rust" if native.library() else "python", "sessions", sessions,
              "edits", len(tape), "lost_pairs", sum(map(len, wanted)), "median_ms", latency,
              "survey_sha256", digest(encode(result)))


def reconnect(outbox, plan, packet):
    """Recover a lost final acknowledgement with the complete output inventory."""
    events, outputs = packet["events"], packet["outputs"]
    prefix, ack = events[:-1], events[-1]
    end = len(events), packet["head"]
    state = outbox.Journal(plan, prefix)
    previous = state.position

    def unchanged():
        if state.resolve(ack, [], previous, outputs):
            raise ValueError("an absent acknowledgement advanced the cursor")
        return state.position

    def rebuild():
        fresh = outbox.Journal(plan, prefix)
        fresh.reconcile(outputs)
        return fresh.position

    unchanged()
    rebuild()
    tip, warm = timed(unchanged, 31)
    audit, cold = timed(rebuild, 31)
    if tip != audit or not state.resolve(ack, [ack], end, outputs) or state.packet(outputs) != packet:
        raise ValueError("reconnected projection differs from the complete journal")
    print("retained_records", len(prefix), "reconnect_ms", warm, "rebuild_ms", cold)


def restart_inbox(outbox, plan, packet):
    """Compare a complete fenced read with resuming just before the final acknowledgement."""
    from loop_review.quorum.partition import Partition

    outputs = packet["outputs"]
    header, *records = outbox.frames(plan, packet["events"])
    end = len(records), digest(records[-1])
    writer = Partition.recover(plan, records[:-1], (len(records) - 1, digest(records[-2])), outputs)
    checkpoint = writer.checkpoint()
    cuts = [(0, digest(header)), writer.position]
    sources = [{}, dict(checkpoint=checkpoint, pin=digest(checkpoint))]
    times = [[], []]
    expected = None
    for pair in range(12):
        for i in [pair % 2, 1 - pair % 2]:
            def stream(count, sha, accept):
                if (count, sha) != cuts[i]:
                    raise ValueError("wrong checkpoint boundary")
                for n in range(count, len(records)):
                    accept(records[n])
                return end

            start = perf_counter_ns()
            recovered = Partition.restart(plan, stream, lambda: outputs, **sources[i])
            elapsed = perf_counter_ns() - start
            if pair:
                times[i].append(elapsed / 1e6)
            snapshot = recovered.checkpoint()
            if expected is None:
                expected = snapshot
            if recovered.packet(outputs) != packet or expected != snapshot:
                raise ValueError("recovered delivery differs from independent replay")
            del recovered
    print("full_stream_ms", round(median(times[0]), 3), "checkpoint_ms", round(median(times[1]), 3),
          "checkpoint_bytes", len(checkpoint), "suffix_bytes", len(records[-1]), "snapshot_sha256", digest(expected))


def inbox(path, pin):
    """Compare a complete shadow journal repeatedly on one authenticated import."""
    from loop_review import bundle, outbox

    sys.addaudithook(offline)
    report, _ = bundle.inspect(bundle.read(Path(path)), publisher=pin)
    print("engine", "rust" if native.library() else "python", "jobs", len(report["rows"]))
    for width in (1, 16, 64):
        # Build the tape independently, without the native proposal path.
        writer = outbox.Journal(outbox.plan(report, width), reference=True)
        count = len(writer.plan["requests"])
        while writer.done < count:
            writer.apply(writer.proposal())
            writer.apply(writer.proposal(writer.expected()))
        packet = writer.packet(writer.delivered)
        start = perf_counter_ns()
        replay = outbox.Replay(report, width)
        first = replay.verify(packet)
        cold = (perf_counter_ns() - start) / 1e6
        if (not first["complete"] or first["journalSha256"] != digest(encode(packet))
                or any(r["sha256"] != packet["outputs"][r["effect"]] for r in first["rows"])):
            raise ValueError("delivery differs from the reference")
        answer, latency = timed(lambda: replay.verify(packet), 31)
        if encode(first) != encode(answer):
            raise ValueError("repeat verification differs")
        print("batch", width, "events", first["events"], "outputs", first["outputs"],
              "prepare_and_check_ms", round(cold, 3), "warm_check_ms", latency,
              "result_sha256", digest(encode(first)))
        reconnect(outbox, replay.plan, packet)
        restart_inbox(outbox, replay.plan, packet)


def read_turn():
    """Verify two signed frames, including the entire stream, on the checkout or portable algorithm."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from loop_review import files, turn_protocol, turns

    sys.addaudithook(offline)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes_raw()
    template = json.loads(turns.example()[0][0].splitlines()[0])
    request = dict(template["body"]["event"]["request"], attempt=1, parent=None, resume=None, forkOf=None)
    thread, reply = digest(b"thread"), digest(b"message")
    before = turn_protocol.request_id(digest(public), request)

    def signed(event, previous=None):
        body = files.object_bytes(dict(schema=turn_protocol.FRAME, witness=public.hex(), unixNs=7,
                                       previous=previous, sequence=int(previous is not None)), event=event)
        return files.object_bytes(dict(signature=key.sign(body).hex()), body=body) + b"\n"

    start = signed(encode(dict(request=request, before=before)))
    for tools in (0, 49_000):
        events = bytearray(b'[' + encode(["thread", thread]) + b',["start"],')
        if tools:
            for i in range(tools):
                token = digest(str(i).encode())
                events.extend(encode(["begin", token]) + b"," + encode(["end", token]) + b",")
        else:
            events.extend(b'["item"],' * 98_000)
        events.extend(encode(["message", reply]) + b',["complete"]]')
        result = dict(stream=digest(b"stream"), exit=0, answer=reply, success=True, elapsedNs=100)
        expected = dict(status="complete", reason=None, thread=thread, reply=reply,
                        events=98_004, tools=tools, elapsedNs=100)
        event = files.object_bytes(dict(assessment=expected), result=files.object_bytes(result, events=events))
        raw = start + signed(event, digest(start[:-1]))
        expected.update(request=request, signer=digest(public), started=7, finished=7, before=before, receiptSha256=digest(raw))
        del events, event

        def check():
            if turns.inspect(raw) != expected:
                raise ValueError("signed turn differs from the generated observation")

        check()
        _, ms = timed(check, 7)
        parent = turns.pack([raw], None)
        pin = digest(parent)
        edit = dict(at=1, prompt=digest(b"replacement"))
        child = turns.pack([raw], edit)

        def fork():
            signed_turns, original = turns.SignedTurns.open(parent, pin)
            report = signed_turns.compare(edit)
            if original or report["summary"]["fresh"] != 1 or signed_turns.share(edit) != child:
                raise ValueError("changed prompt reused a reply or failed to preserve the signed frames")

        fork()
        _, branch = timed(fork, 7)
        print("engine", "rust" if native.library() else "python", "events", expected["events"],
              "tools", tools, "signed_bytes", len(raw), "verify_ms", ms, "fork_ms", branch)


def record(mode):
    """Measure generating and closing the same projected stream two ways."""
    import gc
    import resource
    from loop_review import files, turn_capture, turn_protocol

    sys.addaudithook(offline)
    if not native.library():
        raise ValueError("use the release bridge for both capture measurements")
    answer = digest(b"message")
    thread = digest(b"thread")
    result = dict(stream=digest(b"stream"), exit=0, answer=answer, success=True, elapsedNs=100)

    def signals():
        yield ["thread", thread]
        yield ["start"]
        for i in range(49_000):
            key = digest(str(i).encode())
            yield ["begin", key]
            yield ["end", key]
        yield ["message", answer]
        yield ["complete"]

    def measure():
        if mode == "whole":
            events = list(signals())
            start = perf_counter_ns()
            end = dict(events=events, **result)
            checked = turn_protocol.assess(dict(resume=None), end)
            raw = encode(dict(result=end, assessment=checked))
        else:
            recorder = turn_capture.Recorder(None)
            for signal in signals():
                recorder.push(signal)
            start = perf_counter_ns()
            events, checked = recorder.finish(result)
            raw = files.object_bytes(dict(assessment=checked), result=files.object_bytes(result, events=events))
        return raw, perf_counter_ns() - start

    times, closes = [], []
    for _ in range(7):
        gc.collect()
        start = perf_counter_ns()
        raw, elapsed = measure()
        times.append((perf_counter_ns() - start) / 1e6)
        closes.append(elapsed / 1e6)
        pin = digest(raw)
        if pin != "7df7aac4282d591b1f3b77d7cad854fe5ca9df225c15c8ed0c39bc945f117325":
            raise ValueError("the synthetic closing event differs from the original projection")
        del raw
    print("capture", mode, "events", 98_004, "generate_and_close_ms", round(median(times), 3),
          "close_ms", round(median(closes), 3), "maxrss", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "event_sha256", pin)


def journal():
    """Time a complete journal audit after import and cold turn classification."""
    from loop_review import turns, turn_journal

    sys.addaudithook(offline)
    for count in (256, 4096, 16_384):
        edit = count - 3
        old, new, reply = map(digest, (b"original", b"edit", b"original answer"))
        tape = [(i % 128, i % 128 + 200, False, old, new if i == edit else old, reply) for i in range(count)]
        selection = digest(encode([count, old, reply]))
        rows = [dict(outcome=d, blockedBy=k, historicalReply=reply if d == "recorded" else None)
                for d, k in turns.portable_decisions(tape)]
        report = dict(historySha256=selection, proposal=dict(at=edit+1), rows=rows)
        reference, expected = turn_journal.reference(selection, tape, turns.portable_decisions)

        def verify():
            return turn_journal.rebuild(report, tape, turns.portable_decisions)

        (trace, raw), elapsed = timed(verify, 7)
        changed = [i for i, (a, b) in enumerate(trace["receipts"]) if a != b]
        if raw != expected or any(trace[key] != reference[key] for key in reference) or changed != [edit]:
            raise ValueError("journal or proposed receipts differ from independent replay")
        print("engine", "rust" if native.library() else "python", "turns", count, "edit", edit + 1,
              "bytes", len(raw), "rebuild_and_fork_ms", elapsed, "journal_sha256", trace["sha256"])


def prefix():
    """Two complete indexed histories with a single late difference."""
    from loop_review import corpus

    sys.addaudithook(offline)
    size, edit = 100_000, 99_988
    basis = digest(b"basis")
    rows = [(f"a{i}", i) for i in range(size)]
    changed = rows.copy()
    changed[edit] = (rows[edit][0], None)
    (a, b), cold = timed(lambda: (corpus.Tape(basis, rows), corpus.Tape(basis, changed)), 1)
    pos, query = timed(lambda: a.index.common_prefix(b.index), 101)
    packet, opening = timed(lambda: a.compare(b), 31)
    raw = encode(packet)
    matched, verify = timed(lambda: corpus.verify(json.loads(raw), basis, a.root, b.root), 31)
    if matched or packet["common"] != edit or pos != edit + 1:
        raise ValueError("incorrect replay boundary")
    print("engine", "rust" if native.library() else "python", "rows", size, "common", edit,
          "prepare_both_ms", cold, "query_ms", query, "comparison_ms", opening, "verify_ms", verify,
          "bytes", len(raw), "sha256", digest(raw))


def budgets(path):
    """Price the entire detailed projection, including every unchanged row."""
    from loop_review import engine, files, timing

    sys.addaudithook(offline)
    data, sha = files.load(path)
    policy = dict(engine.DEFAULT, multiplier=2, warning=1, allow=["verify"])
    expected = encode(engine.review(data, sha, policy))
    reader = timing.Review(data, sha)
    if native.library() and reader.index is None:
        raise ValueError("this history requires the portable numeric reader")
    report, prepare = timed(lambda: timing.Review(data, sha).review(policy), 11)
    warm, reused = timed(lambda: reader.review(policy), 31)
    receipt, hashed = timed(lambda: files.receipt(reader.review(policy)), 11)
    if encode(warm) != expected or encode(report) != expected or receipt["reportSha256"] != digest(expected):
        raise ValueError("complete policy decisions differ from the reference reader")
    print("engine", "rust" if native.library() else "python", "jobs", len(report["rows"]),
          "assessed", report["summary"]["assessed"], "prepare_review_ms", prepare, "warm_ms", reused,
          "warm_receipt_ms", hashed, "bytes", len(expected), "report_sha256", digest(expected))


def progress(path):
    """Measure a prepared sweep separately from import and sampled scalar checks."""
    from loop_review import budget_forks, engine, files

    sys.addaudithook(offline)
    data, sha = files.load(path)
    policies = [dict(engine.DEFAULT, multiplier=i / 100, allow=["all"]) for i in range(100, 400)]
    reader = budget_forks.Sweep(data, sha, progress=True)
    if native.library() and reader.index is None:
        raise ValueError("this history requires the portable numeric reader")
    # The portable reader already replays and hashes all 300 complete
    # reports. Measure that path once to keep the experiment bounded.
    answers, elapsed = timed(lambda: reader.compare(policies), 31 if reader.index else 1)
    if reader.index:
        checked = reader.report(policies, None)["choices"]
        for row, choice in zip(answers, checked, strict=True):
            if encode(row) != encode({key: choice[key] for key in row}):
                raise ValueError("prepared comparison differs from the audited sweep")
    print("engine", "rust" if reader.index else "python", "jobs", len(data["jobs"]),
          "steps", reader.base["summary"]["steps"], "policies", len(answers),
          "changed_steps", sum(a["progress"]["changedSteps"] for a in answers),
          "comparison_ms", elapsed, "answers_sha256", digest(encode(answers)))


def windows(path):
    """Compare the compact threshold events against full policy sweeps."""
    from loop_review import budget_forks, engine, files, timing, window

    sys.addaudithook(offline)
    data, sha = files.load(path)
    ticks = range(window.START, window.END + 1)
    policies = [window.policy(t, ["all"]) for t in ticks]
    for stalls in (False, True):
        reader = timing.Review(data, sha, progress=stalls)
        start = files.complete(data, reader.review(policies[0]))
        reference, before = timed(lambda: window.cohort(start, stalls=stalls), 31)
        if reader.index is None:
            raise ValueError("this benchmark requires the native budget index")
        actual, after = timed(lambda: window.boundaries(reader, start, stalls), 31)
        if encode(actual) != encode(reference):
            raise ValueError("different exposure window or endpoint")
        for tick in (window.START, actual["lower"], actual["upper"], window.END):
            window.validate(actual, engine.review(data, sha, policies[tick - window.START]), tick)
        if not stalls:
            sweep = budget_forks.Sweep(data, sha)
            for tick, full in zip(ticks, sweep.compare(policies), strict=True):
                event = window.preview(actual, tick)
                if (event["open"] != full["open"] or event["changedSteps"] != full["changedSteps"]
                        or event["passes"] != full["crossingPasses"]):
                    raise ValueError(f"threshold counts differ at tick {tick}")
        print("criterion", "room" if stalls else "crossing", "jobs", len(data["jobs"]),
              "steps", start["summary"]["steps"], "choices", len(ticks), "events", len(actual["events"]),
              "exposed", len(actual["jobs"]), "bounds", actual["lower"], actual["upper"],
              "source_ms", before, "compiled_ms", after, "sha256", digest(encode(actual)))


def tradeoffs():
    """Price linked questions on one verified expanded history and reopen a full selection."""
    from loop_review import files, impact, paths, question_scope

    jobs, evidence = paths.reference_inputs(paths.FINITE_ROUNDS)
    intent = Path(__file__).resolve().parents[1] / "llm-dlc/tools/loop_review/examples/earlier-stall-checks.json"
    sys.addaudithook(offline)
    history, sha = files.load(jobs, impact.HISTORY)
    data, pin = files.read(evidence, paths.FINITE_ROUNDS)
    study = paths.Scope(history, sha, data, pin, json.loads(intent.read_bytes()), None)
    choices = question_scope.Choices(question_scope.index(study.start, study.ordered, study.original, []))
    for mode in ("rule", "scoped"):
        plan = choices.plan(mode)
        if native.library() and not plan.compiled:
            raise ValueError("expected compiled question selection")
        first = question_scope.tradeoffs(study, mode, choices=choices)
        _, solve = timed(plan.tradeoffs, 11)
        raw, review = timed(lambda: encode(question_scope.tradeoffs(study, mode, choices=choices)), 7)
        if raw != encode(first):
            raise ValueError("non-repeatable question comparison")
        selection = len(first["choices"]) - 1
        (checked, _), full = timed(lambda: question_scope.open_choice(study, first, selection), 3)
        print(mode, "choices", len(first["choices"]), "solve_ms", solve, "forward_and_encode_including_solve_ms", review,
              "expand_ms", full, "sweep_sha256", first["sweepSha256"], "report_sha256", digest(encode(checked)))


def paths(*, finite=False):
    """Follow 60 multipliers under five different intent declarations."""
    from loop_review import engine, files, impact, path_graph, paths

    expected = paths.FINITE_ROUNDS if finite else paths.ROUND_REFERENCE
    source, evidence = paths.reference_inputs(expected)
    sys.addaudithook(offline)
    history, sha = files.load(source, impact.HISTORY)
    data, pin = files.read(evidence, expected)
    purposes = set(engine.PURPOSES)
    scopes = (purposes, {"test"}, {"resolve"}, {"verify"}, {"build", "legacy", "maintenance"})
    changes = [dict(multiplier=i / 100, allow=sorted(scope), keep=sorted(purposes - scope))
               for i in range(105, 401, 5) for scope in scopes]
    study = path_graph.Sweep(history, sha, data, pin, None)
    if native.library() and study.index is None:
        raise ValueError("this history requires the portable numeric reader")
    report, elapsed = timed(lambda: study.report(changes, None), 7 if study.index else 1)
    print("engine", "rust" if study.index else "python", "coverage", report["coverage"],
          "policies", len(changes), "audited_ms", elapsed, "sweep_sha256", digest(encode(report)))

    # Recheck the resolver-only proposal using the same measured
    # decisions and missing requests in both dependency evaluations.
    base = study.graph
    choice = report["choices"][97]
    time = study.review(choice["policy"])
    changed = {}
    for row in time["rows"]:
        key = "job/" + row["id"]
        if row["open"]:
            changed[key] = {}
        if not row.get("recordedRequest"):
            base["nodes"][key]["gap"] = "unknown worker request"
    prepared = path_graph.Study(base)

    def original():
        return path_graph.consequences(base, prepared, changed)

    def current():
        return prepared.compare(changed)

    if (encode(original()) != encode(current()) or current()["summary"]["questions"] != choice["questions"]
            or len(changed) != choice["open"]):
        raise ValueError("path result changed after preparation")
    trials = [[], []]
    for i in range(31):
        for n in (i % 2, 1 - i % 2):
            _, elapsed = timed((original, current)[n], 1)
            trials[n].append(elapsed)
    print("resolver_edits", len(changed), "per_query_binding_ms", median(trials[0]),
          "retained_ms", median(trials[1]), "result_sha256", digest(encode(current())))


def admissions(path):
    """Include decoding at the native boundary and periodic scalar comparisons."""
    from loop_review import admissions, files, gates

    sys.addaudithook(offline)
    data, sha = files.read(path)
    if digest(encode(data)) != sha:
        raise ValueError("expected a canonical admission import")
    policy = dict(admissions.BASE, collectBefore="all", allow=["verify"])
    prepared = gates.context(data, sha)
    expected = gates.losses(*prepared, policy, "result", audit=True)[0]
    (context, rows), cold = timed(lambda: gates.context(data, sha), 11)
    (answers, _), elapsed = timed(lambda: gates.losses(context, rows, policy, "result"), 11)
    if encode(answers) != encode(expected):
        raise ValueError("evidence losses differ from full replay")
    print("engine", "rust" if native.library() else "python", "jobs", context["total"],
          "decisions", len(rows), "scenarios", len(answers), "prepare_ms", cold,
          "losses_ms", elapsed, "answers_sha256", digest(encode(answers)))


def occupancy(path):
    """Check a prepared comparison and its source-only reproduction on one capture."""
    from loop_review import files, reservations

    sys.addaudithook(offline)
    data, sha = files.read(path)
    if digest(encode(data)) != sha:
        raise ValueError("expected a canonical capacity import")
    for slots in (True, False):
        def prepare():
            return reservations.Review(data, sha, ["test"], slots_only=slots, require_source=not slots)

        policy = dict(workers=8) if slots else dict(workers=8, cpus=12.0, memoryGiB=48.0)
        reference = prepare().view(**policy, audit=True)
        expected = encode(reference)
        fresh, cold = timed(lambda: prepare().view(**policy), 11)
        table = prepare()
        warm, elapsed = timed(lambda: table.view(**policy), 31)
        if not encode(fresh) == encode(warm) == expected:
            raise ValueError("resource report differs from audited result")
        print("engine", "rust" if native.library() else "python", "slots_only", slots,
              "rows", len(table.rows), "links", sum(len(r["peers"]) for r in table.rows),
              "groups", len(table.ties), "prepare_review_ms", cold, "warm_ms", elapsed,
              "report_sha256", digest(expected))


def protection(path):
    """Compare paired limits against an independent reproduction of both arms."""
    from loop_review import files, reservations

    sys.addaudithook(offline)
    data, sha = files.read(path)
    if digest(encode(data)) != sha:
        raise ValueError("expected a canonical capacity import")
    plans = [dict(workers=w, cpus=c, memoryGiB=g)
             for w in range(4, 14) for c in range(8, 28, 2) for g in (32, 48, 64)]
    review = reservations.Review(data, sha, ["test"], require_source=True)
    result, ms = timed(lambda: review.protect(plans), 7 if review.table else 1)
    for plan, pair in zip(plans, result["trials"], strict=True):
        covered = pair["covered"]
        for limits, row in ((plan, pair), (covered["ceilings"], covered)):
            reference = review.view(**limits, audit=True)
            if encode(reference["summary"]) != encode(row["summary"]):
                raise ValueError("resource summary differs from audited result")
        coverage = review.coverage(reference)
        if (coverage["unknown"], coverage["preserved"]) != (covered["unknownOutside"], covered["preservedOutside"]):
            raise ValueError("protection differs from audited coverage")
    print("engine", "rust" if review.table else "python", "rows", len(review.rows), "pairs", len(plans),
          "adjusted", sum(bool(r["covered"]["raised"]) for r in result["trials"]),
          "warm_ms", ms, "pairs_sha256", digest(encode(result)))


def handovers(path, jobs, receipt):
    """Check the December branch against every reachable time decision."""
    from loop_review import files, sessions

    sys.addaudithook(offline)
    history, _ = files.read(path)
    options = dict(phase="domain", at=1068, allow=["domain"], jobs=(jobs, receipt))
    expected = "d25cbf7372d861c829a9d88fc1788994a181206276a0abb762819acbd09b73b8"
    audited = sessions.ranges(history, 1000, 1_000_000, audit=True, **options)
    if digest(encode(audited)) != expected:
        raise ValueError("expected the December handover history and verification warning")
    checked = {}

    def open_history():
        forks = sessions.Forks(history, 1000, 1_000_000, **options)
        if forks.sha256 != expected:
            raise ValueError("threshold results differ from full replay")
        return forks

    forks, elapsed = timed(open_history, 5)
    for n in (57942, 57943):
        code = forks.select(n, expect_ranges=expected)
        checked[n] = encode(code)
        if n == 57943 and digest(checked[n]) != "edea05eaaa4500804425b31f63bac292b3032d88af9412c28af45849060e3b2c":
            raise ValueError("different selection at the recorded boundary")

    def select():
        left = encode(forks.select(57942, expect_ranges=expected))
        right = encode(forks.select(57943, expect_ranges=expected))
        if left != checked[57942] or right != checked[57943]:
            raise ValueError("repeated selection differs")

    _, pair = timed(select, 21)
    print("engine", "rust" if native.library() else "python", "starts", len(history["starts"]),
          "jobs", audited["ranges"][0]["jobs"]["total"], "ranges", len(audited["ranges"]),
          "open_ms", elapsed, "pair_ms", pair, "ranges_sha256", expected)


def selections(path, index_path, pin):
    """Time disclosure after the complete package check. Audit each query by full scan."""
    from loop_review import bundle, edits, files, selection

    sys.addaudithook(offline)
    package = bundle.read(Path(path))
    index = bundle.read(Path(index_path))
    table, elapsed = timed(lambda: selection.prepare(package, index, pin), 3)
    body = index["body"]
    print("engine", "rust" if native.library() else "python", "jobs", len(table.rows),
          "package_bytes", Path(path).stat().st_size, "audit_ms", elapsed)
    for label, matches in (
        ("crossing", lambda r: any(step["crossed"] for step in r["steps"])),
        ("inbox-change", lambda r: r.get("delivery", {}).get("changed")),
        ("violation", lambda r: bool(r["violations"])),
    ):
        expected = [r for r in table.rows if matches(r)]
        packet, issue = timed(lambda: table.select(index, [label], [], first=True), 31)
        raw = encode(packet) + b"\n"
        result, verify = timed(lambda: selection.verify(bundle.read(files.Embedded(raw)), pin, [label], first=True), 31)
        if encode(result["rows"]) != encode(expected[:1]):
            raise ValueError("first match differs from a full scan")
        print("first", label, "bytes", len(raw), "proof_nodes", len(packet["hidden"]),
              "select_ms", issue, "verify_ms", verify, "selection_sha256", digest(raw))
        packet, issue = timed(lambda: table.select(index, [label], []), 31)
        raw = encode(packet) + b"\n"
        result, verify = timed(lambda: selection.verify(bundle.read(files.Embedded(raw)), pin, [label]), 31)
        if encode(result["rows"]) != encode(expected):
            raise ValueError("disclosed rows differ from the full history")
        if any(r["outcome"] in ("intended", "unexpected") for r in expected):
            view = selection.Disclosure(packet, pin)
            patch, warm = timed(view.protect, 31)

            def propose():
                answer = selection.verify(bundle.read(files.Embedded(raw)), pin, [label], proposal=True)
                return encode(answer["proposal"]) + b"\n"

            proposal, complete = timed(propose, 31)
            if proposal != encode(patch) + b"\n":
                raise ValueError("prepared and independently verified patches differ")
            policy = dict(body["policy"], keepJobs=patch["keepJobs"])
            edits.check(files.review(package["history"], body["historySha256"], policy), patch["preview"])
            print("exceptions", label, "warm_ms", warm, "verify_propose_ms", complete,
                  "patch_bytes", len(proposal), "patch_sha256", digest(proposal))
        print("label", label, "matches", len(expected), "bytes", len(raw), "proof_nodes", len(packet["hidden"]),
              "select_ms", issue, "verify_ms", verify, "selection_sha256", digest(raw))

        if label == "crossing" and len(expected) > 1:
            jobs = [row["id"] for row in expected]
            mid = len(jobs) // 2
            sources = [files.Embedded(encode(table.select(index, [], subset)) + b"\n")
                       for subset in (jobs[:mid + 1], jobs[mid:])]

            def combine():
                a, b = map(bundle.read, sources)
                return selection.Disclosure(a, pin, [b])

            view, merge = timed(combine, 31)
            child, query = timed(lambda: view.select([label], []), 31)
            if encode(child) + b"\n" != raw:
                raise ValueError("joint selection differs from direct extraction")
            print("overlap", 1, "input_bytes", sum(len(f.raw) for f in sources),
                  "combine_ms", merge, "reselect_ms", query)
            if len(jobs) >= 4 and all(row["outcome"] in ("intended", "unexpected") for row in expected[:3]):
                patches = []
                for key in jobs[:2]:
                    data = encode(view.protect([key, jobs[2]])) + b"\n"
                    patches.append((data, digest(data)))
                (subset, outcome), warm = timed(lambda: view.after(patches, [label], first=True), 31)
                evidence = files.Embedded(encode(subset) + b"\n")
                again, verify = timed(lambda: selection.verify(
                    bundle.read(evidence), pin, [label], first=True, after=patches), 31)
                policy = dict(body["policy"], keepJobs=outcome["keepJobs"])
                full = files.review(package["history"], body["historySha256"], policy)
                edits.check(full, outcome["preview"])
                first = next((row["id"] for row in full["rows"] if matches(row)), None)
                if (encode(again["after"]) != encode(outcome)
                        or outcome["matches"] != ([] if first is None else [first])):
                    raise ValueError("first match after exceptions differs from full replay")
                print("first_after", first, "positions", again["selected"], "bytes", len(evidence.raw),
                      "patch_bytes", sum(len(p[0]) for p in patches), "warm_ms", warm, "verify_ms", verify)


if __name__ == "__main__":
    if sys.argv[1:] == ["--startup"]:
        startup()
    elif sys.argv[1:] in (["--paths"], ["--paths", "--finite"]):
        paths(finite="--finite" in sys.argv)
    elif sys.argv[1:] == ["--tradeoffs"]:
        tradeoffs()
    elif sys.argv[1:] == ["--calls"]:
        run(rounds=True)
    elif sys.argv[1:] == ["--compare"]:
        compare_signed()
    elif sys.argv[1:] == ["--follow"]:
        follow()
    elif sys.argv[1:] == ["--launches"]:
        launches()
    elif sys.argv[1:] == ["--prefix"]:
        prefix()
    elif sys.argv[1:] == ["--journal"]:
        journal()
    elif sys.argv[1:] == ["--turn-updates"]:
        turn_updates()
    elif sys.argv[1:] == ["--read-turn"]:
        read_turn()
    elif sys.argv[1:] in (["--prompt-updates"], ["--prompt-updates", "--jobs"]):
        prompt_updates(linked="--jobs" in sys.argv)
    elif sys.argv[1:] == ["--prompt-sweep"]:
        prompt_sweep()
    elif sys.argv[1:] == ["--prompt-forks"]:
        prompt_forks()
    elif sys.argv[1:] == ["--prompts"]:
        prompts()
    elif len(sys.argv) == 3 and sys.argv[1] == "--record" and sys.argv[2] in ("whole", "batches"):
        record(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--budgets":
        budgets(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--windows":
        windows(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--progress":
        progress(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--admissions":
        admissions(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--occupancy":
        occupancy(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--protection":
        protection(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "--inbox":
        inbox(*sys.argv[2:])
    elif len(sys.argv) == 5 and sys.argv[1] == "--handovers":
        handovers(*sys.argv[2:])
    elif len(sys.argv) == 5 and sys.argv[1] == "--selection":
        selections(*sys.argv[2:])
    elif len(sys.argv) == 1:
        run()
    else:
        sys.exit("usage: python3 engine/review_benchmark.py [--startup | --paths [--finite] | --tradeoffs | --calls | --compare | --follow | --launches | --prompts | --prompt-sweep | --prompt-updates [--jobs] | --prompt-forks | --turn-updates | --read-turn | --prefix | --journal | --record whole|batches | --budgets HISTORY | --progress HISTORY | --windows HISTORY | --admissions CAPTURE | --occupancy CAPTURE | --protection CAPTURE | --inbox PACKAGE PIN | --selection PACKAGE INDEX PIN | --handovers STARTS HISTORY RECEIPT]")
