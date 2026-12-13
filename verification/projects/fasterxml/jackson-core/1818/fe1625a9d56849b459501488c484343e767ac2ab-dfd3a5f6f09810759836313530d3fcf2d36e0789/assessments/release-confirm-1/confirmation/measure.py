"""Run the review's public caller on the signed releases or a source-built 2.x pin."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CALLER = HERE.parent / "public/caller/PublicCaller.java"
JDK = Path.home() / ".sdkman/candidates/java/21.0.13.0+9-tem"
SETUP = Path("verification/setups/proof-follow-ups")
TASKS = {"releases": "7f3522d8edcb", "nov29": "e7ed9bceaf19", "dec13": "ef1c570893b9"}
TIPS = {"nov29": "b144204f3e9055befe003246b4c5722e5f17cc5c",
        "dec13": "89da16dd1a3eaab702d911b10a949aecac8d78ed"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def archives(row, scratch, key):
    if row == "releases":
        receipt = json.loads(Path(f"verification/readiness/receipts/{key}.json").read_bytes())
        files = {e["path"]: e["sha256"] for e in receipt["bundle"]["files"]}
        for version in ("2.22.4", "2.23.0", "2.23.1"):
            name = f"com/fasterxml/jackson/core/jackson-core/{version}/jackson-core-{version}.jar"
            jar = Path(os.environ["ITL_READINESS_M2"]) / name
            if digest(jar) != files["m2/" + name]:
                raise ValueError(f"{version} differs from setup")
            yield version, [jar], {"coordinate": f"com.fasterxml.jackson.core:jackson-core:{version}"}
        return

    cmd = ([SETUP / "step.py", "jackson-2x", "tip"] if row == "nov29"
           else [SETUP.with_name("proof-follow-ups-tip") / "build_pinned.py"])
    subprocess.run([sys.executable, "-I", *cmd], env={**os.environ, "ITL_READINESS_OUT": str(scratch)}, check=True)
    build = json.loads((scratch / "jackson-tip.json").read_bytes())
    jar = scratch / build["jar"]["file"]
    if build["commit"] != TIPS[row] or digest(jar) != build["jar"]["sha256"]:
        raise ValueError("wrong source build")
    scope = (scratch / build["runtimeScope"]["file"]).read_text().strip().split(os.pathsep)
    yield row, [jar, *map(Path, filter(None, scope))], {
        "commit": TIPS[row], "upstreamTests": build["upstreamTests"], "parents": build["parentPoms"]}


def measure(cp, scratch):
    classes = scratch / "caller"
    classes.mkdir(exist_ok=True)
    subprocess.run([JDK / "bin/javac", "-g", "-proc:none", "-cp", cp[0], "-d", classes, CALLER], check=True)
    log = scratch / "classes.log"
    result = subprocess.run([JDK / "bin/java", f"-Xlog:class+load=info:file={log}",
                             "-cp", os.pathsep.join(map(str, [classes, *cp])), "PublicCaller"],
                            check=True, text=True, stdout=subprocess.PIPE)
    source = cp[0].resolve().as_uri().replace("file:///", "file:/")
    origins = {}
    with ZipFile(cp[0]) as jar:
        lines = log.read_text().splitlines()
        for suffix in ("JsonFactory", "base.ParserBase", "json.ReaderBasedJsonParser"):
            name = "com.fasterxml.jackson.core." + suffix
            origin, = [s.split(" source: ")[1] for s in lines if f"] {name} source: " in s]
            if origin.replace("file:///", "file:/") != source:
                raise ValueError(f"{name} loaded from {origin}")
            origins[name] = sha256(jar.read(name.replace(".", "/") + ".class")).hexdigest()
    rows = []
    for line in result.stdout.splitlines():
        order, text, expected, seen = line.split("\t")
        observation = {"order": order, "text": text, "oracle": expected, "observed": seen}
        if order == "decimal":
            flag, value = seen.split(",")
            observation.update(decimalEqualsLiteral=flag == "true", matches=flag == "true" and value == expected)
        else:
            observation.update(matches=seen == expected)
        rows.append(observation)
    histories = {tuple(q["args"]) for q in json.loads((HERE.parent / "public/comparison.json").read_bytes())["questions"]}
    if len(histories) != len(rows) or histories != {(r["order"], r["text"]) for r in rows}:
        raise ValueError("incomplete or duplicate history")
    return {"classpath": [{"name": p.name, "sha256": digest(p)} for p in cp],
            "providersFromFirstJar": origins, "callerClass": digest(classes / "PublicCaller.class"), "rows": rows}


def main(row):
    key = os.environ["ITL_READINESS_KEY"]
    runtime = json.loads((HERE.parent / "public/runtime.json").read_bytes())
    if not key.startswith(TASKS[row]) or digest(JDK / "release") != runtime["jdkReleaseSha256"]:
        raise ValueError("wrong readiness or JDK")
    report = {"readiness": key, "jdkRelease": digest(JDK / "release"), "caller": digest(CALLER), "sides": {}}
    with TemporaryDirectory() as tmp:
        for name, cp, facts in archives(row, Path(tmp), key):
            report["sides"][name] = {**facts, **measure(cp, Path(tmp))}
    (HERE / f"{row}.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
