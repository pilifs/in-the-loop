"""Recognize only a writer-certified replay of the exact reviewed head."""
import re

from factory.base.refs import OID


def valid(receipt, original):
    """The caller verifies journal membership and the reachability of the admitted tip."""
    if not isinstance(receipt, dict):
        return False
    proof = receipt.get("pairReplay")
    evidence = receipt.get("evidence")
    if not isinstance(proof, dict) or not isinstance(evidence, dict):
        return False
    integrity = evidence.get("integrity")
    before, after = receipt.get("before"), receipt.get("after")
    return (receipt.get("schema") == "itl-commit-writer/v1"
            and isinstance(integrity, dict) and integrity.get("status") == "passed"
            and type(integrity.get("errors")) is int and integrity["errors"] == 0
            and all(isinstance(oid, str) and re.fullmatch(OID, oid)
                    for oid in (original, before, after, receipt.get("tree")))
            and len({original, before, after}) == 3
            and receipt.get("submission") == "land-candidate/" + original
            and receipt.get("kind") == "CommitLanded" and receipt.get("state") == "accepted"
            and "phase" in receipt and receipt["phase"] is None and evidence.get("checkedBase") == before
            and after == receipt.get("candidate") == evidence.get("candidate")
            and evidence.get("tree") == receipt["tree"]
            and type(proof.get("version")) is int and proof["version"] == 1 and proof.get("original") == original
            and isinstance(proof.get("request"), str) and re.fullmatch("[a-f0-9]{64}", proof["request"]) is not None
            and isinstance(receipt.get("parents"), list) and len(receipt["parents"]) == 1
            and isinstance(receipt["parents"][0], str) and re.fullmatch(OID, receipt["parents"][0]) is not None)


def resolve(authority, original, line):
    """No patch matching. Old or detached receipts never let a workspace leave its parent."""
    from factory.base.refs import JOURNAL
    receipt = authority.receipt("land-candidate/" + original)
    if (valid(receipt, original)
            and authority.ancestor(receipt["descriptor"], authority.ref(JOURNAL))
            and authority.ancestor(receipt["before"], receipt["after"])
            and authority.ancestor(receipt["after"], line)):
        return receipt["after"]
    return None
