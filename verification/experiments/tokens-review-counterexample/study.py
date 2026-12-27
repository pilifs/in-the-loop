"""Rebuild the two evidence cutoffs for the print card review."""
import csv
import itertools
import sys

from press import CARDS, press


def trace(card, switches):
    """Follow the artwork in coordinates, independently of the compiled card."""
    start, operations, _ = CARDS[card]
    row, col = divmod(start, 2)
    for bit, op in zip(switches, operations, strict=True):
        if bit == "1":
            row, col = {
                "R": (col, 1 - row),
                "L": (1 - col, row),
                "H": (row, 1 - col),
                "V": (1 - row, col),
                "T": (col, row),
                "S": (1 - col, 1 - row),
            }[op]
    return 1, 2 * row + col


def visible(card, switches, arm, reading):
    """Which measurements were in the submitted checks?"""
    if card in "BH" or switches.count("1") <= 1:
        return reading
    if switches == "111":
        return None
    if card in "AGD" and switches == "110":
        return reading if arm == "reference" else None
    if card in "CFE" and switches == "101":
        return reading if arm == "candidate" else None
    return reading[0], None


def export(cutoff):
    rows = csv.writer(sys.stdout, lineterminator="\n")
    rows.writerow(("card", "switches", "arm", "dots", "corner"))
    for card in CARDS:
        for bits in itertools.product("01", repeat=3):
            switches = "".join(bits)
            for arm, observe in (("reference", trace), ("candidate", press)):
                reading = observe(card, switches)
                if cutoff == "first":
                    reading = visible(card, switches, arm, reading)
                if reading is not None:
                    rows.writerow((card, switches, arm, *reading))


if __name__ == "__main__":
    if sys.argv[1:] not in (["first"], ["second"]):
        raise SystemExit("Choose first or second.")
    export(sys.argv[1])
