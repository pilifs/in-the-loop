"""An optional delivery-only exercise after Q105 eligibility and one complete Q158 approval."""
from contextlib import ExitStack
from copy import copy
from dataclasses import dataclass
import gzip
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
from time import monotonic
import zlib

from factory.services import session_history as history, session_pages as pages, session_release as release
from factory.services.session_history import encode, digest
from factory.services.session_release_delivery import Blocked, Object, WORKER, check

BLOCK = 64 << 10
LIMIT = history.LIMIT
SCRATCH = 128 << 20
VERSIONS = 32


@dataclass(frozen=True, repr=False)
class Review:
    """The independent Q158 file, current selection and disclosure owner, for one session."""
    path: Path
    receipt: pages.Receipt
    current: object
    permit: object
    grants: dict
    metadata: dict
    pricing: dict
    revision: str
    approval_bytes: int = pages.index.APPROVAL_BYTES


def _members(raw):
    """Exactly Q105's deterministic gzip members, one complete JSONL record at a time."""
    with BytesIO(raw) as src:
        count = 0
        while line := src.readline(pages.RELEASE_RECORD + 1):
            count += 1
            check(len(line) <= pages.RELEASE_RECORD and line.endswith(b"\n") and b"\r" not in line,
                  "unsupported release record")
            check(count <= pages.index.APPROVAL_LINES, "too many records")
            yield gzip.compress(line, mtime=0)
        check(count, "empty representation")


def representation(alias, raw):
    """Build a proposed identity for a fixture owner. This assigns no rights."""
    check(type(raw) is bytes and 0 < len(raw) <= LIMIT, "unsupported decoded size")
    h, size = sha256(), 0
    for part in _members(raw):
        size += len(part)
        check(size <= LIMIT, "unsupported encoded size")
        h.update(part)
    sha = digest(raw)
    return Object(release.address(alias, sha), sha, len(raw), h.hexdigest(), size)


def _sizes(item):
    check(type(item.size) is int and 0 < item.size <= LIMIT, "unsupported decoded size")
    check(type(item.compressed) is int and 0 < item.compressed <= LIMIT, "unsupported encoded size")


def _write(file, item, body):
    _sizes(item)
    check(type(body) is bytes and len(body) == item.size and digest(body) == item.sha256, "wrong source version")
    h, size = sha256(), 0
    for part in _members(body):
        size += len(part)
        check(size <= item.compressed and file.write(part) == len(part), "incomplete staged write")
        h.update(part)
    check((size, h.hexdigest()) == (item.compressed, item.encoded), "unsupported encoded representation")
    file.flush()


def _readback(file, item):
    """Check the origin directly, independent of the encoder and the Worker."""
    _sizes(item)
    plain, compressed = sha256(), sha256()
    length = size = count = 0
    decoder = None
    file.seek(0)
    try:
        while block := file.read(BLOCK):
            size += len(block)
            check(size <= item.compressed, "unexpected encoded tail")
            compressed.update(block)
            while block:
                if decoder is None or decoder.eof:
                    count += 1
                    check(count <= pages.index.APPROVAL_LINES, "unsupported member count")
                    decoder = zlib.decompressobj(31)
                data = decoder.decompress(block, BLOCK)
                block = decoder.unused_data if decoder.eof else decoder.unconsumed_tail
                length += len(data)
                check(length <= item.size, "excess decoded bytes")
                plain.update(data)
    except zlib.error:
        raise Blocked("unsupported or damaged gzip") from None
    check(decoder and decoder.eof and (size, compressed.hexdigest()) == (item.compressed, item.encoded),
          "incomplete encoded readback")
    check((length, plain.hexdigest()) == (item.size, item.sha256), "incorrect decoded readback")


def _bridge(route, files, permit):
    """Only the child inherits the private origin. Recheck before exposure and during streaming."""
    node = shutil.which("node")
    check(node and 0 < len(files) <= VERSIONS, "staged Worker unavailable")
    entries = [[item.key, file.fileno(), item.approval()] for item, file in files.items()]
    control = encode(dict(selected=route[0], generation=route[1], entries=entries))
    check(len(control) <= BLOCK, "unsupported bridge manifest")
    end = monotonic() + 30
    with subprocess.Popen([node, str(WORKER), "--staged"], cwd=WORKER.parent, env={"LANG": "C"},
                          pass_fds=tuple(row[1] for row in entries), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        try:
            child.stdin.write(len(control).to_bytes(4) + control)
            child.stdin.flush()
            answer = bytearray()
            while True:
                check(select.select([child.stdout], [], [], max(0, end - monotonic()))[0],
                      "staged Worker timed out")
                piece = os.read(child.stdout.fileno(), 4096)
                if not piece:
                    break
                answer.extend(piece)
                check(len(answer) <= BLOCK, "unsupported bridge reply")
                if answer == b"?\n":
                    permit()
                    child.stdin.write(b"1")
                    child.stdin.flush()
                    answer.clear()
            check(child.wait(timeout=1) == 0, "staged Worker refused")
            result = json.loads(answer)
        except Blocked:
            raise
        except (OSError, subprocess.SubprocessError, ValueError):
            raise Blocked("staged Worker unavailable") from None
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    permit()
    expected = sum(i.compressed for i in files)
    check(result["responses"] == 4*len(files) and result["reads"] == result["hits"] == 2*len(files)
          and result["transferred"] == 3*expected and result["cached"] == len(files), "incomplete served readback")
    return result


class _Fence:
    """Use the live Q105 decision logic without ever starting its withdrawal or cleanup effects."""
    def __init__(self, delivery):
        self.selected, self.generation = delivery.selected, delivery.generation
        self.denied, self.pending = dict(delivery.denied), frozenset(delivery.pending)
        check(not self.pending, "unresolved removal")

    def fence(self, *_):
        raise Blocked("workspace denial")


def _rights(service, plan, review):
    check(service.plan is plan and service.git.refs() == (plan.base, plan.head), "changed release range")
    review.receipt.pin.check(review.current)
    gated = copy(service)
    gated.delivery = _Fence(service.delivery)
    gated._permit()


def eligibility(census, pin):
    """Explain unsupported inputs even if the older freeze cannot build a plan for them."""
    check(type(census) is bytes and len(census) <= 16 << 20, "unsupported release selection")
    check(digest(census) == pin, "changed release selection")
    doc = json.loads(census)
    withheld = {(r["session"], r["sha256"]) for r in doc["occurrences"] if r["visibility"] != "public"}
    for row in doc["occurrences"]:
        if row["occurrence"] not in doc["approvals"]:
            continue
        check((row["session"], row["sha256"]) not in withheld, "shared or withheld name")
        check(row["kind"] != "uncommitted", "silent end")
        check(row["commits"] or (row["kind"] == "helper" and not row["cut"]),
              "unbound or retained-only version")
    return doc


def _selection(doc, members):
    """Only exact linked versions. Whole-session approval still includes all selected helpers."""
    rows = {r["occurrence"]: r for r in doc["occurrences"]}
    check(members and len(members) <= VERSIONS and len({m.session for m in members}) == 1,
          "one complete session required")
    check(sum(bool(rows[m.name]["current"]) for m in members) == 1, "missing current session")
    for member in members:
        row = rows[member.name]
        check(row["visibility"] == "public", "shared or withheld name")
        check(member.name == member.body and member.original == member.item.key,
              "unsupported corrected representation")
        _sizes(member.item)
    check(sum(m.item.compressed for m in members) <= SCRATCH, "unsupported staged total")


def _approve(plan, doc, review, report):
    """Bind the portable bytes, links, grants and all helpers to the very same selected range."""
    pin = review.receipt.pin
    rows = doc["occurrences"]
    check(type(review.approval_bytes) is int and 0 < review.approval_bytes <= LIMIT, "unsupported approval budget")
    check(review.revision in plan.revisions and review.grants.keys() == review.metadata.keys()
          == {m.name for m in plan.members}, "incomplete whole-session selection")
    for member in plan.members:
        grant = review.grants[member.name]
        check((grant["sha256"], grant["bytes"], grant["id"]) ==
              (member.item.sha256, member.item.size, member.item.key.split("/")[1]), "wrong release version")
    streams = pages.Streams(json.loads(plan.prefix)["events"], plan.revisions,
                            ({k: v for k, v in row.items() if k != "commits"} for row in rows),
                            ([row["occurrence"], rev] for row in rows for rev in row["commits"]),
                            ([n, g] for n, g in review.grants.items()),
                            ([n, m] for n, m in review.metadata.items()), [review.pricing])
    check(pin == pages.pin(plan.repo, plan.head, doc["eventHead"], doc["seq"], streams)
          and pin.prefix == doc["prefix"], "different portable selection")
    approved = []

    def decide(sid, kind, body):
        allowed = review.permit(sid, kind, body)
        if kind == "session" and allowed is True:
            approved.append(sid)
        return allowed

    work = pages.Work()

    def progress(point):
        if point == "verified":
            report["coverage"] = True

    try:
        result = pages.read(review.path, review.receipt, review.current, decide, work=work, progress=progress,
                            revision=review.revision, approval_bytes=review.approval_bytes)
    except history.Incomplete as error:
        if report["coverage"] and error.state == "unsupported whole-session approval":
            selected = [review.grants[r["occurrence"]] for r in rows if r["visibility"] == "public"
                        and (r["current"] or r["kind"] == "helper")]
            check(sum(g["bytes"] for g in selected) <= review.approval_bytes, "whole-session byte budget exceeded")
            check(work.records <= pages.index.APPROVAL_LINES, "whole-session record budget exceeded")
        raise
    finally:
        report["indexBytes"] = work.scratch
    check(not result["partial"] and approved == [plan.members[0].item.key.split("/")[1]],
          "incomplete whole-session approval")
    trace = result["trace"]
    expected = {row["sha256"] for row in rows if row["visibility"] == "public" and review.revision in row["commits"]}
    check(expected and trace["state"] == "available" and {b["representation"] for b in trace["bindings"]} == expected,
          "missing historical link")
    return len(trace["bindings"])


def rehearse(service, census, review, *, progress=None):
    """An aggregate delivery observation only. Never mutate the service or advance a release."""
    plan = service.plan
    report = dict(eligibility=False, coverage=False, wholeSession=False, historicalLinks=0, staged=0, direct=0,
                  served=0, promoted=False)
    phase = "eligibility"
    try:
        check(type(service) is release.Release, "unsupported release service")
        doc = eligibility(census, plan.inventory)
        check(plan.members and not plan.jobs, "unsupported mixed obligations")
        _selection(doc, plan.members)
        check(release.freeze(service.git, plan.prefix, census, plan.inventory) == plan, "changed selection")
        tmp = Path(os.environ["TMPDIR"])
        check(tmp.is_absolute() and tmp.resolve() == tmp and not tmp.is_relative_to("/tmp") and
              review.path.resolve(strict=True).is_relative_to(tmp), "disposable scratch required")

        def permit():
            _rights(service, plan, review)

        permit()
        report["eligibility"] = True
        phase = "whole-session"
        report["historicalLinks"] = _approve(plan, doc, review, report)
        permit()
        report["wholeSession"] = True
        primary = next(r for r in doc["occurrences"] if r["current"] and r["visibility"] == "public")
        previous = [r for r in doc["occurrences"] if r["visibility"] == "public"
                    and not r["current"] and r["kind"] != "helper"]
        files = {}
        with ExitStack() as stack:
            for member in plan.members:
                phase = "custody"
                permit()
                item = member.item
                body = service.custody.read(member.body, item.sha256, item.size)
                check(service.render(member) == body, "render or marker changed")
                if primary["occurrence"] == member.name:
                    for row in previous:
                        n = row["bytes"]
                        check(0 < n <= len(body) and body[n-1] == 10 and
                              digest(memoryview(body)[:n]) == row["sha256"], "unsupported earlier representation")
                phase = "delivery"
                if item not in files:
                    with tempfile.TemporaryFile(dir=tmp) as target:
                        _write(target, item, body)
                        permit()
                        # Drop the writer. The child sees only read-only, unlinked descriptors.
                        files[item] = stack.enter_context(open(f"/proc/self/fd/{target.fileno()}", "rb"))
                del body
                report["staged"] += 1
            report["scratchBytes"] = sum(item.compressed for item in files)
            phase = "readback"
            for item, src in files.items():
                _readback(src, item)
                permit()
                report["direct"] += 1
            phase = "serving"
            if progress:
                progress("before Worker")
            permit()
            observed = _bridge(plan.route, files, permit)
            if progress:
                progress("after Worker")
            permit()
            report.update(served=len(files), worker=observed, status="verified")
    except Blocked as error:
        report.update(status="refused", stage=phase, reason=str(error))
    except history.Incomplete as error:
        report.update(status="refused", stage=phase, reason=error.state)
    except (OSError, RuntimeError, *history.INVALID):
        report.update(status="refused", stage=phase, reason="incomplete evidence")
    return report
