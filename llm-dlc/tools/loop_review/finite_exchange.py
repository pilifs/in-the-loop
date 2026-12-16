"""Carry a private comparison and its exact replay inputs in one offline page."""
from base64 import b64decode, b64encode
import json
from pathlib import Path
from types import SimpleNamespace
import zlib

from . import bundle, consequences_page, digest, encode, files, review_reference

SCHEMA = "factory-finite-page/v1"
START = b'<script type="application/octet-stream" id="private-inputs">'
END = b'</script>'
LIMIT = 64 * 1024 * 1024
BASIS = ("history.loop", "inputs.loop", "reviews.loop", "links.loop")


def _record(reference, expected, *, framed):
    if not reference:
        return None
    data = files.content(reference[0])
    if framed:
        files.unpack(data, expected)
    elif digest(data) != expected:
        raise ValueError("signed journal changed during export")
    return [data.decode("ascii"), reference[1]]


def package(review, report, branch, answer):
    """No filenames or commands. An unverified replacement on disk must never enter the export."""
    publisher, worker = report["publisher"], report["worker"]
    matches = report.get("matches", [])
    included = [case["experimentSha256"] for case in matches if "experimentSha256" in case]
    experiments = [_record(ref, pin, framed=True) for ref, pin in
                   zip(review.references if included else (), included, strict=True)]
    basis = [files.frame(doc).decode("ascii") for doc in review.inputs]
    return dict(schema=SCHEMA, example=report["example"], basis=basis,
                focus=publisher["focus"] if publisher["custom"] else None,
                witness=_record(review.witness, publisher["journalSha256"], framed=False),
                experiments=experiments, pick=worker["pick"], scope=worker.get("scope"), match="matches" in report,
                branch=_record(branch, report["branch"]["packetSha256"], framed=True) if branch else None,
                answer=_record(answer, report["answer"]["journalSha256"], framed=False) if answer else None)


def _page(report, menu, payload):
    page = consequences_page.render(report, digest(encode(report)), menu, shared=True).encode()
    raw = page.replace(b"</body>", START + payload + END + b"</body>", 1)
    if len(raw) > LIMIT:
        raise ValueError("shared review exceeds 64 MiB, send the separate files")
    return raw


def write(path, review, report, branch, answer):
    data = encode(package(review, report, branch, answer))
    if len(data) > LIMIT:
        raise ValueError("replay inputs exceed 64 MiB, send the separate files")
    raw = _page(report, review.menu.data, b64encode(zlib.compress(data, level=1)))
    files.put(path, raw)
    return digest(raw)


def _unpack(raw):
    _, start, rest = raw.partition(START)
    payload, end, _ = rest.partition(END)
    compressed = b64decode(payload, validate=True)
    if not start or not end or b64encode(compressed) != payload:
        raise ValueError("expected one canonical evidence block")
    decoder = zlib.decompressobj()
    try:
        data = decoder.decompress(compressed, LIMIT+1)
    except zlib.error:
        raise ValueError("invalid compressed evidence") from None
    if len(data) > LIMIT or not decoder.eof or decoder.unused_data:
        raise ValueError("oversized, incomplete or trailing evidence")
    return payload, data


def _reference(value):
    if value is None:
        return None
    text, pin = value
    bundle._hex(pin)
    return files.Embedded(text.encode("ascii")), pin


def open_page(reference, reader, offline):
    """Trust the supplied page pin, never its HTML, verdicts or paths. Verify before any fork."""
    path, pin = reference
    bundle._hex(pin)
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT+1)
    if len(raw) > LIMIT or digest(raw) != pin:
        raise ValueError("shared review exceeds 64 MiB or differs from its supplied digest")
    payload, data = _unpack(raw)
    doc = json.loads(data)
    if (doc["schema"] != SCHEMA or doc["example"] not in review_reference.EXAMPLES
            or type(doc["match"]) is not bool or doc["answer"] and not doc["branch"]):
        raise ValueError("unsupported shared comparison")
    basis = {name: files.Embedded(text.encode("ascii")) for name, text in zip(BASIS, doc["basis"], strict=True)}
    focus = files.Embedded(encode(doc["focus"]) + b"\n") if doc["focus"] is not None else None
    args = SimpleNamespace(example=doc["example"], basis=basis, focus=focus, witness=_reference(doc["witness"]),
                           experiment=[_reference(row) for row in doc["experiments"]])
    review = reader(args, offline)
    branch, answer = _reference(doc["branch"]), _reference(doc["answer"])
    report = review.compare(doc["pick"], doc["scope"], match=doc["match"], branch=branch, answer=answer)
    # A compressed representation can vary between zlib versions. Check every
    # decompressed byte and retain only the strictly framed, inert base64.
    if (encode(package(review, report, branch, answer)) != data
            or _page(report, review.menu.data, payload) != raw):
        raise ValueError("received page differs from the replayed comparison")
    return review, report, branch, answer
