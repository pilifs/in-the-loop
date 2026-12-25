"""Qualify a private prepared case without giving it a canonical publication or a new workspace parent."""

from contextlib import contextmanager
import json
from pathlib import Path
import tempfile

from factory.landing.commit_writer import LINE, PREFIX, WriterError, full_sha, key, path_scope
import project_pr
from factory.base.places import scratch, watcher_root
import review_preparation as preparation
import run_common
import writer_reviews
from factory.landing import writer_workspace

from project_evidence import load
import immutable
import result_inputs


def owner(authority, revision):
    """A prepared commit names a phase generation, or the unscoped producer who prepared it."""
    prefix = PREFIX + "candidates/" + full_sha(revision) + "/"
    aliases = authority.call("for-each-ref", "--format=%(objectname)", prefix).decode().split()
    rows = [authority.read(oid)[0] for oid in aliases]
    if not rows and (authority.directory / "events.sqlite").is_file():
        # Admitted producers can lose their aliases to retention. Their immutable registration stays.
        from factory.landing.writer_ledger import Ledger
        with Ledger(authority.directory / "events.sqlite", readonly=True) as ledger:
            rows = [json.loads(r[0]) for r in ledger.db.execute(
                "SELECT payload FROM events WHERE kind='SubmissionRecorded' AND json_extract(payload,'$.candidate')=?",
                (revision,))]
    claims = {}
    for row in rows:
        if row.get("kind") != "SubmissionRecorded" or row["candidate"] != revision:
            raise WriterError("invalid prepared revision record")
        claim = row.get("phase") or {"producer": row.get("producer")}
        if not row.get("phase") and not row.get("producer"):
            raise WriterError("no producer on the prepared revision")
        claims[key(claim)] = claim
    if len(claims) != 1:
        raise WriterError("stage needs a single prepared revision owner")
    return next(iter(claims.values()))


def current(authority):
    root = authority.root
    if watcher_root(root).resolve() == root.resolve():
        raise WriterError("stage in the private workspace that prepared this case")
    parents = run_common.working_parents(root)
    if len(parents) != 1 or authority.ancestor(parents[0], authority.ref(LINE)):
        raise WriterError("stage needs a single private prepared commit")
    claim = owner(authority, parents[0])
    phase = writer_workspace.private_phase(root)
    if phase != (None if "producer" in claim else claim):
        raise WriterError("the active workspace no longer owns this preparation")
    return parents[0], key(claim)


@contextmanager
def candidate(authority, prepared, collected, case, *, inputs=None):
    """Rebuild from two immutable roots. Never read the checkout's mutable case or result files."""
    with scratch("stage-review-") as tmp:
        source, frozen, output = (Path(tmp) / part for part in ("source", "input", "output"))
        pair = json.loads(authority.call("cat-file", "blob", f"{prepared}:{case}/comparison.json"))
        if project_pr.folder(pair) != case:
            raise WriterError("staged comparison differs from its registered case")
        jobs = writer_reviews.collect_inputs(authority, prepared, pair, {}, source, collected_at=collected)
        preparation.freeze(source, pair, jobs, frozen)
        for job, record in load(frozen / "input.json")["receipts"].items():
            # An overlapping path in the producer's tree cannot supply even an identical job ID.
            if immutable.digest(result_inputs.receipt(authority, collected, job)[1]) != record["receipt"]:
                raise WriterError("staged collector differs from the canonical receipt for " + job)
        review, manifest = preparation.prepare(frozen, output, repository=authority.root)
        members = output / case
        for name, digest in manifest["files"].items():
            if preparation.sha(members / name) != digest:
                raise WriterError("a staged review member changed before visibility")
        if inputs is not None:
            inputs.update(snapshot=load(frozen / "input.json"), manifest=manifest)
        yield members, review, manifest


def selection(authority, prepared, collected, identity, case, members, review):
    """Application-only attempts always point directly to the original kernel run."""
    if review.get("evidenceKind") != "lean-kernel/v1" or not review.get("model"):
        return None
    import project_lean
    checked = project_lean.reopen(members.parents[len(case.parts)-1], members)
    latest = checked["attempts"][-1]
    if ("reusedModel" in latest or checked["control"]["status"] != "false proposition rejected"
            or not checked["metrics"]["checked"]):
        return None
    source = full_sha(latest["source"])
    if not authority.ancestor(source, prepared) or key(owner(authority, source)) != identity:
        raise WriterError("the kernel job was not prepared on this producer line")
    return {"case": str(case), "job": latest["job"], "reviewSha256": preparation.sha(members / "review.json"),
            "collectorSha256": latest["collectorSha256"], "modelReceiptSha256": checked["model"]["sha256"],
            "stage": {"prepared": prepared, "canonicalCommit": collected, "sourceCommit": source, "owner": identity}}


def copy_members(source, target):
    for name, digest in preparation.files(source).items():
        path = source / name
        data = path.read_bytes()
        if immutable.digest(data) != digest:
            raise WriterError("staged review bytes changed")
        result_inputs.install(target, name, data)


def stage(root, pair):
    authority = writer_workspace.configured(root)
    if not authority:
        raise WriterError("staging needs an active local writer")
    mode, tip = authority.mode(), authority.ref(LINE)
    prepared, identity = current(authority)
    case = project_pr.folder(pair)
    with candidate(authority, prepared, tip, case) as (members, review, manifest):
        pin = selection(authority, prepared, tip, identity, case, members, review)
        # The same inputs at a later tip reopen the earlier private receipt after a lost reply.
        address = key([prepared, identity, str(case), manifest, writer_reviews.HANDLER])
        relative = Path("verification/.state/staged-reviews") / address
        home = result_inputs.destination(root, relative)
        home.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        receipt = {"state": review["state"], "report": str(relative / case / "review.md"),
                   "metrics": review["metrics"], "prepared": prepared, "canonicalCommit": tip,
                   "manifest": manifest, **({"reuseModel": pin} if pin else {})}
        with tempfile.TemporaryDirectory(dir=home.parent) as tmp:
            bundle = Path(tmp) / "bundle"
            copy_members(members, bundle / case)
            immutable.publish(bundle / "receipt.json", immutable.encoded(receipt))
            with authority.lock():
                if (mode["mode"] != "active" or authority.mode() != mode or authority.ref(LINE) != tip
                        or current(authority) != (prepared, identity)):
                    raise WriterError("writer line, generation or private ownership changed during staging")
                if home.exists():
                    old = load(home / "receipt.json")
                    original = old["canonicalCommit"]
                    current_line = authority.replacements().get(original, original)
                    result_inputs.canonical(authority, current_line)
                    for job, record in manifest["receipts"].items():
                        if immutable.digest(result_inputs.receipt(authority, current_line, job)[1]) != record["receipt"]:
                            raise WriterError("private stage has lost its original canonical collector")
                    receipt["canonicalCommit"] = original
                    if pin:
                        pin["stage"]["canonicalCommit"] = original
                    if old != receipt or preparation.files(home / case) != preparation.files(bundle / case):
                        raise WriterError("stored private review differs from its verified inputs")
                else:
                    bundle.rename(home)
        import finding_confirmation
        return {**receipt, **finding_confirmation.handoff(review, case)}


def requalify(authority, consumer, prior, *, work=None):
    """Reopen the pinned proof for export or canonical publication without trusting the private cache."""
    stage_pin = prior["stage"]
    prepared, line = full_sha(stage_pin["prepared"]), full_sha(stage_pin["canonicalCommit"])
    current_line = authority.replacements().get(line, line)
    result_inputs.canonical(authority, current_line)
    if not authority.ancestor(prepared, full_sha(consumer)):
        raise WriterError("staged model belongs to a different producer line")
    with authority.lock():
        if key(owner(authority, prepared)) != stage_pin["owner"] or key(owner(authority, consumer)) != stage_pin["owner"]:
            raise WriterError("staged model belongs to a different producer generation")
    case = Path(path_scope([prior["case"]])[0])
    if not case.is_relative_to(project_pr.PROJECTS):
        raise WriterError("invalid staged project path")
    plan = json.loads(authority.call("cat-file", "blob", f"{prepared}:{case}/plan.json"))
    route = plan.get("route", {})
    if route.get("kind") != "lean-kernel" or route["lean"].get("reuseModel"):
        raise WriterError("pin the original staged Lean kernel attempt")
    with candidate(authority, prepared, current_line, case) as (members, review, _):
        verified = selection(authority, prepared, current_line, stage_pin["owner"], case, members, review)
        if verified:
            verified["stage"]["canonicalCommit"] = line
        if not verified or verified != prior:
            raise WriterError("staged model differs from its canonical collector or kernel receipt")
        if work is not None:
            target = result_inputs.destination(work, Path("verification/.state/staged-reviews") / prior["reviewSha256"] / case)
            copy_members(members, target)
        return review, (members / review["model"]["path"]).read_bytes()


def export(authority, source, pin, work):
    prior = pin["review"]
    if (prior["job"], prior["collectorSha256"], prior["stage"]["canonicalCommit"]) != (
            pin["job"], pin["receiptSha256"], pin["canonicalCommit"]):
        raise WriterError("staged review does not match the requested collector")
    requalify(authority, source, prior, work=work)
