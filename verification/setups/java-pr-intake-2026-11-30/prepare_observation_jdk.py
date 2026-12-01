"""Unpack and identify the publisher-checksummed JDK requested for the Throwables caller."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

archive = Path(os.environ["ITL_READINESS_VIEW"]) / "downloads/temurin-17.0.10+7.tar.gz"
checksum = hashlib.file_digest(archive.open("rb"), "sha256").hexdigest()
expected = "a8fd07e1e97352e97e330beb20f1c6b351ba064ca7878e974c7d68b8a5c1b378"
if checksum != expected:
    raise ValueError("The JDK archive differs from the publisher's SHA-256")
out = Path(os.environ["ITL_READINESS_OUT"])
with tarfile.open(archive) as tar:
    tar.extractall(out, filter="data")
jdk = out / "jdk-17.0.10+7"
release = (jdk / "release").read_text()
if 'JAVA_RUNTIME_VERSION="17.0.10+7"' not in release:
    raise ValueError("The archive contains a different runtime")
versions = {tool: subprocess.check_output([jdk / "bin" / tool, "-version"], stderr=subprocess.STDOUT,
                                          text=True).strip() for tool in ("java", "javac")}
(out / "observation-jdk.json").write_text(json.dumps({
    "archiveSha256": checksum, "releaseSha256": hashlib.sha256(release.encode()).hexdigest(),
    "directory": jdk.name, "versions": versions}, indent=2) + "\n")
