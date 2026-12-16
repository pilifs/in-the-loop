"""A self-contained private scope review. Compare bytes without interpreting received HTML."""
import json
from pathlib import Path

from . import bundle, digest, encode, files, paths_page

SCHEMA = "factory-question-page/v1"
START = b'<script type="application/json" id="replay-inputs">'
END = b'</script>\n'
# The reference page is about 13 MiB. Check the pin before decoding any supplied data.
LIMIT = 64 * 1024 * 1024


def render(history, inputs, report, pin, answers):
    """Keep the data section inert and independent of the browser's numeric representation."""
    data = dict(schema=SCHEMA, history=history, inputs=inputs, scope=report["scope"]["proposal"], answers=answers)
    return render_bytes(encode(data), report, pin)


def render_bytes(payload, report, pin):
    body = payload.replace(b"<", b"\\u003c")
    page = paths_page.render(report, pin, shared=True).encode()
    prefix, mark, tail = page.partition(b"</body>")
    if not mark:
        raise ValueError("missing page boundary")
    raw = prefix + START + body + END + mark + tail
    if len(raw) > LIMIT:
        raise ValueError("shared review exceeds 64 MiB, send the separate evidence files")
    return raw


def read(path, expected):
    bundle._hex(expected)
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
    if (set(data) != {"schema", "history", "inputs", "scope", "answers"}
            or data["schema"] != SCHEMA or history["schema"] != files.HISTORY):
        raise ValueError("unsupported review data")
    bundle._hex(history["revision"], 40)
    h, i = encode(history), encode(inputs)
    sha, pin = digest(h), digest(i)
    if sha != inputs["proof"]["historySha256"] or pin != data["scope"]["evidenceSha256"]:
        raise ValueError("embedded evidence differs from the selected history")
    return sha, pin, h, i
