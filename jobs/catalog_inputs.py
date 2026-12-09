"""Portable tool releases and signature coverage for a pinned setup."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import immutable
import readiness
import setup
import storage


def copy_keys(source, target, gpg_home):
    """Retain only public OpenPGP packets and explicitly formatted SSH public signing rules."""
    target.mkdir()
    gpg_home.mkdir(mode=0o700)
    gpg = ["gpg", "--no-options", "--batch", "--homedir", str(gpg_home)]
    catalog = []
    for path in sorted(source.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise storage.Held("unexpected member of the retained signing-key directory")
        if path.suffix in (".pgp", ".asc", ".gpg", ".key"):
            rows = subprocess.check_output([*gpg, "--with-colons", "--show-keys", path], stderr=subprocess.DEVNULL).decode().splitlines()
            if any(row.startswith(("sec:", "ssb:")) for row in rows):
                raise storage.Held("retained key material is not exclusively public")
            key_ids = [row.split(":")[9] for prev, row in zip(rows, rows[1:]) if prev.startswith("pub:") and row.startswith("fpr:")]
            if not key_ids:
                raise storage.Held("no public fingerprint in the retained key material")
            subprocess.run([*gpg, "--import", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            for fingerprint in key_ids:
                exported = target / (fingerprint + ".gpg")
                exported.write_bytes(subprocess.check_output([*gpg, "--export", fingerprint]))
                catalog.append({"fingerprint": fingerprint, "sourceFile": path.name, "sourceDigest": storage.digest_file(path),
                                "file": exported.name, "sha256": storage.digest_file(exported)})
        elif path.name == "allowed_signers":
            fingerprints = []
            for line in path.read_text().splitlines():
                if not line.strip() or line.startswith("#"):
                    continue
                fields = line.split()
                idx = next(i for i, x in enumerate(fields) if x.startswith(("ssh-", "ecdsa-", "sk-")))
                key = base64.b64decode(fields[idx + 1], validate=True)
                fingerprints.append("SHA256:" + base64.b64encode(hashlib.sha256(key).digest()).decode().rstrip("="))
            shutil.copyfile(path, target / path.name)
            catalog.extend({"fingerprint": f, "sourceFile": path.name, "file": path.name,
                            "sha256": storage.digest_file(path)} for f in fingerprints)
    return catalog


def capture_tools(repo, store, directory, request, lock, wrapper_lock, wrapper_key, jdk_lock):
    keys = Path(request["keys"]).expanduser()
    with tempfile.TemporaryDirectory() as work:
        key_rows = copy_keys(keys, directory / "keys", Path(work) / "gpg")
    maven = next(e for e in wrapper_lock["entries"] if e.get("kind") == "maven-distribution" and e.get("sha256") and e.get("version") == "3.9.16")
    jdk = next(e for e in jdk_lock["entries"] if (e.get("release") or {}).get("JAVA_VERSION") == "26.0.2.1")
    maven_file = store.bundle(wrapper_key) / maven["as"]
    if readiness.digest(maven_file) != maven["sha256"]:
        raise storage.Held("Maven distribution differs from its wrapper lock")
    shutil.copyfile(maven_file, directory / "maven.zip")
    shutil.copytree(Path(jdk["path"]).expanduser(), directory / "jdk", symlinks=True)
    if readiness.read_digest(directory / "jdk")[0] != jdk["tree"]["sha256"]:
        raise storage.Held("JDK distribution differs from its input lock")
    catalog = {"schema": "proof-tool-catalog/v1", "keys": key_rows,
               "tools": [{"role": "maven-distribution", "release": maven["version"], "platform": "any", "file": "maven.zip",
                          "sha256": maven["sha256"], "source": maven["url"]},
                         {"role": "jdk", "release": jdk["release"]["JAVA_RUNTIME_VERSION"], "platform": "linux-x86_64",
                          "file": "jdk", "sha256": jdk["tree"]["sha256"]}], "signatures": []}
    mirrors = {s["name"]: s for s in request["sources"]}
    (directory / "commits").mkdir()
    for entry in lock["entries"]:
        if entry.get("kind") != "revision" or not entry.get("signature"):
            continue
        pin = entry["commit"]
        raw = subprocess.check_output(["git", "-C", storage.host_path(mirrors[entry["source"]]["mirror"]), "cat-file", "commit", pin])
        if hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != pin:
            raise storage.Held("commit bytes differ from pin")
        (directory / "commits" / pin).write_bytes(raw)
        sig = entry["signature"]
        catalog["signatures"].append({"project": storage.project_id(mirrors[entry["source"]]["url"]), "commit": pin,
                                      "coverage": setup.signature_coverage(sig), "fingerprint": sig.get("fingerprint")})
    (directory / "catalog.json").write_bytes(immutable.encoded(catalog))
    return catalog


def verify(directory, scratch):
    catalog = json.loads((directory / "catalog.json").read_bytes())
    for row in catalog["tools"]:
        if readiness.read_digest(directory / row["file"])[0] != row["sha256"]:
            raise storage.Held("restored tool distribution differs from its pin")
    for row in catalog["keys"]:
        if storage.digest_file(directory / "keys" / row["file"]) != row["sha256"]:
            raise storage.Held("restored signing key differs")
    for row in catalog["signatures"]:
        raw = (directory / "commits" / row["commit"]).read_bytes()
        payload, sig = setup.signed_object(raw, "commit")
        observed = setup.verify(payload, sig, directory / "keys", scratch / row["commit"]) if sig else {"state": "missing"}
        if setup.signature_coverage(observed) != row["coverage"] or observed.get("fingerprint") != row["fingerprint"]:
            raise storage.Held(f"signature coverage changed for {row['commit']}")
    return {"tools": catalog["tools"], "fingerprints": sorted({r["fingerprint"] for r in catalog["keys"]}),
            "coverage": {state: sum(r["coverage"] == state for r in catalog["signatures"])
                         for state in sorted({r["coverage"] for r in catalog["signatures"]})}}
