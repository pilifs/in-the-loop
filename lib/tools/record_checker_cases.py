"""Capture inputs and JVM answers for tests/recorded_claims.rs. Never invokes the checker.

Run from the checkout root with JDK 25. The historical trees are the
ones the failed attempts recorded. Use --repo for a colocated Git checkout.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
import zipfile

BASE = "c652b257b102349cf5bc7585808605dc5d39fd89"
FLAGS = "4eb86b6eeee19398fad20026e3edc88a327e1871"
VALUES = "a3cfeb1c957b1fe661dfeff1640e6625f66c792d"  # 4ea0fdb6
PATHS = "f5943267445e8ff4272d8429d84866591b288912"  # baf4cf87
OUTPUT = Path("lib/benchmark/recorded")

# Inputs of values.rs and the failing branch's Operations, Later and Cursors,
# including the isolated low surrogate whose source range the interpreter refused.
CALLS = {
    "values.Operations#codePointAtUnit": [[2, 55357, 56832, 0, 0], [2, 55357, 56832, 0, 1], [1, 55296, 0, 0, 1]],
    "values.Operations#copiedUnits": [[1, 55296, 1], [0, 0, 3], [1, 56320, -1]],
    "values.Operations#unitsInLongBuffer": [[3, 55296, 0], [3, 55296, 1], [3, 55296, 3], [2, 56320, 3], [1, 56320, -1]],
    "claims.Effects#counting": [[1]],
    "claims.Effects#throwing": [[1]],
    "claims.Effects#setThenLevel": [[7]],
    "claims.Later#keepsInitialInLoop": [[6]],
    "claims.Later#staysNullInLoop": [[6]],
    "claims.OneThread#ints": [[5, 3], [2147483647, -1]],
    "loops.Rounds#counted": [[0], [7]],
    "loops.Table#plain": [[61], [62], [126], [127]],
    "loops.Cursors#together": [[9, 12, 2, 6, 3]],
    "loops.Cursors#parted": [[9, 12, 1, 0, 2]],
    "loops.Cursors#pastTheEnd": [[9, 5, 2, 12, 1]],
    "Slips#storesAt": [[2, 1], [2, 2], [2, -1]],
    "Slips#storesReferenceAt": [[1, 0], [1, 1]],
    "Slips#storesType": [[0], [1]],
    "Slips#sized": [[3], [-1]],
    "Slips#sizedReferences": [[-1]],
    "Slips#product": [[46340, 46340], [46341, 46341]],
    "Slips#longProduct": [[3, 5], [65536, 65536]],
    "DefaultDispatch#dispatch": [[0, 2147483647], [1, 2], [2, -1]],
    "DefaultDispatch#firstDeclared": [[1]],
    "conformance.Conformance#flags": [[0], [1]],
}


def sample_methods(calls, cp, dest):
    """As in values.rs, ask the checker to reach the JVM's answer on exactly these inputs."""
    classes = {"values.Samples": [], "Samples": []}
    for i, c in enumerate(calls):
        target = c["target"]
        owner = "Samples" if target.startswith(("DefaultDispatch#", "Slips#")) else "values.Samples"
        c["check"] = f"{owner.replace('.', '/')}#c{i}"
        call = target.replace("#", ".") + "(" + ", ".join(map(str, c["args"])) + ")"
        kind, expected = c["expected"].split()
        if kind == "throws":
            body = f"try {{ {call}; }} catch ({expected} ex) {{ return; }} throw new AssertionError();"
        else:
            assert kind in ("bool", "int")
            body = f"if ({call} != {expected}) throw new AssertionError();"
        classes[owner].append(f"    public static void c{i}() {{ {body} }}")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sources = []
        for owner, methods in classes.items():
            source = root / (owner.replace(".", "/") + ".java")
            source.parent.mkdir(exist_ok=True)
            prefix = "package values;\n" if "." in owner else ""
            text = prefix + "public class Samples {\n" + "\n".join(methods) + "\n}"
            source.write_text(text + "\n")
            sources.append(source)
        subprocess.run(["javac", "-J-Xmx256m", "-g", "-proc:none", "-cp", cp, "-d", root, *sources], check=True)
        with zipfile.ZipFile(dest, "w") as z:
            for path in sorted(root.rglob("*.class")):
                z.writestr(zipfile.ZipInfo(path.relative_to(root).as_posix()), path.read_bytes(), zipfile.ZIP_DEFLATED)


def record(repo, dest):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    def read(tree, file):
        return git("show", f"{tree}:{file}")

    bench = "lib/benchmark/"
    corpus = json.loads(read(BASE, bench + "corpus.json"))
    claims = json.loads(read(FLAGS, bench + "conformance.json"))["cases"]
    assert [c for c in claims if c["target"] != "conformance.Conformance#flags"] == json.loads(
        read(BASE, bench + "conformance.json"))["cases"]
    cases = [*claims, *corpus["cases"]]
    assert len({c["id"] for c in cases}) == len(cases)
    sources = {}
    for version, folder in corpus["versions"].items():
        paths = git("ls-tree", "-r", "--name-only", BASE, bench + folder).decode().splitlines()
        sources[version] = [(BASE, p) for p in paths if p.endswith(".java")]
    src = "lib/tests/fixtures/"
    sources["conformance"] = [(FLAGS, "lib/tests/conformance/conformance/Conformance.java")]
    sources["failures"] = [
        (BASE, src + "values/ValuesRunner.java"),
        (VALUES, src + "values/values/Operations.java"),
        (BASE, src + "claims/claims/Effects.java"),
        (PATHS, src + "claims/claims/Later.java"),
        (PATHS, src + "claims/claims/OneThread.java"),
        (BASE, src + "loops/loops/Rounds.java"),
        (BASE, src + "loops/loops/Table.java"),
        (PATHS, src + "loops/loops/Cursors.java"),
        (BASE, "examples/382-refined-default-dispatch/adapter/DefaultDispatch.java"),
    ]
    dest.mkdir(parents=True, exist_ok=True)
    for side in ("old", "new"):
        directory = src + f"function-countermodels/{side}/app"
        paths = git("ls-tree", "-r", "--name-only", BASE, directory).decode().splitlines()
        sources[f"function-{side}"] = [(BASE, p) for p in paths if p.endswith(".java")]
    sources["slips"] = []
    hashes = {}
    with tempfile.TemporaryDirectory() as tmp:
        for group, files in sources.items():
            root = Path(tmp) / group
            classes = root / "classes"
            classes.mkdir(parents=True)
            inputs = []
            for tree, name in files:
                path = root / Path(name).name
                path.write_bytes(read(tree, name))
                inputs.append(path)
            compile_java = ["javac", "-J-Xmx256m", "-g", "-parameters", "-proc:none", "-d", classes]
            if group.startswith("function-"):
                compile_java += ["--release", "21", "-nowarn"]
            if group == "slips":
                subprocess.run([*compile_java, OUTPUT / "Slips.java"], check=True)
                # Binary evolution. The receiver inherited a unique default at
                # compile time. Introduce an unrelated one after compilation.
                right = root / "Right.java"
                right.write_text("interface Right { default int side() { return 2; } }\n")
                inputs.append(right)
            subprocess.run([*compile_java, *inputs], check=True)
            jar = dest / (group + ".jar")
            with zipfile.ZipFile(jar, "w") as archive:
                for path in sorted(classes.rglob("*.class")):
                    archive.writestr(zipfile.ZipInfo(path.relative_to(classes).as_posix()), path.read_bytes(), zipfile.ZIP_DEFLATED)
            hashes[group] = hashlib.sha256(jar.read_bytes()).hexdigest()

    # function_countermodels.rs. The two handlers return different numbers
    # for a length that a JVM cannot allocate. Never accept an equivalence proof.
    outputs = []
    for side in ("old", "new"):
        cp = f"{dest / 'failures.jar'}:{dest / f'function-{side}.jar'}"
        result = subprocess.run(["java", "-Xmx128m", "-cp", cp, "ValuesRunner"],
                                input="app.Entry exhausted 2147483647\n", text=True,
                                stdout=subprocess.PIPE, check=True)
        outputs.append(result.stdout.strip())
    if outputs != ["int -1", "int -2"]:
        raise ValueError(f"unexpected handler results {outputs}")
    # Ordinary regression replay can take a different path if javac is
    # absent. Keep the actual comparison class generated by the live test.
    pair = OUTPUT / "pair-exhausted.jar"
    if dest.resolve() != OUTPUT.resolve():
        shutil.copyfile(pair, dest / pair.name)
    hashes["pair-exhausted"] = hashlib.sha256(pair.read_bytes()).hexdigest()
    with zipfile.ZipFile(pair) as recorded, zipfile.ZipFile(dest / "function-new.jar") as current:
        for name in ("app/Entry.class", "app/Shared.class"):
            if recorded.read(name) != current.read(name):
                raise ValueError(f"the saved pair needs refreshing for {name}")
    probes = "".join(f"RegressionPair agree {k}\n" for k in [0, 1, 2147483647])
    result = subprocess.run(["java", "-Xmx128m", "-cp", f"{pair}:{dest / 'failures.jar'}", "ValuesRunner"],
                            input=probes, text=True, stdout=subprocess.PIPE, check=True)
    if result.stdout.splitlines() != ["bool true", "bool true", "bool false"]:
        raise ValueError("the comparison class lost its JVM counterexample")
    cases.append(dict(id="function/exhausted", kind="property", target="RegressionPair#agree",
                      classes="pair-exhausted", assume="k >= 0", **{"assert": "result"}, throws=[],
                      expected="violation", witness=[2147483647], observed=outputs))
    calls = [{"target": target, "args": args} for target, inputs in CALLS.items() for args in inputs]
    lines = "".join(c["target"].replace("#", " ") + " " + " ".join(map(str, c["args"])) + "\n" for c in calls)
    cp = ":".join(str(dest / f"{g}.jar") for g in ("failures", "conformance", "slips"))
    domain = [(length, index) for length in range(5) for index in range(-1, 6)]
    lines += "".join(f"Slips storesAt {length} {index}\n" for length, index in domain)
    lines += "Slips conflict\n"
    answers = subprocess.run(["java", "-Xmx128m", "-cp", cp, "ValuesRunner"], input=lines, text=True,
                             stdout=subprocess.PIPE, check=True).stdout.splitlines()
    conflict = answers.pop()
    if conflict != "throws java.lang.IncompatibleClassChangeError":
        raise ValueError(f"Competing defaults gave {conflict}")
    for (length, index), answer in zip(domain, answers[len(calls):], strict=True):
        expect = f"int {length}" if 0 <= index < length else "throws java.lang.ArrayIndexOutOfBoundsException"
        if answer != expect:
            raise ValueError(f"storesAt({length}, {index}) gave {answer}")
    cases.append(dict(id="slips/storesAt/1", kind="property", classes="slips", target="Slips#storesAt",
                      assume="0 <= length && length <= 4 && -1 <= index && index <= 5",
                      throws=["java.lang.ArrayIndexOutOfBoundsException when index < 0 || index >= length"],
                      **{"assert": "result == length"}, expected="verified", basis="35 JVM calls cover the stated domain"))
    for c, answer in zip(calls, answers[:len(calls)], strict=True):
        c["expected"] = answer
        # Coverage gaps on the original line. Keep the JVM result as the
        # oracle, even when one or both native consumers lack the operation.
        if c["target"] == "values.Operations#unitsInLongBuffer" and answer.startswith("throws "):
            c["gap"] = "String.getChars"
        elif c["target"] == "claims.Later#keepsInitialInLoop":
            c["gap"] = "ThreadLocal"
        elif c["target"] == "claims.OneThread#ints":
            c["gap"] = "AtomicInteger"
        if c["target"] == "loops.Table#plain":
            c["unwind"] = 65  # Table.fill writes cells 62 through 126 inclusive.
    sample_methods(calls, cp, dest / "samples.jar")
    hashes["samples"] = hashlib.sha256((dest / "samples.jar").read_bytes()).hexdigest()
    saved = dict(classes=hashes, cases=cases, calls=calls, conflict=conflict)
    (dest / "cases.json").write_text(json.dumps(saved, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(cases)} claims, {len(calls)} concrete JVM results and one default conflict")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", type=Path)
    parser.add_argument("--out", default=OUTPUT, type=Path)
    args = parser.parse_args()
    record(args.repo, args.out)
