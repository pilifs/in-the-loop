"""A self-contained private scope review. Compare bytes without interpreting received HTML."""
import json
from pathlib import Path

from . import bundle, digest, encode, files, paths_page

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
    body = payload.replace(b"<", b"\\u003c")
    page = paths_page.render(report, pin, shared=True, prices=prices).encode()
    prefix, mark, tail = page.partition(b"</body>")
    if not mark:
        raise ValueError("missing page boundary")
    raw = prefix + START + body + END + mark + tail
    if len(raw) > LIMIT:
        raise ValueError("shared review exceeds 64 MiB, send the separate evidence files")
    return raw


def read(path, expected):
    bundle.unhex(expected)
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT or digest(raw) != expected:
        raise ValueError("review page exceeds 64 MiB or differs from its supplied digest")
    begin = raw.find(START)
    end = raw.find(END, begin + len(START))
    if begin == -1 or end == -1:
        raise ValueError("expected a shared page with replay inputs")
    data = json.loads(raw[begin + len(START):end])
    return raw, data, *validate(data)


def validate(data):
    sha, pin, _, _ = _checked(data)
    return sha, pin


def checked_page(data):
    """Use the same canonical evidence bytes to verify the digests and regenerate the page."""
    sha, pin, history, inputs = _checked(data)
    return sha, pin, files.object_bytes(data, history=history, inputs=inputs)


def _checked(data):
    history, inputs = data["history"], data["inputs"]
    check_header(data, embedded=True)
    h, i = encode(history), encode(inputs)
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
