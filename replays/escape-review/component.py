"""Reconcile a public report against explicit observations of the checkout."""
from factory.briefs import regression_record

WATCH = [regression_record]


def history():
    # A later checkout cannot reconstruct which proofs and revisions the reader could resolve.
    return iter(())


def answer(given):
    item = regression_record.follow_up(**given)
    return {key: item[key] for key in ("needs", "unproved", "landedAtDetection")}
