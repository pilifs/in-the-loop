"""End-to-end, invented release through a disposable Git range, private custody and the offline Worker."""
from base64 import b64encode
from dataclasses import asdict, replace
from io import BytesIO
import json
from pathlib import Path
import random
import resource
import sys
import tempfile
from time import monotonic

from factory.services import session_events, session_journal, session_pages as pages, session_release as release
from factory.services import session_release_custody as custody, session_release_git as git
from factory.services import session_release_scale as scale
from factory.services.session_history import digest, encode
from factory.services.session_release_delivery import Delivery
from factory.session_release_fixture import REPO, alias, ref

SID = alias(72)
FIRST = b'{"type":"system","text":"earlier"}\n'
MIB = 1 << 20


def _record(size):
    start, end = b'{"type":"system","text":"', b'"}\n'
    return start + b"x" * (size - len(start) - len(end)) + end


def _bodies(case):
    if case == "encoded":
        # Incompressible JSON text gives more than 16 MiB even after gzip.
        random_source = random.Random(72)
        body = b"".join(b'{"type":"system","text":"' + b64encode(random_source.randbytes(49152)) + b'"}\n'
                        for _ in range(464))
    elif case == "decoded":
        body = _record(MIB) * 17
    elif case in ("aggregate", "byte-limit"):
        body = _record(MIB) * 63
    elif case in ("records", "record-limit"):
        body = _record(48) * (16383 if case == "records" else 16382)
    else:
        body = _record(128)
    helper = _record({"aggregate": MIB, "byte-limit": MIB - len(FIRST)}.get(case, 96))
    return dict(earlier=FIRST, current=FIRST+body, child=helper)


class Example:
    def __init__(self, root, remote, archive, case, *, origin="replacement", generation=1):
        bodies = self.bodies = _bodies(case)
        base = remote.commit()
        remote.seed(base)
        earlier = remote.commit((base,), trailers=[(SID, digest(FIRST))])
        manifest = dict(session_id=SID, log=dict(sha256=digest(bodies["current"])),
                        subagents=[dict(log=dict(sha256=digest(bodies["child"])))])
        head = remote.commit((earlier,), files={f"traces/{SID}/manifest.json": encode(manifest)},
                             trailers=[(SID, digest(bodies["current"]))])
        release.checkpoint(remote, base, head, head)
        revisions = remote.range(base, head)
        prefix = session_journal.Prefix(digest(b"invented"), 0, session_events.replay(REPO, []))
        sid = ref(73)
        rows, approvals, grants, metadata = [], {}, {}, {}
        for name, body in bodies.items():
            archive.whole(name, body)
            obj = scale.representation(SID, body)
            approvals[name] = dict(object=asdict(obj), body=name)
            commits = {"earlier": [earlier], "current": [head], "child": []}[name]
            rows.append(dict(occurrence=name, session=sid, stream=name, generation=1, cutId=digest(name.encode()),
                             origin="traces", kind="helper" if name == "child" else "main", client="codex",
                             current=name == "current", access="ordinary", state="verified", cut=None, commits=commits,
                             visibility="public", sha256=digest(body), bytes=len(body)))
            page = metadata[name] = dict(title="Invented session", note="", policy=1, status="ended",
                                         approval=digest(b"reviewed"), gzipBytes=obj.compressed, brief=None)
            grants[name] = dict(id=SID, receipt="legacy-verified", metadata=digest(encode(page)), sha256=obj.sha256,
                                bytes=obj.size, url="https://terminalvalue.net/" + obj.key)
        doc = dict(repo=REPO, base=base, revision=head, revisions=list(revisions), coverage={r: [] for r in revisions},
                   prefix=prefix.digest(), seq=0, eventHead=prefix.head, occurrences=rows, required=list(approvals),
                   approvals=approvals, aliases={sid: SID}, origin=origin, generation=generation, staging=[], jobs={},
                   workspaces=["a", "b"])
        self.census = encode(doc)
        pin = digest(self.census)
        plan = release.freeze(remote, prefix.export(), self.census, pin)
        self.rights = dict(decision=pin, reviewed=pin, scan=head, tested=head, passed=True, holds=[],
                           eligible=set(approvals), closed=set(), workspaces={"a": set(), "b": set()})
        self.service = release.Release(plan, remote, [], archive, Delivery(origin, generation),
                                       lambda: self.rights, lambda m: bodies[m.name])
        pricing = dict(models={})

        def streams():
            return pages.Streams([], revisions, [{k: v for k, v in row.items() if k != "commits"} for row in rows],
                                 [["earlier", earlier], ["current", head]], [[n, g] for n, g in grants.items()],
                                 [[n, page] for n, page in metadata.items()], [pricing])

        selection = pages.pin(REPO, head, prefix.head, 0, streams())
        path = root / "portable"
        data = {digest(body): body for body in bodies.values()}
        receipt = pages.produce(path, selection, lambda: selection, streams(), lambda sha: BytesIO(data[sha]))
        self.disclosures = 0

        def disclose(session, kind, raw):
            if session != SID:
                return False
            if kind != "session":
                return True
            self.disclosures += 1
            log = json.loads(raw)["manifest"]["log"]
            return (log["bytes"], log["sha256"]) == (len(bodies["current"]), grants["current"]["sha256"])

        self.review = scale.Review(path, receipt, lambda: selection, disclose, grants, metadata, pricing, earlier,
                                    approval_bytes=scale.LIMIT)
        self.item = next(m.item for m in plan.members if m.name == "current")

    def rehearse(self, **options):
        return scale.rehearse(self.service, self.census, self.review, **options)


def exercise(case):
    start = monotonic()
    with tempfile.TemporaryDirectory() as tmp, git.rehearsal() as remote, custody.rehearsal(REPO, []) as archive:
        trial = Example(Path(tmp), remote, archive, case, origin="legacy" if case == "decoded" else "replacement")
        before = remote.refs()
        item = trial.item
        if case == "small":
            # Use a scaled byte budget that would admit the root alone.
            narrow = replace(trial.review, approval_bytes=item.size)
            blocked = scale.rehearse(trial.service, trial.census, narrow)
            assert blocked["stage"] == "whole-session" and not blocked["served"]
            # Compare the same three independently approved small objects through the old bridge.
            old = Delivery(*trial.service.plan.route)
            for member in trial.service.plan.members:
                old.transfer(old.selected, member.item, trial.bodies[member.name], trial.service._permit)
            old.verify([m.item for m in trial.service.plan.members], trial.service._permit)
            assert len(old.served) == 3
            # Revoke at the child's first exposure fence, after its successful direct read.
            checks = 0
            def current():
                nonlocal checks
                checks += 1
                return dict(trial.rights, closed={item.key}) if checks >= 3 else trial.rights

            def during(phase):
                if phase == "before Worker":
                    trial.service.current = current

            late = trial.rehearse(progress=during)
            assert checks == 3 and late["direct"] == 3 and late["stage"] == "serving" and not late["served"]
            trial.service.current = lambda: trial.rights
            trial.disclosures = 0
        result = trial.rehearse()
        if case in ("aggregate", "records"):
            reason = "whole-session " + ("byte" if case == "aggregate" else "record") + " budget exceeded"
            assert result["coverage"] and result["reason"] == reason and not result["staged"]
            assert not trial.disclosures
        else:
            assert result["status"] == "verified" and result["direct"] == result["served"] == 3, result
            assert trial.disclosures == result["historicalLinks"] == 1
            if case == "encoded":
                assert item.compressed > 16*MIB and result["worker"]["transferred"] > 64*MIB
            if case == "decoded":
                assert item.size > 16*MIB > item.compressed
            if case == "byte-limit":
                assert item.size + len(trial.bodies["child"]) == scale.LIMIT
            if case == "record-limit":
                assert sum(trial.bodies[n].count(b"\n") for n in ("current", "child")) == pages.index.APPROVAL_LINES
        assert before == remote.refs() and not trial.service.delivery.effects
        print(json.dumps(dict(case=case, result=result, encoded=item.compressed, decoded=item.size,
                              approvalBytes=item.size + len(trial.bodies["child"]),
                              approvalLines=sum(trial.bodies[n].count(b"\n") for n in ("current", "child")),
                              portableBytes=trial.review.receipt.size, peakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                              seconds=round(monotonic()-start, 3)), sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("small", "encoded", "decoded", "aggregate", "records",
                                                "byte-limit", "record-limit"):
        raise SystemExit("choose small, encoded, decoded, byte-limit, aggregate, record-limit or records")
    exercise(sys.argv[1])
