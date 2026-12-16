"""Follow a failing worker decision through a fix on eight disposable jobs. No checkout or dispatch needed."""
from pathlib import Path
import sys

from . import audit_runner, digest, encode, files, page, proposal, repair

REVIEW = "a10bb30a49835d8ee68bf84369ab46167419baa17610f73d05d3333eaf785697"
PINS = {
    "partial": "4f00b0e775388763638e9d528e43a55d7c004177643171cb51a3d357777c9499",
    "complete": "d70daea72d68974989bfcf116cf5cae16df4e9b2958698d55375117fba5144bf",
}


def _read(name):
    path = Path(__file__).parent / "examples" / "repair" / (name + ".loop")
    return __loader__.get_data(str(path))


def compare():
    views = {}
    review = proposal.verify(_read("correction"), expected=REVIEW, selected=3, views=views)
    if not review.summary["ok"]:
        raise ValueError("the corrected rule no longer passes the example review")
    collections = []
    for name, pin in PINS.items():
        collection, _ = files.unpack(_read(name), pin)
        if digest(encode(collection)) != pin:
            raise ValueError("example projection differs from its pin")
        audit = audit_runner.audit(collection, review.summary, review.report)
        collections.append(repair.followup(review.report["repair"], review.plan["collection"], audit, local=False))
    return review, views, collections


def render(review, views, first, last):
    return page.render(review.report, review.evidence, proposal=review.summary, views=views,
                       followup=dict(last, previous=first))


def run(args, offline):
    sys.addaudithook(offline)
    review, views, (first, last) = compare()
    print("Eight passing fixture jobs · local signatures and pinned worker collections · replay only")
    print("Repair file SHA-256", REVIEW)
    print("One original test took 1.60 times its estimate. Each draft correctly adds a warning.")
    for a in review.summary["attempts"]:
        print("Attempt", a["number"], "·", proposal.describe_attempt(a))
    for result in (first, last):
        print(f"After {result['summary']['total']} jobs ·", "observed" if result["ok"] else "open")
        repair.describe_followup(result)
    if args.html:
        html = render(review, views, first, last)
        files.put(args.html, html.encode())
        print("Open", args.html.resolve(), "· switch between collections and compare the three attempts")
    return int(first["ok"] or not last["ok"])
