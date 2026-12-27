"""Check whether four Jury yeses also hold across the Access readings of the same rewrite."""
import argparse
from pathlib import Path
from random import Random

import access_review
import jury_card
import replay
from itl_inference import encode, pin, require
from workshop import private

HERE = Path(__file__).resolve().parent
PINS = {
    "roundtable-study/scores.csv": "ad54ac33a39a9b33ff00f489e7174ebed23b05ecb492a4123a2e1119dacd8f3f",
    "jury-study/votes.csv": "deb72083687e0d64885eca3386314b7c59c16e4bc2a3dba312c408237e31c469",
    "access-study/ratings.csv": "95168211d0485541f5e85ecea089d274097669c092d5f17b72873310d1526e4a",
}
# Advance for changes of meaning even if every current result stays the same.
COMPARISON_RULE = "jury-access-v1"
SEED = 594782
EXCLUDED = ("Haiku.bundled", "Luna.bundled")
JURY = [(model, arm) for model in jury_card.MODELS for arm in ("real", "duplicate")]


def readings(raw, cases, columns):
    """Index the verified table by pitch and original rewrite. Keep its own line numbers."""
    by_id = {case["id"]: case for case in cases}
    lines = raw.decode("ascii").splitlines()
    result = {}
    for line, row in enumerate(lines[1:], 2):
        pitch = int(row.split(",", 1)[0])
        case = by_id[f"pitch-{pitch:03}"]
        rewrite = case["arms"]["real"]["id"]
        votes = {}
        for model, arm in columns:
            vote = case["votes"][model][arm]
            votes[f"{model}.{arm}"] = vote["verdict"]
        result[pitch, rewrite] = dict(line=line, row=row, votes=votes)
    return result


def result(access, excluded=()):
    """Keep the original verdicts. A remaining no takes priority over a gap."""
    if access is None:
        return "outside"
    votes = [v for name, v in access["votes"].items() if name not in excluded]
    require(len(votes) == 10 - len(excluded), "incomplete Access readings")
    if "N" in votes:
        return "no"
    return "open" if "?" in votes else "yes"


def compare(jury, access):
    """Only a complete sample can establish that a pitch was outside it."""
    expected = set(Random(SEED).sample(range(1, 951), 380))
    require({n for n, _ in jury} == set(range(1, 951)), "incomplete Jury roster")
    require({n for n, _ in access} == expected and access.keys() <= jury.keys(),
            "Access sample or rewrite differs")
    pitches = []
    for (pitch, rewrite), first in jury.items():
        if any(v != "Y" for v in first["votes"].values()):
            continue
        extra = access.get((pitch, rewrite))
        pitches.append(dict(pitch=pitch, group=result(extra), restricted=result(extra, EXCLUDED),
                            jury=first, access=extra))
    return pitches


def load(directory):
    scores, votes, ratings = (replay.checked(directory / name, digest) for name, digest in PINS.items())
    # Each decoder checks the header's reference against these same parent bytes.
    _, jury = jury_card.decode_rows(votes, scores)
    _, access = access_review.decode_rows(ratings, scores)
    require(access["seed"] == SEED, "unexpected Access seed")
    first = readings(votes, jury["cases"], JURY)
    extra = readings(ratings, access["cases"], access_review.COLUMNS)
    return dict(pitches=compare(first, extra), pins=PINS, seed=SEED, excluded=EXCLUDED,
                jury=votes.decode("ascii").splitlines()[0], access=ratings.decode("ascii").splitlines()[0])


def page(data):
    # Bind the three pins, scope definitions and per-pitch decisions, independently
    # of filenames, presentation and the order of keys in the page payload.
    edition = pin(encode([COMPARISON_RULE, data]))
    return replay.viewer(dict(data, edition=edition, rule=COMPARISON_RULE),
                         template="jury_access.html", marker="__COMPARISON__")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browse", type=Path, required=True, metavar="FILE",
                        help="write a new self-contained HTML file outside the checkout")
    args = parser.parse_args()
    try:
        data = load(HERE)
        private(args.browse, page(data).encode("utf-8"))
    except (OSError, ValueError) as exc:
        parser.error(f"Comparison withheld ({exc}). You can still use the Jury exercise in jury.md.")
    print(f"Open {args.browse.resolve().as_uri()} in your browser.")


if __name__ == "__main__":
    main()
