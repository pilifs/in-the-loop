"""Verify the published JUnit packet from a Git reader at a specific commit, or from the checkout."""

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile


CASE = Path(__file__).resolve().parents[1].relative_to(Path.cwd())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def readback(repository, commit):
    def blob(path):
        path = Path(os.path.normpath(path))
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"invalid repository path {path}")
        if commit:
            return subprocess.check_output(["git", "-C", str(repository), "cat-file", "blob", f"{commit}:{path}"])
        return (repository / path).read_bytes()

    def document(name):
        return json.loads(blob(CASE / name))

    inventory = document("recovery/publication-files.json")
    for name, expected in inventory.items():
        assert sha(blob(CASE / name)) == expected, name
    manifest = document("recovery/prepared.json")
    frozen = document("recovery/frozen-input.json")
    provenance = document("recovery/provenance.json")
    assert provenance["preparedOutput"]["sha256"] == sha(blob(CASE / "recovery/prepared.json"))
    assert frozen["inputSha256"] == manifest["inputSha256"] == provenance["frozenInput"]["inputSha256"]
    assert sha(blob(CASE / "recovery/frozen-input.json")) == provenance["frozenInput"]["sha256"]
    history = Path(provenance["sourceAssessment"])
    review = document("review.json")
    pair = document("comparison.json")
    assert review["assessment"] == pair["assessment"] == CASE.name
    assert review["revisions"] == {"parent": pair["before"], "fix": pair["after"]}
    assert review["planSha256"] == sha(blob(CASE / "plan.json"))
    assert review["routing"] == document("routing.json")
    archive = blob(CASE / provenance["completeOriginal"]["path"])
    assert sha(archive) == provenance["completeOriginal"]["sha256"]
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        historical = {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}
    for name, expected in manifest["files"].items():
        assert sha(historical[str(history / name)]) == expected, name
        if name not in ("review.md", "review.json"):
            assert sha(blob(CASE / name)) == expected, name
    source_review = json.loads(historical[str(history / "review.json")])
    for key in ("claims", "qualifiedQuestions", "attempts", "findings", "questions", "limitation"):
        assert review[key] == source_review[key], key
    assert manifest["planSha256"] == source_review["planSha256"] == sha(historical[str(history / "plan.json")])
    assert json.loads(historical[str(history / "plan.json")])["claims"] == document("plan.json")["claims"]
    references = document("recovery/interruption.json")["readerSamples"][-1]["readback"]["references"]
    for name, expected in references.items():
        rel = Path(name) if name.startswith(("verification/", "llm-dlc/", "examples/")) else history / name
        assert sha(historical[os.path.normpath(rel)]) == expected, name
    first = provenance["firstJob"]
    raw = blob(first["result"])
    assert sha(raw) == first["receiptSha256"] == review["attempts"][0]["receiptSha256"]
    receipt = json.loads(raw)
    for row in receipt["outputs"]:
        data = blob(CASE / Path(row["path"]).relative_to(history))
        assert len(data) == row["bytes"] and sha(data) == row["sha256"]
    assert len(receipt["outputs"]) == 39 and len(review["attempts"]) == 1
    links = set()
    for page in ("review.md", "evidence-notes.md"):
        for name in re.findall(r"\]\(([^)\s]+)\)", blob(CASE / page).decode()):
            local = name.split("#", 1)[0]
            if local and not local.startswith(("https://", "http://")):
                blob(CASE / local)
                links.add(local)
    predecessor = provenance["comparisonOnly"]
    assert sha(blob(history / "review.md")) == predecessor["markdownSha256"]
    assert sha(blob(history / "review.json")) == predecessor["jsonSha256"]
    sides = [side for claim in review["claims"] for side in claim["sides"].values()]
    return {"at": datetime.now(timezone.utc).isoformat(), "commit": commit, "assessment": review["assessment"],
            "caseFilesInManifest": len(inventory), "publicationManifestSha256": sha(blob(CASE / "recovery/publication-files.json")),
            "preparedMembers": len(manifest["files"]), "historicalReferences": len(references),
            "successorMarkdownLinks": len(links), "receiptOutputs": len(receipt["outputs"]),
            "receiptSha256": sha(raw), "openSides": sum(s["kind"] == "open" for s in sides),
            "finiteMatched": sum(s["conclusion"] == "matched" for s in sides),
            "candidates": [finding["id"] for finding in review["findings"]],
            "reviewJsonSha256": sha(blob(CASE / "review.json")), "reviewMarkdownSha256": sha(blob(CASE / "review.md"))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--commit")
    args = parser.parse_args()
    print(json.dumps(readback(args.repository, args.commit), indent=2))
