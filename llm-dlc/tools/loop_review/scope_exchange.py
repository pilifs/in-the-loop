"""A self-contained private scope review. Compare bytes without interpreting received HTML."""
import json
from pathlib import Path

from . import bundle, digest, document, encode, files, paths_page

SCHEMA = "factory-question-page/v1"
PRICED = "factory-question-page/v2"
START = b'<script type="application/json" id="replay-inputs">'
END = b'</script>\n'
# The reference page is about 13 MiB. Check the pin before decoding any supplied data.
LIMIT = 64 * 1024 * 1024


def render(history, inputs, report, pin, answers, *, prices=None):
    """Keep the data section inert and independent of the browser's numeric representation."""
    data = dict(schema=SCHEMA, history=history, inputs=inputs, scope=report["scope"]["proposal"], answers=answers)
    if prices is not None:
        data.update(schema=PRICED, sweepSha256=prices["sweepSha256"])
    return render_bytes(encode(data), report, pin, prices=prices)


def reproduce_prices(study, data):
    """Recompute the entire menu before using its scope or checking its page."""
    if data["schema"] == SCHEMA:
        return None
    from . import question_scope
    scope = data["scope"]
    prices = question_scope.tradeoffs(study, scope["selected"])
    if (prices["sweepSha256"] != data["sweepSha256"]
            or digest(encode(scope)) not in {r["scopeSha256"] for r in prices["choices"]}):
        raise ValueError("price comparison or selected scope differs from replay")
    return prices


def render_bytes(payload, report, pin, *, prices=None):
    body = document.inert(payload)
    page = paths_page.render(report, pin, shared=True, prices=prices).encode()
    end = page.find(b"</body>")
    if end == -1:
        raise ValueError("missing page boundary")
    if len(page) + len(START) + len(body) + len(END) > LIMIT:
        raise ValueError("shared review exceeds 64 MiB, send the separate evidence files")
    view = memoryview(page)
    return b"".join((view[:end], START, body, END, view[end:]))


def extract(path, expected):
    """Authenticate the file and locate its inert data. No authority over the contents."""
    bundle.unhex(expected)
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT or digest(raw) != expected:
        raise ValueError("review page exceeds 64 MiB or differs from its supplied digest")
    begin = raw.find(START)
    end = raw.find(END, begin + len(START))
    if begin == -1 or end == -1:
        raise ValueError("expected a shared page with replay inputs")
    return raw, raw[begin + len(START):end]


def read(path, expected):
    raw, payload = extract(path, expected)
    data = json.loads(payload)
    return raw, data, *validate(data)


def validate(data):
    sha, pin, _, _ = _checked(data)
    return sha, pin


def checked_page(data):
    """Use the same canonical evidence bytes to verify the digests and regenerate the page."""
    sha, pin, history, inputs = _checked(data)
    return sha, pin, files.object_bytes(data, history=history, inputs=inputs)


def registration(frames):
    """Keep the decoded registration paired with its own authenticated bytes."""
    (_, plan), basis = frames.registration()
    if not isinstance(plan, dict) or "page" not in plan:
        raise ValueError("unexpected question review registration")
    page = plan["page"]
    if basis is None:
        return plan, checked_page(page)
    payload, history, inputs = basis
    # Both inner digests, the history checks and page replay still apply.
    sha, pin, _, _ = _checked(page, (history, inputs))
    return plan, (sha, pin, bytes(payload))


def _checked(data, basis=None):
    history, inputs = data["history"], data["inputs"]
    check_header(data, embedded=True)
    h, i = basis if basis is not None else (encode(history), encode(inputs))
    sha, pin = digest(h), digest(i)
    if sha != inputs["proof"]["historySha256"] or pin != data["scope"]["evidenceSha256"]:
        raise ValueError("embedded evidence differs from the selected history")
    files.validate_history(history)
    return sha, pin, h, i


def check_header(data, *, embedded):
    fields = {"schema", "scope", "answers"}
    if embedded:
        fields.update(("history", "inputs"))
    if data.get("schema") == PRICED:
        fields.add("sweepSha256")
        if data.get("answers") is not None:
            raise ValueError("a price comparison cannot carry implementation answers")
        bundle.unhex(data.get("sweepSha256"))
    elif data.get("schema") != SCHEMA:
        raise ValueError("unsupported review data")
    if set(data) != fields:
        raise ValueError("unsupported review data")
