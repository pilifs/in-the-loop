"""Compare fresh readers against a pinned roundtable scorecard. No client calls or private text."""
import argparse
from pathlib import Path

import replay
import scorecard
from itl_inference import encode, pin, require
from workshop import private

MODELS = ("Haiku", "Luna")
ARMS = ("real", "repeat", "neutral", "absent", "duplicate")
COLUMNS = [(model, arm) for model in MODELS for arm in ARMS]
PANEL = ("arm", "trigger", "verdict", "rounds")
MARKS = ("Y", "N", "?")


def verdict(action, condition):
    """A rejection on either question suffices. X indicates no applicable condition."""
    require(action in MARKS and condition in (*MARKS, "X"), "invalid vote")
    if "N" in (action, condition):
        return "N"
    return "Y" if action == "Y" and condition in ("Y", "X") else "?"


def _header(scores):
    return ",".join([f"pitch@{pin(scores)}", *(f"{m}.{a}" for m, a in COLUMNS), *PANEL])


def _trigger(votes, arm):
    marks = {votes[m][arm]["verdict"] for m in MODELS}
    if "?" in marks:
        return "uncertain"
    return "split" if len(marks) == 2 else "control"


def extract(cases):
    """Rebuild the original pin from the checked cases. Only bounded categories leave the desk."""
    rows = [_header(scorecard.extract(cases))]
    for n, case in enumerate(cases, 1):
        votes, panel = case["votes"], case["panel"]
        fields = [str(n)]
        for model, arm in COLUMNS:
            vote = votes[model][arm]
            action, condition = vote["action"], vote["condition"]
            require(vote["verdict"] == verdict(action, condition), "vote differs from recorded marks")
            fields.append(action + condition)
        if panel is None:
            fields.extend(["-"] * 4)
        else:
            arm = panel["arm"]
            require(arm in ARMS and panel["trigger"] == _trigger(votes, arm) and
                    panel["verdict"] in MARKS and type(panel["rounds"]) is int and
                    0 <= panel["rounds"] <= 2, "invalid panel")
            fields.extend(str(panel[k]) for k in PANEL)
        rows.append(",".join(fields))
    return ("\n".join(rows) + "\n").encode("ascii")


def _add(h, key, kind, case, source, links, values):
    facts = {k: case[k] for k in ("author", "reader", "judge", "spread")}
    facts["case"] = case["id"]
    gaps = dict(text="private", request="client input withheld")
    for k, v in values.items():
        if v in ("?", "-"):
            gaps[k] = "unresolved" if v == "?" else "not selected"
        else:
            facts[k] = v
    return h.add(key, kind, source, facts=facts, gaps=gaps, links=links)


def decode_rows(raw, scores):
    """Keep the earlier inventory intact, then append all votes followed by panel decisions."""
    lines = raw.decode("ascii").split("\n")
    require(lines[0] == _header(scores), "wrong jury columns or roundtable pin")
    h, data = scorecard.decode_rows(scores)
    cases = data["cases"]
    require(lines[-1] == "" and len(lines) == len(cases) + 2, "jury coverage differs from scorecard")
    data.update(scores_revision=h.revision, jury_sha256=pin(raw))
    panels = []
    for n, case in enumerate(cases, 1):
        fields = lines[n].split(",")
        require(len(fields) == 1 + len(COLUMNS) + len(PANEL) and fields[0] == str(n), "invalid jury row")
        source = f'jury:{n+1}#{data["jury_sha256"]}'
        votes = case["votes"] = {m: {} for m in MODELS}
        for (model, arm), code in zip(COLUMNS, fields[1:]):
            require(len(code) == 2, "expected two marks per vote")
            action, condition = code
            vote = dict(action=action, condition=condition, verdict=verdict(action, condition))
            original = case["arms"]["real" if arm == "duplicate" else arm]
            key = f'vote/{case["id"]}-{model}-{arm}'
            # These are comparison links. The original score was withheld from the fresh reader.
            links = [("references", "reading/" + original["id"], "same rewrite in earlier assessment")]
            values = dict(vote, arm=arm, model=model, original=original["verdict"])
            vote["id"] = _add(h, key, "vote", case, source, links, values)
            votes[model][arm] = vote
        panels.append((case, source, fields[-4:]))

    for case, source, fields in panels:
        votes = case["votes"]
        values = dict(zip(PANEL, fields))
        sent = fields != ["-"] * 4
        links = [("references", case["id"], "pitch number")]
        if sent:
            arm = values["arm"]
            require(arm in ARMS and values["trigger"] == _trigger(votes, arm) and
                    values["verdict"] in MARKS and values["rounds"] in ("0", "1", "2"), "invalid panel")
            values["rounds"] = int(values["rounds"])
            links.extend(("uses", votes[m][arm]["id"], "selected pair") for m in MODELS)
        key = _add(h, "panel/" + case["id"], "panel", case, source, links, dict(values, sent=sent))
        case["panel"] = dict(values, id=key) if sent else None
    data["revision"] = h.revision
    return h, data


def comparisons(h):
    """Pairs count reader models separately within each pitch."""
    return {arm: h.watch_pairs(kind="vote", by=["case", "model"], arm="arm", left="real",
                               right=arm, measure="verdict").summary()["cases"] for arm in ARMS[1:]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jury", type=Path)
    parser.add_argument("--pin", required=True, help="SHA-256 of the jury CSV")
    parser.add_argument("--scores", type=Path, required=True, help="original roundtable scorecard")
    parser.add_argument("--history", type=Path)
    parser.add_argument("--browse", type=Path)
    args = parser.parse_args()
    raw = args.jury.read_bytes()
    if pin(raw) != args.pin:
        parser.error("jury pin mismatch")
    try:
        h, data = decode_rows(raw, args.scores.read_bytes())
    except ValueError as exc:
        parser.error(str(exc))
    if args.history:
        private(args.history, h.export())
    if args.browse:
        private(args.browse, replay.viewer(data, template="jury.html", marker="__JURY_DATA__").encode())
    print(encode(dict(revision=h.revision, observations=len(h), comparisons=comparisons(h))).decode())


if __name__ == "__main__":
    main()
