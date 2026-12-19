"""Rebuild the rehearsal. Check both questions from turn numbers and seats, independently of links."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys
import tomllib

ITL = Path(__file__).resolve().parents[1]
PROJECT = ITL / "projects/pelican"
sys.path[:0] = [str(ITL.parent / "engine/python"), str(ITL.parent / "loops/pelican-swarm-benchmark")]
import dialogue
from itl_inference import Ledger, decode, require
from itl_questions import challenge, evaluate, fields


def check(history, answer, *, own):
    groups = {}
    results = Counter()
    chosen = set()
    for turn in range(1, 24):
        for seat in range(10):
            key = f"{turn}/{seat}"
            row = history[key]
            f = row["facts"]
            peer = f'{turn - 1}/{f["partner"]}'
            # The simulation opens and supplies a peer draft on these two
            # draw bits, provided that the peer actually replied.
            supplied = f["draw"] & 0x30000 == 0x30000 and "prop" in history[peer]["facts"]
            require(f["supplied"] == supplied, f"wrong exposure at {key}")
            if not supplied:
                continue
            chosen.add(key)
            parent = f"{turn - 1}/{seat}" if own else peer
            prior = history[parent]["facts"].get("prop")
            value = f.get("prop")
            item = answer["cases"][key]
            record, = item["records"]
            require(record["id"] == key and record["observed"] == value, f"wrong result at {key}")
            require(record["context"]["action"] == f["action"], f"wrong action at {key}")
            if prior is None:
                require(not record["links"] and item["reason"] == "no matching link", f"wrong gap at {key}")
            else:
                require(record["compared_to"] == parent and answer["linked"][parent]["value"] == prior,
                        f"wrong input at {key}")
                ref, = record["links"]
                link = row["links"][ref["position"]]
                label = "own prior draft" if own else "draft supplied"
                require(link == ["included", parent, label] and ref["id"] == parent, f"wrong occurrence at {key}")
            if value is None:
                require(item["reason"] == "no reply", f"timeout treated as a prop at {key}")
            state = "unresolved" if value is None or prior is None else "expected" if value == prior else "unexpected"
            require(item["state"] == state and item.get("value") == (None if state == "unresolved" else value == prior),
                    f"wrong comparison at {key}")
            groups.setdefault(f["action"], set()).add(key)
            results[f["action"], state] += 1
    require(answer["roster"] == sorted(chosen) and len(chosen) == 62, "wrong population")
    require(answer["excluded"] == [k for k in history.ids("attempt") if k not in chosen], "wrong exclusions")
    for group in answer["breakdown"]["groups"]:
        action, = group["key"]
        require(set(group["ids"]) == groups.pop(action), "wrong group")
        require(all(n == results[action, state] for state, n in group["counts"].items()), "wrong group counts")
    require(not groups, "missing group")
    print("Own" if own else "Peer", answer["counts"], dict(results))


def verify():
    source = ITL.parent / "loops/discovery/sample.jsonl"
    settings = tomllib.loads((ITL / "project.toml").read_text())["projects"]["pelican"]["inputs"]["dialogue"]
    history = Ledger()
    for _ in dialogue.season(history, dialogue.ensemble(10), 24, 17):
        pass
    fixture = PROJECT / "fixtures" / settings["fixture"]
    require(history.export() == fixture.read_bytes() == source.read_bytes() and history.revision == settings["sha256"],
            "rehearsal differs from approved inventory")
    shape = fields(history)["attempt"]
    require(shape["records"] == 240 and shape["fields"]["prop"] == dict(present=234, gaps=6), "wrong vocabulary")
    spec = decode((PROJECT / "questions/kept.json").read_bytes())
    proposal = deepcopy(spec)
    proposal["question"]["matches"]["label"] = "own prior draft"
    study = challenge(history, spec, {}, proposal)
    check(history, study["original"], own=False)
    check(history, study["proposal"], own=True)
    delta = study["comparison"]
    require(delta["lost"] == ["2/6"] and len(delta["flagged"]) == 28 and len(delta["cleared"]) == 4,
            "wrong movement between readings")
    require(study["original"]["unresolved_ids"] == ["13/2", "13/7"] and "5/2" in delta["flagged"],
            "lost counterexamples")
    require(evaluate(history, spec, {}) == study["original"], "original changed")


if __name__ == "__main__":
    verify()
