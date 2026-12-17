"""Read a signed, bounded series of local runner exchanges without loading candidate code."""
import json

from . import bundle, decode, digest, encode, implementation, native, same

CHALLENGE = "factory-runner-challenge/v1"
FRAME = "factory-runner-witness/v1"
MAX_ATTEMPTS = 6


def challenge(report, evidence):
    return dict(schema=CHALLENGE, reviewSha256=digest(encode(report)),
                manifestSha256=evidence["manifestSha256"] if evidence else None,
                questions=implementation.questions(report))


def check_candidate(candidate):
    if set(candidate) != {"programSha256", "code"} or set(candidate["code"]) != {"choices", "rules"}:
        raise ValueError("unexpected candidate fields")
    for sha in (candidate["programSha256"], *candidate["code"].values()):
        bundle._hex(sha)


def snapshot(raw):
    """Hash, decode and iterate a single version of the input."""
    if type(raw) is bytes:
        return raw
    if isinstance(raw, (bytearray, memoryview, bytes)):
        return memoryview(raw).tobytes()
    raise ValueError("expected witness bytes")


def _lines(raw):
    offset = 0
    while offset < len(raw):
        end = raw.find(b"\n", offset)
        if end < 0:
            raise ValueError("incomplete or noncanonical witness record")
        yield raw[offset:end]
        offset = end + 1


def _spans(data, index, prior):
    spans = native.read(data, {"Witness": [index, prior]})
    if isinstance(spans, str):
        raise ValueError(f"invalid witness {spans}")
    if spans is None:
        raise ValueError("missing native witness validation")
    return spans


def _decode(data, index, prior, page=None):
    """Return the decoded envelope and byte ranges in this exact immutable line."""
    spans = _spans(data, index, prior) if native.library() else None
    if page is not None and spans is not None and spans[1]:
        # The native scan checked the complete canonical envelope and found
        # this exact field. Skip decoding only a byte-identical page. The
        # signature and every commitment still cover the original line.
        start, end = spans[1][0]
        if end - start != len(page) or not data.startswith(page, start):
            raise ValueError("signed reviews start from different pages")
        record = json.loads(data[:start] + b"null" + data[end:])
        record["body"]["event"]["page"] = page
    elif spans is not None:
        record = json.loads(data)
    if spans is not None:
        return record, *spans

    # The source reader enforces the same canonical form and depth limit.
    record = decode(data)
    if not isinstance(record, dict) or set(record) != {"body", "signature"}:
        raise ValueError("incomplete or noncanonical witness record")
    body = record["body"]
    if (not isinstance(body, dict)
            or set(body) != {"schema", "witness", "previous", "sequence", "unixNs", "event"}
            or not isinstance(body["schema"], str) or body["previous"] != prior
            or type(body["sequence"]) is not int or body["sequence"] != index
            or type(body["unixNs"]) is not int or body["unixNs"] < 0):
        raise ValueError("broken witness sequence or previous digest")
    # Canonical order and the two exact keys fix both body boundaries.
    prefix = b'{"body":'
    suffix = b',"signature":' + encode(record["signature"]) + b'}'
    return record, (len(prefix), len(data) - len(suffix)), None, None


def _records(lines, fingerprint, schema, project, committed, page=None):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    prior = None
    public = None
    for index, line in enumerate(lines):
        # A trusted projector verifies the omitted value's exact spelling.
        # Validate everything around it and authenticate the original bytes.
        line = snapshot(line)
        data = line
        if project and index:
            # The caller may have edited its decoded registration. Always
            # derive the projector's context from the authenticated start.
            start, end, value = project(json.loads(registration)["body"]["event"], line)
            data = line[:start] + b"null" + line[end:]
        record, (a, b), spans, event_span = _decode(data, index, prior, page)
        body = record["body"]
        signature = bundle.unhex(record["signature"], 128)
        if schema is not None and schema != body["schema"]:
            raise ValueError("broken witness sequence or previous digest")
        key = bundle.unhex(body["witness"])
        if public is None:
            schema = body["schema"]
            fingerprint = digest(key) if fingerprint is None else fingerprint
            public = Ed25519PublicKey.from_public_bytes(key)
        if digest(key) != fingerprint:
            raise ValueError("witness fingerprint differs from the supplied pin")
        if project and index:
            b += len(line) - len(data)
            if not a <= start < end <= b:
                raise ValueError("projection outside the signed body")
        try:
            public.verify(signature, memoryview(line)[a:b])
        except InvalidSignature:
            raise ValueError("invalid witness signature") from None
        parent, prior = prior, digest(line)
        item = body["event"]
        if committed is not None:
            event_pin = None
            if index:
                # Hash the same canonical event separately from the signed
                # envelope. The registration is always compared in full.
                event_pin = digest(memoryview(line)[slice(*event_span)] if event_span else encode(item))
            committed(prior, event_pin)
        if project:
            if not index:
                registration = line
            else:
                item = item, value
        event = body["unixNs"], item
        basis = tuple(memoryview(line)[i:j] for i, j in spans) if spans else None
        del line, data, record, body, item
        yield schema, fingerprint, event, (index, parent, prior), basis
        del basis


def open_frames(raw, fingerprint=None, schema=None, *, project=None):
    """Read the signed registration once. With no pin this identifies only the file's own signer."""
    return open_lines(_lines(snapshot(raw)), fingerprint, schema, project=project)


class _Frames:
    """Keep the authenticated position together with the most recent returned event."""

    def __init__(self, first, records):
        self._first, self._records = first, records
        self.link = None

    def __iter__(self):
        return self

    def registration(self):
        """Consume the first event and any signed page spans together, once."""
        if self._first is None:
            raise ValueError("expected a fresh witness registration")
        (event, self.link, basis), self._first = self._first, None
        return event, basis

    def __next__(self):
        if self._first is not None:
            return self.registration()[0]
        _, _, event, self.link, _ = next(self._records)
        return event


def open_lines(lines, fingerprint, schema=None, *, project=None, committed=None):
    """Each input is one complete LF-delimited record with its LF removed.

    A trusted projector receives the registration and each later line.
    It must validate one canonical subvalue and return its exact byte span
    and reduction. The returned event pairs its metadata (null in that
    position) with the reduction. Signatures and links cover original bytes.

    With no projector, committed(record_digest, event_digest) observes
    authenticated boundaries. Registration has no separate event digest.
    This establishes no application outcome before replay.
    """
    if committed is not None and project is not None:
        raise ValueError("event digests require unprojected records")
    return _open(_records(lines, fingerprint, schema, project, committed))


def open_peer(raw, schema, page):
    """The paired reader accepts an exact page as bytes or a freshly decoded object."""
    return _open(_records(_lines(snapshot(raw)), None, schema, None, None, snapshot(page)))


def _open(records):
    try:
        kind, signer, first, link, basis = next(records)
    except StopIteration:
        raise ValueError("missing witness registration") from None
    return kind, signer, _Frames((first, link, basis), records)


def _verify(raw, fingerprint, schema=FRAME):
    """Compatibility entry point for readers pinned by source digest."""
    if not fingerprint:
        raise ValueError("missing witness fingerprint")
    return open_frames(raw, fingerprint, schema)[2]


def _close(event, candidate, questions):
    status, code, answers = event["status"], event["exit"], event["answers"]
    if set(event) != {"status", "exit", "answers", "elapsedNs"} or (
            type(event["elapsedNs"]) is not int or event["elapsedNs"] < 0
            or (code is not None and type(code) is not int)):
        raise ValueError("invalid witness completion")
    if status == "returned" and code == 0:
        implementation.validate(questions, answers)
        if not same(answers["code"], candidate["code"]):
            raise ValueError("answer code differs from the witnessed program")
    elif answers is not None or not ((status == "timeout" and code is None)
                                     or (status in ("missing", "invalid") and code == 0)
                                     or (status == "failed" and code != 0)):
        raise ValueError("inconsistent witness response")


class Exchange:
    """Follow one checked registration, including interrupted and failed attempts."""

    def __init__(self, attempts, rounds, *, report, stream=None, publish=None, expect=None):
        if (stream is not None and publish is not None) or (expect is not None and stream is None):
            raise ValueError("choose replay or publication")
        if (type(report) is not bool or type(attempts) is not int or not 1 <= attempts < 2**32
                or type(rounds) is not int or not 1 <= rounds < 2**32):
            raise ValueError("invalid exchange plan")
        self.plan = dict(attempts=attempts, rounds=rounds, report=report)
        self.state = {"Ready": dict(attempt=1, round=1)}
        self.pending = self._feed = None
        self._publish, self._expect = publish, expect
        self._stream = stream = publish if publish is not None else stream
        if stream is not None:
            offset, parent, self._head = stream.link
            bundle.unhex(self._head)
            if type(offset) is not int or offset != 0 or parent is not None:
                raise ValueError("expected a signed registration before the first request")
            self._next = 1
            if native.library():
                self._feed = native.Prepared({"Exchange": [self.plan, self._head]})

    @property
    def complete(self):
        return self.state == "Complete"

    def start(self, number, step, sha, *, program=None, kind=None):
        if type(number) is not int or type(step) is not int:
            raise ValueError("invalid attempt or round")
        record = None
        if program is not None:
            bundle.unhex(program)
            if self.plan["report"]:
                if not isinstance(kind, str) or not kind:
                    raise ValueError("missing question kind")
                record = dict(attempt=number, kind=kind, questionsSha256=sha, programSha256=program)
            else:
                record = dict(start=number, programSha256=program)
        self._apply("Start", dict(attempt=number, round=step, subject=list(bundle.unhex(sha))), record)

    def finish(self, event, candidate, questions):
        _close(event, candidate, questions)
        answer = event["answers"]
        self._apply("Finish", list(bundle.unhex(answer["questionsSha256"])) if answer is not None else None, event)

    def report(self, number, sha=None):
        if type(number) is not int:
            raise ValueError("invalid attempt")
        if sha is not None:
            bundle.unhex(sha)
        self._apply("Report", number, dict(attempt=number, reportSha256=sha) if sha is not None else None)

    def _apply(self, kind, value, record):
        if record is None and (self._publish is not None or self._expect is not None):
            raise ValueError("missing signed exchange event")
        if self._expect is not None and kind != "Finish":
            # The response adapter already obtained the signed Finish.
            self._expect(record)
        if self._publish is not None:
            self._publish(record, prepare=lambda link: self._stage(link, kind, value))
        elif self._stream is None:
            # An isolated transition has no issuing record or effect ID.
            self.state = self._portable(kind, value)
        elif self._feed:
            self.state, self.pending = self._checked({"Replay": [self._stream.link, {kind: value}]})
        else:
            link = self._stream.link
            self._stage(link, kind, value)(link)

    def _checked(self, operation):
        decision, pending = self._feed.query({"Exchange": operation})
        if "Err" in decision:
            raise ValueError("unexpected exchange event: " + decision["Err"])
        return decision["Ok"], pending

    def _stage(self, link, kind, value):
        """Return a confirmation callback. No state or request is visible before sync."""
        if self._feed:
            self._checked({"Stage": [link, {kind: value}]})

            def confirm(actual):
                self.state, self.pending = self._checked({"Confirm": actual})
            return confirm

        offset, previous, record = link
        bundle.unhex(record)
        if type(offset) is not int or (offset, previous) != (self._next, self._head):
            raise ValueError("exchange does not follow the verified records")
        state = self._portable(kind, value)
        pending = [record, offset, 0, bytes(value["subject"]).hex()] if kind == "Start" else None

        def apply(actual):
            if not same(actual, link) or (self._next, self._head) != (offset, previous):
                raise ValueError("confirmation differs from staged exchange event")
            self._next, self._head = offset + 1, record
            self.state, self.pending = state, pending
        return apply

    def _portable(self, kind, value):
        if self.complete:
            raise ValueError("event outside the registered range")
        phase, item = next(iter(self.state.items()))
        n = item["attempt"]
        if phase == "Ready" and kind == "Start" and (value["attempt"], value["round"]) == (n, item["round"]):
            return {"Pending": value}
        if phase == "Pending" and kind == "Finish":
            if value is not None:
                if value != item["subject"]:
                    raise ValueError("answer belongs to a different request")
                if item["round"] < self.plan["rounds"]:
                    return {"Ready": dict(attempt=n, round=item["round"] + 1)}
                if self.plan["report"]:
                    return {"Confirm": dict(attempt=n)}
        elif phase != "Confirm" or kind != "Report" or value != n:
            raise ValueError("unexpected exchange event")
        return "Complete" if n == self.plan["attempts"] else {"Ready": dict(attempt=n + 1, round=1)}


def inspect(raw, request, pin, *, previous=None):
    """A signed prefix can show a launch without a completion. Never turn it into a pass."""
    if not pin:
        raise ValueError("supply the witness key fingerprint with --expect-witness")
    raw = snapshot(raw)
    frames = _verify(raw, pin)
    registered, plan = next(frames, (None, {}))
    if previous and plan.get("challengeSha256") != digest(encode(request)):
        request = previous()
    if (set(plan) != {"challengeSha256", "candidates"} or plan["challengeSha256"] != digest(encode(request))
            or not isinstance(plan["candidates"], list) or not 1 <= len(plan["candidates"]) <= MAX_ATTEMPTS):
        raise ValueError("expected a registration for this exact review and challenge")
    exchange = Exchange(len(plan["candidates"]), 1, report=False, stream=frames)
    subject = digest(encode(request["questions"]))
    attempts, responses = [], {}
    for number, candidate in enumerate(plan["candidates"], 1):
        check_candidate(candidate)
        attempt = dict(candidate, number=number, status="unstarted")
        attempts.append(attempt)
        started, event = next(frames, (None, None))
        if started is None:
            continue
        if not same(event, dict(start=number, programSha256=candidate["programSha256"])):
            raise ValueError("witness start differs from the registered order")
        exchange.start(number, 1, subject)
        attempt.update(started=started, status="unconfirmed")
        finished, event = next(frames, (None, None))
        if finished is None:
            continue
        exchange.finish(event, candidate, request["questions"])
        attempt.update(finished=finished, status=event["status"], exit=event["exit"], elapsedNs=event["elapsedNs"])
        if event["status"] == "returned":
            responses[number] = event["answers"]
            attempt["answersSha256"] = digest(encode(event["answers"]))
    if next(frames, None) is not None:
        raise ValueError("witness event outside the registered range")
    summary = dict(schema=FRAME, fingerprint=pin, registered=registered, challengeSha256=plan["challengeSha256"],
                   transcriptSha256=digest(raw), complete=exchange.complete, attempts=attempts)
    return summary, responses


def check(report, evidence, args):
    request = challenge(report, evidence)
    summary, responses = inspect(args.witness.read_bytes(), request, args.expect_witness,
                                 previous=lambda: dict(request, questions=implementation.questions(report, legacy=True)))
    choices = summary["attempts"]
    if args.attempt is not None and not 1 <= args.attempt <= len(choices):
        raise ValueError("attempt outside the registered range")
    if args.expect_program is not None and not args.attempt and len(choices) != 1:
        raise ValueError("select --attempt when pinning one program among several")
    selected = args.attempt if args.attempt is not None else next(iter(responses), 1)
    summary["selected"] = selected
    if args.expect_program is not None and choices[selected - 1]["programSha256"] != args.expect_program:
        raise ValueError("program differs from the supplied pin")
    displayed = None
    for attempt in choices:
        number = attempt["number"]
        if number not in responses:
            continue
        comparison = implementation.compare(report, responses[number])
        counts = comparison["summary"]
        attempt.update(differences=counts["differences"], controls=len(comparison["controls"]),
                       unasked=counts["unasked"], unaskedControls=counts["unaskedControls"],
                       violations=counts["violations"], matched=counts["matched"], unknown=counts["unknown"])
        comparison.update(locallyComputed=False, witnessed=True)
        if number == selected:
            displayed = comparison
        else:
            attempt["comparison"] = comparison
    if args.check_runner:
        local = implementation.answer(implementation.recorded_questions(report, responses.get(selected)))
        if not same(local, responses.get(selected)):
            raise ValueError("local runner did not reproduce the selected witnessed answers")
        displayed["locallyComputed"] = True
    checked = [a for a in choices if args.attempt is None or args.attempt == a["number"]]
    summary["missingInputs"] = any(a.get("unasked") or a.get("unaskedControls") for a in checked)
    summary["matched"] = not (args.check and summary["missingInputs"]) and all(
        a["status"] == "returned" and not (a["differences"] or a["controls"] or a["violations"]) for a in checked)
    summary["ok"] = summary["complete"] and summary["matched"]
    summary["scope"] = "selected" if args.attempt else "all"
    return summary, displayed


def describe(summary):
    print("Local execution witness ·", summary["fingerprint"])
    print("Registered attempts ·", len(summary["attempts"]), "·",
          "complete" if summary["complete"] else "incomplete", "· checking", summary["scope"])
    if summary.get("matched") and not summary["complete"]:
        print("Selected calls matched. The incomplete registration prevents acceptance.")
    for a in summary["attempts"]:
        shown = " · selected" if a["number"] == summary["selected"] else ""
        detail = (f" · {a['differences']} historical and {a['controls']} generated differences"
                  f" · {a['violations']} violations · {a['unasked']} jobs missing exact inputs" if "differences" in a else "")
        print(f"  {a['number']} · {a['programSha256']} · {a['status']}{detail}{shown}")
    print("This key reports local subprocess exchanges only. Other cohorts may exist.")
