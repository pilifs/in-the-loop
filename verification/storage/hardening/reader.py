"""Open the immutable records of the six consumer attempts as a fresh archive reader."""
from contextlib import closing
import json
import os
from pathlib import Path
import tempfile

from prepare import HERE, ROOT, readiness, replay_storage, storage, write

artifacts = replay_storage.artifacts


def read_attempt(archive, source, empty):
    record = json.loads(source.read_bytes())
    job, attempt = record["id"], record["attempt"]
    digest = storage.digest_file(source)
    # Discover the occurrence by its immutable bytes; fetch and verify through the remote reader.
    index = archive.rows(job=job, attempt=attempt["number"], access="ordinary", kind="job-result")
    matches = [r for r in index if r.get("raw", {}).get("sha256") == digest and r["root"] == "blob"]
    if not matches:
        raise ValueError(f"no original result matches {job} attempt {attempt['number']}")
    occurrence = matches[0]["id"]
    reader = artifacts.Reader(cache=empty / "cache")
    received = empty / "result.json"
    receipt = reader.receipt(occurrence)
    assert receipt["job"] == job and receipt["attempt"] == attempt["number"]
    reader.fetch(occurrence, received, flat=True)
    assert storage.digest_file(received) == digest
    observed = {"job": job, "attempt": attempt["id"], "number": attempt["number"], "status": record["status"],
                "resultOccurrence": occurrence, "resultSha256": digest, "coldCache": True}
    if record["status"] == "passed":
        oid = record["originals"]["occurrences"]["outputs"]
        output = reader.receipt(oid)
        assert output["job"] == job and output["attempt"] == attempt["number"]
        dest = empty / "outputs"
        laid = reader.fetch(oid, dest, flat=True)
        item, = record["outputs"]
        sha = storage.digest_file(dest / item["path"])
        assert sha == item["sha256"] == storage.digest_file(source.with_name("proof.json"))
        doc = json.loads((dest / item["path"]).read_bytes())
        assert doc["attempt"] == attempt["id"] and doc["job"] == job
        observed.update(outputOccurrence=oid, outputSha256=sha, restoredFiles=laid["files"],
                        inputKey=doc["input"], conclusions={s: r["strict"]["conclusion"] for s, r in doc["sides"].items()})
    else:
        assert record["status"] == "cancelled" and not record["outputs"]
    return observed


def main():
    if not os.environ.get("VERIFY_ATTEMPT_ID"):
        raise ValueError("independent archive reads run in a verification job")
    sources = sorted((HERE / "runs").glob("*/*/*/attempt-result.json"))
    if len(sources) != 6:
        raise ValueError(f"expected six separately attributable attempts, found {len(sources)}")
    seen = []
    with closing(artifacts.Archive()) as archive:
        for source in sources:
            with tempfile.TemporaryDirectory(dir=Path(os.environ["VERIFY_WORKDIR"]).parent) as tmp:
                seen.append(read_attempt(archive, source, Path(tmp)))
    if len({r["attempt"] for r in seen}) != 6 or sum(r["status"] == "passed" for r in seen) != 5:
        raise ValueError("attempt identities or completion states disagree")
    references = []
    for case in ("lang", "numbers", "guava"):
        arg = HERE / "operations" / (case + ".json")
        receipt = HERE / (case + "-ready.json")
        ready = json.loads(receipt.read_bytes())
        key = readiness.key(json.loads(arg.read_bytes()))
        assert key == ready["key"] == ready["storageRef"]["key"]
        with tempfile.TemporaryDirectory(dir=Path(os.environ["VERIFY_WORKDIR"]).parent) as tmp:
            reader = artifacts.Reader(cache=Path(tmp))
            for name in ("storageRef", "metadata"):
                ref = ready[name]
                doc = replay_storage.verified_receipt(reader, ref)
                reader.manifest(doc)
            # Install the exact producer records where an ordinary fresh checkout discovers them.
            replay_storage.immutable.publish(ROOT / "verification/readiness" / (key + ".json"), arg.read_bytes())
            replay_storage.immutable.publish(ROOT / "verification/readiness/receipts" / (key + ".json"), receipt.read_bytes())
            public = ROOT / "verification/storage/references/ordinary" / (key + ".json")
            replay_storage.immutable.publish(public, replay_storage.immutable.encoded(ready["storageRef"]))
            references.append({"case": case, "key": key, "receiptSha256": storage.digest_file(receipt),
                               "referenceSha256": storage.digest_file(public)})
    write(HERE / "reader.json", {"producer": replay_storage.producer(), "attempts": seen, "inputs": references})


if __name__ == "__main__":
    main()
