"""Transport a witnessed question review separately from two reusable, pinned inputs."""
import json
from pathlib import Path
import sys

from . import PORTABLE, bundle, digest, document, encode, files, impact, native, paths, scope_exchange, scope_review

SCHEMA = "factory-question-reference/v1"
JOURNAL = "b8048171b0a902c162ee3d07ad2eada91fd11adef9c24b5ab8c44f6badf27f94"
WITNESS = "804cde2308552bf252e29a067b2b07dbc9b64cad77bca14308f5d170131dcdec"
TEST = "bd9cc49b9c66e5a362bd5abe2457d563729ad4d1a8690630f017e1f4ee322d09"


EXAMPLES = {
    "tika": (JOURNAL, WITNESS, TEST, 2),
    "hop": ("45fd5604a1f4fea7d8d1c87871bbe0e5f4ecd01905aea0c44f8ddc8fceab7ef4",
            "4e2dc47f1b282744bfe9e35a2d9e62fab60aaab23328e3cf04aee2261a404ac9",
            "c64a61bb4c92b8c1ae56118470f2c1d5955741d8382f3421ff6051fd01283ec8", 1),
}


def arguments(p):
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("file", type=Path, nargs="?", help="signed source journal or a question review reference")
    source.add_argument("--example", nargs="?", const="tika", choices=tuple(EXAMPLES),
                        help="rebuild a signed review and its separate worker evidence (default Tika)")
    source.add_argument("--follow", action="store_true",
                        help="read signed records on stdin and emit JSON progress until EOF, requires --expect-witness")
    source.add_argument("--reconcile", type=Path, nargs="+", metavar="COPY",
                        help="compare signed copies of one review, requires --expect-witness")
    source.add_argument("--reconcile-series", nargs=2, metavar=("FILE", "SHA256"),
                        help="compare all copies in a pinned series, requires --expect-witness")
    inputs = p.add_mutually_exclusive_group()
    inputs.add_argument("--basis", nargs=2, type=Path, metavar=("HISTORY", "DEPENDENCIES"),
                        help="restore a reference using these two private inputs")
    inputs.add_argument("--basis-page", type=Path,
                        help="use the original private page as both inputs, requires --expect-page")
    inputs.add_argument("--series", nargs=2, metavar=("NUMBER", "SHA256"),
                        help="open this member of a pinned series, with --expect JOURNAL_SHA256 or --resume")
    if not PORTABLE:
        p.add_argument("--save-series", type=Path, help="with --follow save a private cut at each signed record")
        inputs.add_argument("--from-git", action="store_true",
                            help="restore a December reference using local Git and recorded source digests")
    p.add_argument("--save-reference", type=Path, help="save a question review without the two shared inputs")
    p.add_argument("--save-page", type=Path, help="recover the private starting page for a new implementation review")
    p.add_argument("--save-journal", type=Path, help="write the complete private journal from a verified reference or series")
    p.add_argument("--save-basis", nargs=2, type=Path, metavar=("HISTORY", "DEPENDENCIES"),
                   help="save the two private inputs for other reviews of the same history")


def detach(raw):
    """Call only after verification. Preserve even an interrupted prefix and its exact signed order."""
    first, _, tail = raw.partition(b"\n")
    registration = json.loads(first)
    body = registration["body"]
    if body["schema"] != scope_review.FRAME:
        raise ValueError("only a signed question review has a detachable basis")
    page = body["event"]["page"]
    del page["history"], page["inputs"]
    return encode(dict(schema=SCHEMA, registration=registration)) + b"\n" + tail


def _header(raw):
    first, sep, tail = raw.partition(b"\n")
    header = json.loads(first)
    if (not sep or set(header) != {"schema", "registration"} or header["schema"] != SCHEMA
            or encode(header) != first):
        raise ValueError("expected a canonical question review reference")
    registration = header["registration"]
    body = registration["body"]
    page = body["event"]["page"]
    scope_exchange.check_header(page, embedded=False)
    if body["schema"] != scope_review.FRAME:
        raise ValueError("unexpected reference registration")
    return registration, tail


def restore(raw, basis, expected):
    """No authority is attached to a reference. The ordinary verifier must still accept the restored bytes."""
    registration, tail = _header(raw)
    page = registration["body"]["event"]["page"]
    scope = page["scope"]
    # Embed exactly the bytes committed by the reference. Decode each fragment
    # independently to forbid breaking out of its field. Full canonicality, the
    # two inner digests and the signature are checked again by the reader.
    history, _ = files.payload(files.content(basis[0]), scope["historySha256"])
    inputs, _ = files.payload(files.content(basis[1]), scope["evidenceSha256"])
    files.check_history(native.header(history))
    native.header(inputs)
    return _assemble(registration, tail, files.object_bytes(page, history=history, inputs=inputs), expected)


def restore_page(raw, embedded, page_sha, expected):
    """The caller pins the exact page. The signed reader regenerates it from the restored journal."""
    registration, tail = _header(raw)
    event = registration["body"]["event"]
    if event["pageSha256"] != page_sha:
        raise ValueError("reference names a different private page")
    if isinstance(embedded, bytes) and native.library():
        # Only the two detached values can come from the page. Compare
        # every surrounding byte to the canonical reference, including
        # field order, delimiters and the complete selected scope.
        payload = document.recover(embedded)
        (a, b), (c, d) = native.read(payload, "Basis")
        view = memoryview(payload)
        if files.object_bytes(event["page"], history=view[a:b], inputs=view[c:d]) != payload:
            raise ValueError("reference names a different private page")
    else:
        page = json.loads(embedded) if isinstance(embedded, bytes) else embedded
        if (not isinstance(page, dict) or not isinstance(page.get("history"), dict)
                or not isinstance(page.get("inputs"), dict)):
            raise ValueError("expected two embedded objects")
        header = {k: v for k, v in page.items() if k not in ("history", "inputs")}
        if encode(event["page"]) != encode(header):
            raise ValueError("reference names a different private page")
        payload = encode(page)
        if isinstance(embedded, bytes) and document.inert(payload) != embedded:
            raise ValueError("noncanonical embedded JSON")
    # As with separate basis files, the witness reader still verifies
    # the signature, both inner digests, recordings and full page replay.
    return _assemble(registration, tail, payload, expected)


def restore_peer(raw, page, shared, expected):
    """Fill only the two absent fields from a previously verified page."""
    registration, tail = _header(raw)
    event = registration["body"]["event"]
    header = {k: v for k, v in page.items() if k not in ("history", "inputs")}
    if event["pageSha256"] != shared.page_sha or encode(event["page"]) != encode(header):
        raise ValueError("reference names a different private page")
    return _assemble(registration, tail, shared.payload, expected)


def _assemble(registration, tail, page_bytes, expected):
    body = registration["body"]
    event = files.object_bytes(body["event"], page=page_bytes)
    record = files.object_bytes(registration, body=files.object_bytes(body, event=event))
    journal = b"".join((record, b"\n", tail))
    if digest(journal) != expected:
        raise ValueError("restored review differs from the supplied journal digest")
    return journal


def _december(raw):
    """Import only the reader's named cohort. No address or arbitrary revision comes from the reference."""
    scope = _header(raw)[0]["body"]["event"]["page"]["scope"]
    if scope["historySha256"] != impact.HISTORY:
        raise ValueError("supply --basis for a review outside the reference cohort")
    return paths.reference_inputs(scope["evidenceSha256"], recorded=True)


def _example(name):
    return __loader__.get_data(str(Path(__file__).parent / "examples" / name))


def read(args):
    """Resolve any explicitly requested Git inputs before installing the offline replay guard."""
    if getattr(args, "series", None):
        from . import series
        if not args.file or not args.expect:
            raise ValueError("--series needs FILE and --expect JOURNAL_SHA256")
        return series.member(args.file, args.series, args.expect)
    if args.example:
        journal, witness, _, number = EXAMPLES[args.example]
        if (args.attempt not in (None, number) or (args.branch and not args.pick) or args.expect not in (None, journal)
                or args.expect_witness not in (None, witness)):
            raise ValueError(f"the {args.example} example fixes its journal, witness and separate test at attempt {number}")
        args.expect, args.expect_witness, args.attempt = journal, witness, number
        raw = _example(args.example + "-review.ref")
    else:
        raw = args.file.read_bytes()
    if args.example or args.basis or args.basis_page or getattr(args, "from_git", False):
        if not args.expect:
            raise ValueError("pin the complete original journal with --expect")
        bundle.unhex(args.expect)
        if args.basis_page:
            if not args.expect_page:
                raise ValueError("pin the original private page with --expect-page")
            _, embedded = scope_exchange.extract(args.basis_page, args.expect_page)
            return restore_page(raw, embedded, args.expect_page, args.expect)
        if not args.basis and PORTABLE:
            raise ValueError("the standalone example needs --basis HISTORY DEPENDENCIES or --basis-page with --expect-page")
        return restore(raw, args.basis or _december(raw), args.expect)
    if args.save_journal or raw.startswith(b'{"registration":'):
        raise ValueError("restore a reference with --basis, --basis-page, or --from-git in a checkout")
    return raw


def branch(args):
    if args.example:
        return files.unpack(_example(args.example + "-test.loop"), EXAMPLES[args.example][2])
    bundle.unhex(args.branch[1])
    return files.read(*args.branch)


def save(args, raw, review):
    if args.save_basis or args.save_reference or args.save_page:
        if not review.summary.get("scoped"):
            raise ValueError("the reference requires a signed question review")
        page = review.plan["page"]
        if args.save_page:
            study = review.cases[0][1].study
            _, _, original = scope_review.original(study, page, review.plan["pageSha256"])
            files.put(args.save_page, original)
            print("Private starting page · SHA-256", digest(original), file=sys.stderr)
        if args.save_basis:
            for path, key in zip(args.save_basis, ("history", "inputs"), strict=True):
                print(f"Private {key} · SHA-256", files.save(path, page[key]), file=sys.stderr)
        if args.save_reference:
            ref = detach(raw)
            files.put(args.save_reference, ref)
            print(f"Private reference · {len(ref):,} bytes · keep the full journal SHA-256", digest(raw), file=sys.stderr)
    if args.save_journal:
        files.put(args.save_journal, raw)
