"""Build or independently reproduce four interactive reviews in one offline file."""
from pathlib import Path
import sys

from . import digest, encode, files


def arguments(parser):
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--html", type=Path, help="write the complete tour to a new file")
    target.add_argument("--verify", type=Path, help="compare a received file with all four freshly generated reviews")
    parser.add_argument("--expect", help="require this SHA-256 of the entire file")


def _checked(report, expected):
    if digest(encode(report)) != expected:
        raise ValueError("the example changed since the tour was written")
    return expected


def _stalls():
    from . import window, window_example, window_page

    data, _, _ = window.compare(*window_example.unpack(), allowed=["all"], example=True)
    _checked(data, "2c53d08534f81f0022170fbca45729f47c2ee92a24686e6021716fe4dbbd692d")
    return window_page.render(data)


def _tokens():
    from . import meter, meter_page

    original, cases = meter.load()
    report = meter.compare(original, cases, 252237)
    pin = _checked(report, "d27a470d0ad34af1e61fc3c1bb6d59a71044d56c9a495b3f04f23ddb992457ec")
    return meter_page.render(report, pin, list(meter.variants(original, cases, report)))


def _prompt():
    from . import turns, turn_page

    receipts, proposal = turns.example()
    report = turns.compare(*turns._history(receipts), proposal)
    pin = _checked(report, "75d8595de052c5e16864a7de513c3386d0589fda0462da1c571b663f37ce809e")
    return turn_page.render(report, pin)


def _worker():
    from . import demo

    review, views, (first, last) = demo.compare()
    if first["ok"] or not last["ok"]:
        raise ValueError("expected the second collection to supply the missing step")
    return demo.render(review, views, first, last)


def entries():
    pages = [
        ("window", "4,031 recorded jobs", "Start stall checks earlier",
         "One passing test changes the earliest compatible threshold.",
         "Find the Pulsar step that crossed the proposed limit. Try 2× and save a proposal to check against the original history.",
         "window --example", _stalls),
        ("budget", "4 planner reports", "Raise a token ceiling",
         "The next request needed 2,237 more tokens.",
         "Lower the proposed ceiling by one token. Then try the prompt edit and see why the measured context no longer applies.",
         "model-budget --tokens 252237", _tokens),
        ("turns", "8 signed stand-in turns", "Change one prompt",
         "Two later replies depend on that edit. A third follows an interrupted stream.",
         "Trace each blocked turn to its cause. Local adapter signatures cover the original observations only.",
         "turns --example", _prompt),
        ("worker", "8 disposable jobs", "Review a runner fix",
         "Every job passed. Two time limits were wrong.",
         "Compare the drafts and switch to the eighth job. Inspect the worker receipt that closes the last gap.",
         "demo", _worker),
    ]
    for key, kind, title, lead, description, args, build in pages:
        html = build()
        yield dict(key=key, kind=kind, title=title, lead=lead, description=description,
                   command=f"python3 -I reader.pyz {args} --html {key}.html", sha256=digest(html.encode()), html=html)


def run(args, offline):
    from . import tour_page

    sys.addaudithook(offline)
    pages = list(entries())
    raw = tour_page.render(pages).encode()
    pin = digest(raw)
    if args.expect is not None and args.expect != pin:
        raise ValueError("the regenerated tour differs from the supplied pin")
    if args.verify:
        # Only read bytes. The received file cannot provide code, inputs or its own expected hashes.
        with args.verify.open("rb") as stream:
            if stream.read(len(raw) + 1) != raw:
                raise ValueError("received tour differs from this reader's four reviews")
        print("The received file matches all four regenerated reviews.")
    else:
        files.put(args.html, raw)
        print("Open", args.html.resolve())
    for item in pages:
        print(item["key"], item["sha256"])
    print("Tour SHA-256", pin)
    return 0
