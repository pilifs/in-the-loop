"""Publish one application-core fixture from a snapshot of its Java sources."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

FLAGS = ["-g", "-parameters", "-proc:none", "-nowarn"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compiler_environment():
    unused = {"CLASSPATH", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVAC_OPTIONS"}
    return {key: value for key, value in os.environ.items() if key not in unused}


def compiler_identity(javac, env, previous=None):
    compiler = Path(shutil.which(javac) or javac).resolve(strict=True)
    jdk = compiler.parent.parent
    if not (jdk / "release").is_file() and env.get("JAVA_HOME"):
        jdk = Path(env["JAVA_HOME"]).resolve()
    files = [
        compiler,
        *(
            jdk / rel
            for rel in ("release", "lib/modules", "jmods/jdk.compiler.jmod", "lib/tools.jar")
            if (jdk / rel).is_file()
        ),
    ]
    stamps = []
    for path in files:
        st = path.stat()
        stamps.append([str(path), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns])
    if previous and previous["stamps"] == stamps and previous["javaHome"] == env.get("JAVA_HOME"):
        return compiler, previous
    version = subprocess.check_output([compiler, "-version"], stderr=subprocess.STDOUT, env=env).decode().strip()
    contents = []
    for path in files:
        with path.open("rb") as stream:
            contents.append(hashlib.file_digest(stream, "sha256").hexdigest())
    return compiler, {
        "identity": [str(compiler), version, env.get("JAVA_HOME"), *contents],
        "stamps": stamps,
        "javaHome": env.get("JAVA_HOME"),
    }


def build(family, variant, cache, javac, previous=None):
    base = family / ("before" if variant == "before" else "after")
    overlay = family / "defects" / variant
    if variant not in ("before", "after") and not overlay.is_dir():
        raise ValueError(f"unknown fixture {family.name}/{variant}")
    sources = {p.relative_to(d): p.read_bytes() for d in (base, overlay) for p in sorted(d.rglob("*.java"))}
    if not sources:
        raise ValueError(f"fixture {family.name}/{variant} has no sources")
    env = compiler_environment()
    compiler, toolchain = compiler_identity(javac, env, previous)
    identity = toolchain["identity"]
    inputs = dict(compiler=identity, flags=FLAGS, sources={str(p): digest(blob) for p, blob in sources.items()})
    key = digest(json.dumps(inputs, sort_keys=True).encode())
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / key
    with (cache / (key + ".lock")).open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if target.exists():
            receipt = json.loads((target / "receipt.json").read_bytes())
            classes = target / "classes"
            if receipt["inputs"] != inputs or not receipt["classes"] or receipt["classes"] != class_digests(classes):
                raise ValueError(f"cached classes differ from their receipt: {key}")
            return classes
        # A killed compiler can leave only this key's staging directory. The child holds the lock, too.
        staging = cache / (key + ".building")
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir()
        try:
            src = staging / "src"
            for rel, data in sources.items():
                path = src / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            classes = staging / "classes"
            classes.mkdir()
            subprocess.run(
                [compiler, *FLAGS, "-d", classes, *sorted(sources)],
                cwd=src,
                env=env,
                check=True,
                pass_fds=(lock.fileno(),),
            )
            hashes = class_digests(classes)
            if not hashes:
                raise ValueError("javac returned without producing classes")
            for p in classes.rglob("*.class"):
                p.chmod(0o444)
            (staging / "receipt.json").write_text(json.dumps({"inputs": inputs, "classes": hashes}, sort_keys=True))
            shutil.rmtree(src)
            (staging / "receipt.json").chmod(0o444)
            staging.rename(target)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        return target / "classes"


def class_digests(classes):
    return {str(p.relative_to(classes)): digest(p.read_bytes()) for p in sorted(classes.rglob("*.class"))}


if __name__ == "__main__":
    if sys.argv[1:] == ["--compiler"]:
        print(json.dumps(compiler_identity("javac", compiler_environment())[1]))
    else:
        family, variant, cache, *identity = sys.argv[1:]
        print(build(Path(family), variant, Path(cache), "javac", json.loads(identity[0]) if identity else None))
