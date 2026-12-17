"""A signed timing review. Source evidence can be opened one occurrence at a time."""
import json
import re
import secrets

from . import digest, encode, files, projection

PACKAGE = "factory-review-package/v1"
TIMINGS = "factory-review-timings/v1"
PRIVATE = "factory-review-private/v1"
OPENING = "factory-review-opening/v1"


def read(path):
    raw = path.read_bytes()
    doc = json.loads(raw)
    if encode(doc) + b"\n" != raw:
        raise ValueError("expected canonical review data")
    return doc


def _check(actual, expected, label):
    if encode(actual) != encode(expected):
        raise ValueError(f"{label} differs from committed evidence")


def unhex(value, length=64):
    if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
        raise ValueError("invalid review digest or key")
    return bytes.fromhex(value)


# Older byte-pinned readers still refer to this spelling.
_hex = unhex


def verify_publisher(body, signature, expected):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    key = unhex(body["publisher"])
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(unhex(signature, 128), encode(body))
    except InvalidSignature:
        raise ValueError("invalid publisher signature") from None
    if expected is not None and digest(key) != expected:
        raise ValueError("publisher differs from supplied fingerprint")
    return digest(key)


def authenticate(package, expected=None):
    if set(package) != {"body", "signature", "history"}:
        raise ValueError("unexpected package fields")
    body = package["body"]
    if body["schema"] != PACKAGE or set(body) != {"schema", "publisher", "review", "originalReceiptSha256"}:
        raise ValueError("unsupported package manifest")
    unhex(body["originalReceiptSha256"])
    publisher = verify_publisher(body, package["signature"], expected)
    if digest(encode(package["history"])) != body["review"]["historySha256"]:
        raise ValueError("timing history differs from signed digest")
    return publisher


def _commit(sha, index, nonce, fact, notification):
    unhex(nonce)
    return digest(encode([OPENING, sha, index, nonce, fact, notification]))


def notification(item):
    counts = {k: item[k] for k in ("otherAttention", "conflicts")}
    if any(type(n) is not int or n < 0 for n in counts.values()):
        raise ValueError("invalid inbox evidence")
    return counts


def _inbox(facts, ids):
    return {ids[key]: notification(item) for key, item in facts.items()}


def _promotion(record, ids):
    if record is None:
        return None
    if record["defaultRun"] not in ("unknown", "passed", "skipped"):
        raise ValueError("invalid promotion test status")
    for k in ("tagObject", "tree", "commit"):
        unhex(record[k], 40)
    if record["decidedAt"] is not None and not re.fullmatch(r"[0-9T:.+Z-]{10,40}", record["decidedAt"]):
        raise ValueError("invalid promotion date")
    matched = sorted({ids[key] for key in record["matches"]})
    queue = sorted({ids[key] for key in record["queueMatches"]})
    if not set(queue) <= set(matched):
        raise ValueError("queue match outside promoted jobs")
    return dict(commit=record["commit"], tagObject=record["tagObject"], tree=record["tree"],
                decidedAt=record["decidedAt"], defaultRun=record["defaultRun"], matches=matched, queueMatches=queue)


def _project(history, sha, commitments, inbox, promotion):
    jobs = [projection.project(row, i, c)
            for i, (row, c) in enumerate(zip(history["jobs"], commitments, strict=True), 1)]
    ids = {r["id"]: p["id"] for r, p in zip(history["jobs"], jobs)}
    if type(history["sourceGaps"]) is not int or history["sourceGaps"] < 0:
        raise ValueError("invalid gap count")
    unhex(history["revision"], 40)
    unhex(sha)
    return dict(schema=TIMINGS, revision=history["revision"], sourceGaps=history["sourceGaps"],
                originalSha256=sha, jobs=jobs, inbox=_inbox(inbox, ids), promotion=_promotion(promotion, ids)), ids


def _replay(history, sha, report, translate):
    parent = None
    if report.get("fork"):
        parent = files.review(history, sha, translate(report["fork"]["policy"]))
    return files.review(history, sha, translate(report["policy"]), parent)


def seal(history, report, inbox, promotion=None):
    package, private, _ = seal_receipt(history, files.receipt(report), inbox, promotion)
    return package, private


def seal_indexed(history, report, inbox, promotion=None):
    """Also sign the sparse index before discarding this import's key."""
    return seal_receipt(history, files.receipt(report), inbox, promotion, indexed=True)


def seal_receipt(history, receipt, inbox, promotion=None, *, indexed=False):
    """Reproduce the source before making any private openings or signing a projection."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    sha = digest(encode(history))
    report = files.reproduce(receipt, history, sha)
    nonces = [secrets.token_hex(32) for _ in history["jobs"]]
    commitments = [_commit(sha, i, nonce, fact, inbox.get(fact["id"]))
                   for i, (nonce, fact) in enumerate(zip(nonces, history["jobs"]), 1)]
    projected, ids = _project(history, sha, commitments, inbox, promotion)
    shared = _replay(projected, digest(encode(projected)), report, lambda p: projection.remap(p, ids))
    check_decisions(report, shared)
    body = dict(schema=PACKAGE, review=files.receipt(shared), originalReceiptSha256=digest(encode(receipt)))
    key = Ed25519PrivateKey.generate()
    body["publisher"] = key.public_key().public_bytes_raw().hex()
    signature = key.sign(encode(body)).hex()
    package = dict(body=body, signature=signature, history=projected)
    private = dict(schema=PRIVATE, manifestSha256=digest(encode(body)), nonces=nonces, inbox=inbox)
    index = None
    if indexed:
        from . import selection
        header = selection.header(package, shared, selection.Index(shared).root)
        index = dict(body=header, signature=key.sign(encode(header)).hex())
    return package, private, index


def check_decisions(original, shared, *, numbered=True):
    """Compare typed decisions in order. A scoped patch retains the original job IDs."""
    def decision(row):
        return encode([row["before"], row["after"], row["open"], row["outcome"],
                       row["steps"], row["checkedJournals"], bool(row["violations"])])

    for i, (a, b) in enumerate(zip(original["rows"], shared["rows"], strict=True), 1):
        expected = projection.alias(i) if numbered else a["id"]
        if b["id"] != expected or decision(a) != decision(b):
            raise ValueError(f"projection changed a time decision at position {i}")


def disclose(package, private, history, job):
    authenticate(package)
    binding = digest(encode(package["body"]))
    if private["schema"] != PRIVATE or private["manifestSha256"] != binding:
        raise ValueError("private openings belong to another package")
    _check(digest(encode(history)), package["history"]["originalSha256"], "original history")
    for i, fact in enumerate(history["jobs"], 1):
        if projection.alias(i) == job:
            opening = dict(schema=OPENING, manifestSha256=binding, index=i, fact=fact,
                           nonce=private["nonces"][i-1], notification=private["inbox"].get(fact["id"]))
            _open(package, opening)
            return opening
    raise ValueError("choose a numbered job from the package")


def check_opening(item, manifest, original, projected, counts):
    """Check one source opening against an already authenticated projection."""
    if set(item) != {"schema", "manifestSha256", "index", "nonce", "fact", "notification"} or (
            item["schema"] != OPENING or item["manifestSha256"] != manifest):
        raise ValueError("opening belongs to another package")
    index, fact, notice = item["index"], item["fact"], item["notification"]
    key = projection.alias(index)
    commitment = _commit(original, index, item["nonce"], fact, notice)
    _check(projection.project(fact, index, commitment), projected, "opening")
    _check(notification(notice) if notice is not None else None, counts, "notification")
    return key, dict(fact=fact, notification=notice)


def _open(package, item):
    history = package["history"]
    index = item["index"]
    key = projection.alias(index)
    if index > len(history["jobs"]):
        raise ValueError("opening outside the signed range")
    return check_opening(item, digest(encode(package["body"])), history["originalSha256"],
                         history["jobs"][index-1], history["inbox"].get(key))


def inspect(package, openings=(), publisher=None):
    fingerprint = authenticate(package, publisher)
    history = package["history"]
    commitments = [r["commitment"] for r in history["jobs"]]
    projected, _ = _project(history, history["originalSha256"], commitments, history["inbox"], history["promotion"])
    _check(history, projected, "projected fields or positions")
    body = package["body"]
    report = files.reproduce(body["review"], history, body["review"]["historySha256"])
    disclosed = {}
    for item in openings:
        key, record = _open(package, item)
        if key in disclosed:
            raise ValueError("repeated opening")
        disclosed[key] = record
    evidence = dict(publisher=fingerprint, pinned=publisher is not None, manifestSha256=digest(encode(body)),
                    originalSha256=history["originalSha256"], opened=disclosed, promotion=history["promotion"],
                    sourceChecked=False, signedReportSha256=body["review"]["reportSha256"])
    return report, evidence


def reconcile(package, evidence, report, original, inbox, promotion):
    """Rebuild from the original pin and translate a peer's fork to the original job IDs."""
    history = package["history"]
    sha = digest(encode(original))
    _check(sha, history["originalSha256"], "Git history")
    projected, ids = _project(original, sha, [r["commitment"] for r in history["jobs"]], inbox, promotion)
    _check(history, projected, "Git projection")
    names = {v: k for k, v in ids.items()}
    for key, record in evidence["opened"].items():
        row = original["jobs"][int(key[4:])-1]
        _check(record, dict(fact=row, notification=inbox.get(row["id"])), "Git opening")

    def restore(policy):
        return dict(policy, keepJobs=sorted(names[k] for k in policy["keepJobs"]))

    signed = package["body"]["review"]
    base = _replay(original, sha, signed, restore)
    _check(digest(encode(files.receipt(base))), package["body"]["originalReceiptSha256"], "original receipt")
    saved = files.receipt(report)
    if encode(saved) == encode(signed):
        translated = base
    else:
        # A direct caller can supply a child without going through the CLI.
        # Check the complete numbered comparison, including its parent and inbox.
        checked = files.reproduce(saved, history, signed["historySha256"])
        translated = _replay(original, sha, checked, restore)
    check_decisions(translated, report)
    evidence["sourceChecked"] = True
    return translated
