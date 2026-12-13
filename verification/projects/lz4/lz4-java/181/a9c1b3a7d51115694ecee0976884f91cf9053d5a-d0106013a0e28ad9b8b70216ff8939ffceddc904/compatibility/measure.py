"""Cross-read real files in separate JVMs, keeping every observation, including expected rejections."""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
SETUP = ROOT / json.loads((HERE.parent / "comparison.json").read_bytes())["setup"]["request"]
SCALAR = ROOT / "examples/649-lz4-streaming-xxh32/adapter/streams/Scalar32.java"
CALLER = HERE.parent / "public/caller/PublicCaller.java"
JDK = Path.home() / ".sdkman/candidates/java/21.0.13.0+9-tem"
NATIVE = "net/jpountz/util/linux/amd64/liblz4-java.so"
VIEWS = ["int", "stream-append", "view-reset", "stream-byte", "view-append", "stream-reset", "slice"]
MODES = ["default", "first", "all", "decompressor", "view"]
LABELS = ["one", "low", "compressed", "double", "upstream", "concat", "wrong", "full", "masked"]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run(jar, classes, directory, alias, provider, action):
    # The empty library path excludes machine-installed copies. Under JavaOnly the system
    # loader has no library JAR at all. Both launches use the original archive unmodified.
    base = [JDK / "bin/java", "-Xmx128m", "-Djava.library.path=" + str(directory.parent / "empty"), "-cp"]
    loader = [str(classes), "JavaOnly"] if provider == "java" else [f"{classes}:{jar}", "Matrix"]
    proc = subprocess.run([*base, *loader, jar, directory, action, alias],
                          stdout=subprocess.PIPE, text=True, check=True)
    groups = {}
    for line in proc.stdout.splitlines():
        tag, *row = line.split("\t")
        groups.setdefault(tag, []).append(row)
    origin, = groups["origin"]
    if (origin[-1] == "true") != (provider == "jni"):
        raise ValueError((alias, "unexpected native library", origin))
    with ZipFile(jar) as z:
        classes = {name: sha256(z.read(name.replace(".", "/") + ".class")).hexdigest()
                   for name, in groups["provider"]}
        native = sha256(z.read(NATIVE)).hexdigest() if provider == "jni" else None
    return groups, {"jar": jar.name, "sha256": digest(jar), "classes": classes, "nativeSha256": native,
                    "compressor": origin[0], "decompressor": origin[1], "stream": origin[2], "safe": origin[3]}


def files(folder, writer, rows):
    output = {}
    for name, scalar, seen in rows:
        data = (folder / f"{writer}.{name}").read_bytes()
        header, = struct.unpack_from("<I", data, 17)
        if data[:8] != b"LZ4Block" or header != int(seen, 16):
            raise ValueError("independent header readback differs")
        raw = int(scalar, 16)
        masked = raw & 0x0fffffff
        if (raw == masked) != (name == "low"):
            raise ValueError(f"wrong top nibble for {name}")
        if name == "compressed" and data[8] & 0xf0 != 0x20:
            raise ValueError("payload was not compressed")
        variants = {name: data}
        if name == "one":
            for variant, word in [("wrong", header ^ 1), ("full", raw), ("masked", masked)]:
                changed = data[:17] + struct.pack("<I", word) + data[21:]
                (folder / f"{writer}.{variant}").write_bytes(changed)
                variants[variant] = changed
        for label, block in variants.items():
            check, = struct.unpack_from("<I", block, 17)
            output[label] = {"scalar": scalar, "low28": f"{masked:08x}", "header": f"{check:08x}",
                             "sha256": sha256(block).hexdigest(), "base64": base64.b64encode(block).decode()}
    if set(output) != set(LABELS) or output["one"]["sha256"] != output["double"]["sha256"]:
        raise ValueError("missing block or second close changed output")
    return output


def main(work):
    jars = runpy.run_path(str(SETUP.with_name("stage.py")))["inputs"]()
    classes = work / "caller"
    folder = work / "blocks"
    folder.mkdir()
    (work / "empty").mkdir()
    sources = [CALLER, SCALAR, *sorted(HERE.glob("*.java"))]
    subprocess.run([JDK / "bin/javac", "-g", "-proc:none", "-cp", jars["1.7.1"], "-d", classes, *sources], check=True)
    result = {"readiness": os.environ["ITL_READINESS_KEY"], "jdk": digest(JDK / "release"),
              "source": {str(p.relative_to(ROOT)): digest(p) for p in sources},
              "caller": {str(p.relative_to(classes)): digest(p) for p in sorted(classes.rglob("*.class"))},
              "sides": {}, "readerOrder": MODES, "files": {}, "reads": {}}
    launches = {name.replace(".", "") + "-" + provider: (jar, provider)
                for name, jar in jars.items() for provider in ("jni", "java")}
    for alias, (jar, provider) in launches.items():
        rows, origin = run(jar, classes, folder, alias, provider, "write")
        views = [{"factory": factory, "first": first, "step": VIEWS[int(i)], "scalar": ref,
                  "stream": stream, "view": view} for factory, first, i, ref, stream, view in rows["view"]]
        if len({(v["factory"], v["first"], v["step"]) for v in views}) != 4 * len(VIEWS):
            raise ValueError("incomplete view history")
        result["sides"][alias] = {**origin, "views": views}
        result["files"][alias] = files(folder, alias, rows["write"])
    for alias, (jar, provider) in launches.items():
        rows, origin = run(jar, classes, folder, alias, provider, "read")
        if any(result["sides"][alias][k] != v for k, v in origin.items()):
            raise ValueError("provider changed between JVMs")
        outcomes = {(w, name, mode): value for w, name, mode, value in rows["read"]}
        if len(outcomes) != len(rows["read"]) or len(outcomes) != len(launches) * len(LABELS) * len(MODES):
            raise ValueError("incomplete or duplicate reader observations")
        result["reads"][alias] = {w: {n: [outcomes[w, n, m] for m in MODES] for n in LABELS} for w in launches}
    (HERE / "matrix.json").write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
