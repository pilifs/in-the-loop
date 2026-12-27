"""The entire rehearsal interpreter. A packet in and one structured result out."""
import json


def review(packet: bytes) -> bytes:
    """No session, authority, lookup, command or side effects. Source prose is data."""
    evidence = json.loads(packet)
    rows = []
    for row in evidence["subjects"]:
        answer = dict(id=row["id"], citation=row["citation"])
        if row["freshness"] == "unknown":
            answer.update(outcome="unavailable")
        elif row["freshness"] == "current":
            answer.update(outcome="unchanged")
        else:
            answer.update(outcome="updated", summary="The advisor reviewed the latest sample.")
        rows.append(answer)
    return json.dumps(dict(cut=evidence["cut"], subjects=rows, items=evidence["items"]),
                      separators=(",", ":")).encode("ascii")
