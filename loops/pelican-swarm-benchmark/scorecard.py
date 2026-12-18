"""A text-free view of the roundtable. No prompts, replies, costs, timestamps or client IDs."""
import argparse
from pathlib import Path
import re

import replay
import roundtable as table
from itl_inference import Ledger, encode, pin, require
from providers import HAIKU, LUNA, TERRA, HYDROGEN
from workshop import private

HEADER = "pitch,spread,author,peer,supervisor,real,repeat,neutral,absent,same_input,same_output"
ARTISTS = {HAIKU[1]: "Haiku", LUNA[1]: "Luna"}
JUDGES = {TERRA[1]: "Terra", HYDROGEN[1]: "Hydrogen"}
LABELS = {"K": "KEEP", "E": "EDIT", "O": "OTHER", "?": "unclear"}


def extract(cases):
    """Allow only fixed categories and bounded numbers. Renumber identical blind texts per pitch."""
    rows = [HEADER]
    for n, c in enumerate(cases, 1):
        row = [n, c["spread"], ARTISTS[c["author"]], ARTISTS[c["reader"]], JUDGES[c["judge"]]]
        seen = {}
        for arm in table.ARMS:
            a = c["arms"][arm]
            body = table.body(a["choice"])
            group = seen.setdefault(body, len(seen)+1)
            label = next(k for k,v in LABELS.items() if v == a["label"])
            second = c["second"]["ratings"][a["position"]-1] if c["second"] else "-"
            shared = a["shared"] if a["repeats"] is not None else "?"
            row.append(f'{label}{a["verdict"]}{second}{a["position"]}{group}.{shared}')
        row.extend([int(c["same_input"]), int(c["same_output"])])
        rows.append(",".join(map(str, row)))
    raw = ("\n".join(rows) + "\n").encode("ascii")
    decode_rows(raw)
    return raw


def decode_rows(raw):
    """One row per pitch. All four arms remain addressable, including uncertain assessments."""
    lines = raw.decode("ascii").splitlines()
    require(lines and lines[0] == HEADER and len(lines) > 1, "expected a scorecard")
    h = Ledger()
    cases = []
    digest = pin(raw)
    for n, line in enumerate(lines[1:], 1):
        seq, page, author, reader, judge, *codes, same_input, same_output = line.split(",")
        require(seq == str(n) and page in map(str, range(1, 13)) and author in ARTISTS.values() and
                reader in ARTISTS.values() and judge in JUDGES.values() and len(codes) == 4 and
                {same_input,same_output} <= {"1","0"}, "invalid scorecard fields")
        case = f"pitch-{n:03}"
        arms, marks, groups = {}, {}, set()
        common = dict(author=author, reader=reader, judge=judge, spread=int(page))
        source = f"scorecard:{n+1}#{digest}"
        h.add(case, "sample", source, facts=dict(**common, same_input=same_input == "1",
                                               same_output=same_output == "1"))
        for arm, code in zip(table.ARMS, codes):
            match = re.fullmatch(r"([KEO?])([YN?])([YN?-])([1-4])([1-4])\.(\?|0|[1-9][0-9]{0,8})", code)
            require(match, "invalid arm")
            label, score, second, order, group, count = match.groups()
            require(int(group) <= len(groups)+1, "noncanonical text group")
            groups.add(group)
            marks[int(order)] = second
            key = case + "-" + arm
            values = dict(label=LABELS[label], verdict=score, second=second, position=int(order),
                          body_group=int(group), shared=None if count == "?" else int(count),
                          repeats=None if count == "?" else int(count) > 0)
            arms[arm] = dict(id=key, **values)
            gaps = dict(text="private", request="client input withheld")
            facts = dict(**common, case=case, arm=arm)
            for k,v in values.items():
                if v in ("?", "-", "unclear", None):
                    gaps[k] = "not selected" if v == "-" else "unresolved"
                else:
                    facts[k] = v
            h.add("reading/" + key, "reading", source, links=[("references", case, "scorecard row")],
                  facts=facts, gaps=gaps)
        require(len(marks) == 4 and list(marks.values()).count("-") in (0, 4), "incomplete blind order")
        second = None if marks[1] == "-" else dict(
            judge="Other supervisor", ratings="".join(marks[k] for k in range(1, 5)))
        cases.append(dict(id=case, **common, arms=arms, second=second, same_input=same_input == "1",
                          same_output=same_output == "1", source=source))
    return h, dict(cases=cases, revision=h.revision, scores=True)


def comparisons(h):
    return {metric: {arm: h.watch_pairs(kind="reading", by=["case"], arm="arm", left="real",
                                        right=arm, measure=metric).summary()["cases"]
                     for arm in table.ARMS[1:]} for metric in ("label","repeats","verdict")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--browse", type=Path)
    args = parser.parse_args()
    raw = args.scores.read_bytes()
    if pin(raw) != args.pin:
        parser.error("scorecard pin mismatch")
    h, data = decode_rows(raw)
    if args.history:
        private(args.history, h.export())
    if args.browse:
        private(args.browse, replay.viewer(data, template="desk.html", marker="__DESK_DATA__").encode())
    print(encode(dict(revision=h.revision, comparisons=comparisons(h))).decode())


if __name__ == "__main__":
    main()
