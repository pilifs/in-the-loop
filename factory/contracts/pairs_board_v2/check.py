"""Offline contract checks for synthetic fixtures. Requires Python 3.11+ and jsonschema 4.x with Draft202012Validator."""
import copy
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

HERE = Path(__file__).resolve().parent
MAX_BYTES = 262144
SCHEMA = json.loads((HERE/'board.schema.json').read_text())
Draft202012Validator.check_schema(SCHEMA)
validate_schema = Draft202012Validator(SCHEMA).validate


def require(test):
    if not test:
        raise ValueError("invalid board invariant")


def unique(pairs):
    require(len(pairs) == len(dict(pairs)))
    return dict(pairs)


def reject_number(_):
    raise ValueError("expected an integer")


def validate(raw):
    require(len(raw) <= MAX_BYTES)
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                     parse_constant=reject_number, parse_float=reject_number)
    validate_schema(doc)
    # Literal control characters, including a trailing LF in a label, are never accepted.
    def check_strings(v):
        if isinstance(v, str):
            require(v.isascii() and v.isprintable())
        elif isinstance(v, list):
            for i in v:
                check_strings(i)
        elif isinstance(v, dict):
            for i in v.values():
                check_strings(i)
    check_strings(doc)
    if doc["state"] in ("withheld", "unavailable"):
        return doc
    require(0 < doc["expiresAtMs"] - doc["checkedAtMs"] <= 60000)
    gaps = set(doc["gaps"])
    lost = doc["writerPin"] is None
    require(lost == bool(gaps & {"writer-unavailable", "writer-moved"}))
    require([r["closed"] for r in doc["rounds"]] == sorted(r["closed"] for r in doc["rounds"]))
    require(sum(r["closed"] for r in doc["rounds"]) <= 8)
    require(sum(not r["closed"] for r in doc["rounds"]) <= 64)
    ids = set()
    for r in doc["rounds"]:
        require(set(r["gaps"]) <= gaps)
        for v in [r, *r["seats"], *r["actions"]]:
            require(v["id"] not in ids)
            ids.add(v["id"])
        owners = {s["id"] for s in r["seats"]}
        require(all(a["seat"] is None or a["seat"] in owners for a in r["actions"]))
        require(r["closed"] == all(s["cleanup"]=="closed" for s in r["seats"]))
        if r["closed"]:
            require(not r["actions"])
        if lost:
            require(r["integration"] in ("unknown","unreported","no-change"))
        if r["integration"] not in ("accepted","satisfied"):
            require(r["admitted"] is None)
        require((r["integration"]=="unreported") == (r["incoming"] is None))
        for state in ("unknown","conflict"):
            require(("writer-"+state in r["gaps"]) == (not r["closed"] and r["integration"]==state))
        uncertain = "writer-base-unknown" in r["gaps"]
        replaced = r["baseReplaced"]
        if replaced is not None or uncertain:
            require(not r["closed"] and r["incoming"] is not None and not lost)
        if uncertain:
            require(replaced is None)
        reasons = {a["reason"] for a in r["actions"]}
        require(("move" in reasons) == bool(replaced))
        if replaced:
            require(not (reasons & {"review","roster","verify"}))
            workers = {s["id"] for s in r["seats"] if s["progress"]=="handoff"
                       and s["role"]=="worker" and s["cleanup"]=="open"}
            require(all(a["seat"] in workers for a in r["actions"] if a["reason"]=="move"))
        if "verify" in reasons:
            require(r["review"]=="observed-match" and r["integration"]=="outside" and replaced is False)
        due = {s["id"] for s in r["seats"] if s["cleanup"]=="due"}
        require(all(a["seat"] in due for a in r["actions"] if a["reason"]=="cleanup"))
        for s in r["seats"]:
            if s["held"] is None or s["inbox"] is None:
                require("queues" in r["gaps"])
            if s["cleanup"]=="due":
                require(not replaced and not uncertain)
                require(r["integration"] in ("accepted","satisfied","indirect"))
        if r["review"]=="observed-match":
            require(r["incoming"] is not None and not r["closed"])
            active = [s for s in r["seats"] if s["cleanup"] in ("open","due")]
            workers = [s for s in active if s["role"]=="worker"]
            reviewers = [s for s in active if s["role"]=="reviewer"]
            require(len(workers)==1 and workers[0]["progress"]=="handoff" and reviewers)
            require(all(s["progress"]=="reviewed" for s in reviewers))
            require(all(s["revision"]==r["incoming"] for s in workers+reviewers))
            require(len({s["phase"] for s in workers+reviewers if s["phase"]})<=1)
    return doc


def effective_state(doc, now_ms):
    if doc["state"] in ("withheld", "unavailable"):
        return doc["state"]
    if not doc["checkedAtMs"] <= now_ms < doc["expiresAtMs"]:
        return "unavailable"
    return doc["state"]


def self_test():
    files=sorted((HERE/"examples").glob("*.json"))
    docs={f.stem:validate(f.read_bytes()) for f in files}
    a,b=docs["01-open"],docs["02-writer-only"]
    require(a["workPin"]==b["workPin"] and a["writerPin"]!=b["writerPin"])
    require(a["rounds"][1]["id"]==b["rounds"][1]["id"])
    require(a["rounds"][1]["material"]!=b["rounds"][1]["material"])
    require(effective_state(a,a["checkedAtMs"])=="complete")
    require(effective_state(a,a["expiresAtMs"])=="unavailable")
    require(effective_state(a,a["checkedAtMs"]-1)=="unavailable")
    negatives=[b'{"schema":"pairs.board/2","state":"unavailable","state":"withheld"}',
               b' '*(MAX_BYTES+1), b'{"schema":', b'\xff']
    def mutation(doc, edit):
        v=copy.deepcopy(doc)
        edit(v)
        negatives.append(json.dumps(v).encode())
    def rnd(d):
        return d["rounds"][0]
    mutation(a,lambda d:d.update(schema="pairs.board/1"))
    mutation(a,lambda d:d.update(policy="pairs-desk/1"))
    mutation(a,lambda d:d.update(policy="pairs-desk/other"))
    mutation(a,lambda d:d.update(writerPin=None))
    mutation(a,lambda d:d.update(state="partial"))
    mutation(a,lambda d:d.update(expiresAtMs=d["checkedAtMs"]+60001))
    mutation(a,lambda d:d["limits"].update(approval="granted"))
    mutation(a,lambda d:rnd(d).update(notes="private"))
    mutation(a,lambda d:rnd(d).update(label="a\n"))
    mutation(a,lambda d:rnd(d)["actions"][0].update(seat=d["rounds"][1]["seats"][0]["id"]))
    mutation(a,lambda d:rnd(d)["actions"][0].update(reason="land"))
    mutation(a,lambda d:rnd(d)["seats"][0].update(held=None))
    mutation(a,lambda d:rnd(d)["seats"][0].update(cleanup="due"))
    mutation(a,lambda d:rnd(d)["seats"][0].update(inbox=-1))
    mutation(a,lambda d:d["rounds"].append(rnd(d)))
    mutation(a,lambda d:rnd(d).update(closed=True))
    mutation(a,lambda d:d["rounds"][1]["seats"][0].update(progress="testing"))
    mutation(docs["07-withheld"],lambda d:d.update(rounds=[]))
    mutation(docs["05-partial"],lambda d:rnd(d).update(integration="accepted"))
    mutation(a,lambda d:d["rounds"][1]["seats"][1].update(cleanup="closed"))
    mutation(a,lambda d:d["rounds"][1]["seats"][1].update(phase="other"))
    mutation(a,lambda d:d["rounds"][1]["seats"].append(dict(rnd(d)["seats"][1],id="f"*32)))
    mutation(a,lambda d:rnd(d)["actions"][0].update(reason="cleanup"))
    mutation(a,lambda d:rnd(d).update(integration="unreported"))
    mutation(docs["10-isolated-gap"],lambda d:d["rounds"][1].update(integration="conflict"))
    mutation(docs["11-no-change"],lambda d:rnd(d).update(admitted=rnd(d)["incoming"]))
    mutation(docs["11-no-change"],lambda d:rnd(d).update(incoming=None))
    mutation(docs["11-no-change"],lambda d:rnd(d)["actions"][0].update(reason="verify"))
    mutation(docs["12-replaced-base"],lambda d:rnd(d).update(baseReplaced=False))
    mutation(docs["12-replaced-base"],lambda d:rnd(d)["actions"][0].update(reason="check-move"))
    mutation(docs["12-replaced-base"],lambda d:rnd(d)["actions"][0].update(seat=rnd(d)["seats"][1]["id"]))
    mutation(docs["13-uncertain-base"],lambda d:rnd(d)["seats"][0].update(cleanup="due"))
    mutation(docs["13-uncertain-base"],lambda d:rnd(d).update(baseReplaced=False))
    mutation(docs["14-two-gaps"],lambda d:rnd(d).update(gaps=["writer-base-unknown"]))
    mutation(docs["15-closed-conflict"],lambda d:rnd(d).update(baseReplaced=False))
    mutation(docs["16-no-change-offline"],lambda d:rnd(d).update(integration="outside"))
    for i,raw in enumerate(negatives):
        try:
            validate(raw)
        except (ValueError,ValidationError):
            continue
        raise RuntimeError(f"negative case {i} accepted")
    print(f"{len(files)} valid examples, {len(negatives)} rejected inputs, clock and writer transition checks passed")


if __name__=="__main__":
    if len(sys.argv)==1:
        self_test()
    else:
        for path in sys.argv[1:]:
            try:
                with open(path,"rb") as f:
                    validate(f.read(MAX_BYTES+1))
            except (ValueError,ValidationError,OSError,RecursionError):
                sys.exit("invalid input")
        print("contract examples validated")
