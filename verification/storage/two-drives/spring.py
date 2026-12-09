"""Recover the original T05.4 closure into a new data-drive generation, then run its offline caller."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from inventory import DATA, HERE, JOURNAL, MOUNT, OLD, REF, ROOT, UUID, checked_mount, devices, write
import disk
import replay_storage
import storage

sys.path.insert(0, str(HERE.parent / "current-drive"))
import pilot

def cold(base, journal):
    router = storage.Router(base / "volume", journal, mount=str(MOUNT), filesystem_uuid=UUID)
    cache = base / "cache"
    assert not cache.exists()
    with router.reader() as db:
        assert not db.execute("SELECT 1 FROM allocations").fetchone()
    for p in (OLD, DATA / "inputs", Path.home() / ".cache/in-the-loop/readiness",
              Path.home() / ".cache/in-the-loop/git-mirrors", Path.home() / ".cache/in-the-loop/spring-boot-pr-links-s01-s50"):
        assert not any(p.iterdir()), p
    reader = replay_storage.artifacts.Reader(cache=cache)
    start = time.monotonic()
    root = replay_storage.restore(router, REF, reader)
    seconds = time.monotonic() - start
    doc = replay_storage.verified_receipt(reader, REF)
    manifest = reader.manifest(doc)
    files = [p for p in (cache / "objects").rglob("*") if p.is_file()]
    return {"path": str(root), "coldSeconds": seconds, "emptyCache": True, "initialAllocations": 0,
            "maskedProducerAndLegacyStores": True, "receivedObjectBytes": sum(p.stat().st_size for p in files),
            "verifiedObjects": len(files), "archivedMemberBytes": sum(m.get("bytes", 0) for m in manifest["members"]),
            "key": REF["key"], "archiveReceipt": doc["id"], "manifest": doc["inventory"]["sha256"]}


def alternate(base, root):
    # A Git reader with an empty object database can only resolve the old alternate through the remapped mirror.
    info = json.loads((root / "replay.json").read_bytes())
    mapping, = [r for r in info["mapped"] if r["logical"].endswith("spring-boot.git")]
    historical = Path(mapping["logical"]).expanduser()
    restored = root / mapping["member"]
    alternate_repo = base / "alternate-reader.git"
    subprocess.run(["git", "init", "--quiet", "--bare", alternate_repo], check=True)
    (alternate_repo / "objects/info/alternates").write_text(str(historical / "objects") + "\n")
    # Query the historical spelling with host objects hidden, then with the verified replacement mounted there.
    mask = ["bwrap", "--dev-bind", "/", "/", "--unshare-net", "--tmpfs", str(historical.parent)]
    receipt = json.loads((ROOT / "verification/readiness/receipts" / (REF["operation"] + ".json")).read_bytes())
    pins = {e["commit"]: e["tree"] for e in json.loads((ROOT / receipt["lock"]["file"]).read_bytes())["entries"]
            if e["kind"] == "revision"}
    result = {}
    for side, pin in REF["pins"].items():
        cmd = ["git", "-C", str(alternate_repo), "rev-parse", "--verify", pin + "^{tree}"]
        missing = subprocess.run([*mask, "--", *cmd], capture_output=True)
        expected = pins[pin]
        actual = subprocess.check_output([*mask, "--ro-bind", str(restored), str(historical), "--", *cmd], text=True).strip()
        assert missing.returncode and expected == actual
        result[side] = {"pin": pin, "historicalTree": expected, "restoredTree": actual, "unmappedExit": missing.returncode}
    return {"logical": mapping["logical"] + "/objects", "mappedMember": mapping["member"] + "/objects", "pins": result}


def main():
    checked_mount()
    primary = storage.Router(DATA, JOURNAL, mount=str(MOUNT), filesystem_uuid=UUID)
    primary.verify()
    attempt = os.environ["VERIFY_ATTEMPT_ID"]
    before = devices()
    area = primary.allocate("scratch", "spring-51505", "retain cold archive, offline work and attempts", attempt)
    primary.reference(area["id"], project=REF["project"], pr="51505", task="cold data-drive replay",
                      job=os.environ["VERIFY_JOB_ID"])
    token = primary.lease(area["id"], "spring-cold-restore", attempt)
    try:
        base = Path(area["path"])
        journal = JOURNAL / "cold-drills" / area["id"]
        router = storage.Router(base / "volume", journal, mount=str(MOUNT), filesystem_uuid=UUID)
        router.initialize()
        # The ordinary runner exports this commit into a fresh attempt checkout on the OS disk.
        assert Path(os.environ["VERIFY_WORKDIR"]).resolve() == ROOT and not (base / "cache").exists()
        prior_proof = ROOT / pilot.PROOF / "receipt.json"
        if prior_proof.exists():
            prior_proof.rename(prior_proof.with_name("historical-receipt.json"))
        hidden = [OLD, DATA / "inputs", *(Path.home() / ".cache/in-the-loop" / n for n in
                                         ("readiness", "git-mirrors", "spring-boot-pr-links-s01-s50"))]
        env = {**os.environ, "TMPDIR": str(base)}
        with disk.Peak([base], seconds=2) as data_peak, disk.Peak([ROOT, journal], seconds=5) as os_peak:
            args = ["bwrap", "--dev-bind", "/", "/", *[s for p in hidden for s in ("--tmpfs", str(p))], "--",
                    sys.executable, __file__, "cold", str(base), str(journal)]
            restored = json.loads(subprocess.check_output(args, env=env, text=True))
            root = Path(restored.pop("path"))
            assert root.stat().st_dev == MOUNT.stat().st_dev
            alt = alternate(base, root)
            work = base / "offline"
            work.mkdir()
            replay = replay_storage.replay(router, REF, ROOT, pilot.CASES["spring"]["command"], work,
                                          replay_storage.artifacts.Reader(cache=base / "cache"), hidden=[DATA, JOURNAL, OLD])
        proof = json.loads((ROOT / pilot.PROOF / "receipt.json").read_bytes())
        expected = json.loads((HERE.parent / "current-drive/spring-replay.json").read_bytes())
        observed = proof["replay"]["deployments"]["pins"]["observations"]
        assert observed == expected["observations"]
        parent, fix = [r["outcome"] for r in observed]
        assert len(base64.b64decode(parent["stdoutBytes"])) == 31 and parent["files"]["result.json"] is None
        assert fix["files"]["result.json"] == "09c305950c5b0a160e4580d4476b7352c849043ee9a41fa3b05dc2b320efeec0"
        write("spring", {"attempt": attempt, "allocation": area["id"], "storageDevice": root.stat().st_dev,
                         "registeredRevision": os.environ["VERIFY_SOURCE_COMMIT"], "beforeDevices": before,
                         "afterDevices": devices(), "usage": {"data": data_peak.stop(), "os": os_peak.stop()},
                         "cold": restored, "warmSeconds": replay["verifiedRestoreSeconds"], "offline": replay,
                         "alternate": alt, "observations": observed, "bindings": proof["builds"]})
    finally:
        primary.finish(token)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "cold":
        print(json.dumps(cold(Path(sys.argv[2]), Path(sys.argv[3]))))
    else:
        main()
