"""Source and archive checks for Spring Boot #52994 (V05) and #52925 (V06). No class under review is run.

They answer what a finite JVM row cannot: whether the two sides of a case hold the same program at all.

    python3 verification/experiments/boot-v05-v06-servlet-tomcat/source_checks.py

reads the archives setup kept, by the digests in its receipts, and both pinned trees from the local mirror. It writes
source-checks.json beside itself. Each comparison also runs on an altered copy that it has to reject."""
import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import classpath  # noqa: E402

MIRROR = Path.home() / ".cache/in-the-loop/git-mirrors/spring-boot.git"
PRODUCED = Path.home() / ".cache/in-the-loop/readiness/produced"
RECEIPTS = ROOT / "verification/readiness/receipts"
V05 = {"parent": "494e3a1ae58f14d1956cf131752bf0d1a102c9fa", "fix": "7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c",
       "receipt": "fc00a6d281e6f0066124cb381aa6f6f1544377cf9158eb63d8b174ffa75d92fc", "scope": "runtime",
       "modules": ["core/spring-boot-test", "core/spring-boot-autoconfigure", "module/spring-boot-graphql",
                   "module/spring-boot-freemarker", "module/spring-boot-web-server"]}
V06 = {"parent": "685e40924f3df4340d4e2e868baa8b39e245e090", "fix": "891261b19b118605bb91bd5d279c21392ed0beb8",
       "receipt": "d5fd21a4541f308b3b8c6e1d7681e67249db47c5d9428530ee9f939bc3d49506", "scope": "testRuntimeClasspath",
       "modules": ["module/spring-boot-tomcat"]}
CUSTOMIZER = "org/springframework/boot/tomcat/autoconfigure/TomcatWebServerFactoryCustomizer.class"
CHECKSTYLE = "config/checkstyle/checkstyle.xml"
# The pull request's commit message gives the expression its author replaced with.
AUTHORS_PATTERN = r"(\[\] \w+ =) new \w+(\<.+\>)?\[\]"
CONVENTIONS = "buildSrc/src/main/java/org/springframework/boot/build/JavaConventions.java"
TOKEN = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*[\s\S]*?\*/|[\w$]+|\S')


def git(*args):
    return subprocess.run(["git", "-C", str(MIRROR), *args], check=True, capture_output=True, text=True).stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archives(case):
    """The case's own archives on both sides, each opened only if its bytes have the receipt's digest."""
    receipt = json.loads((RECEIPTS / f"{case['receipt']}.json").read_text())
    sides = classpath.written(receipt, case["modules"], without=[], scope_name=case["scope"])["sides"]
    out = {}
    for side, rows in sides.items():
        for row in rows:
            if row["kind"] == "module":
                continue
            name = Path(row["file"]).name
            held = next((p for p in PRODUCED.glob(f"*/{side}/{name}") if sha(p.read_bytes()) == row["sha256"]), None)
            if held is None:
                raise SystemExit(f"{side} {name}: no archive on this machine has the receipt's digest")
            with zipfile.ZipFile(held) as z:
                out.setdefault(name, {})[side] = {"kind": row["kind"], "sha256": row["sha256"], "members": {i.filename: z.read(i) for i in z.infolist()}}
    entries = {side: [(Path(r["file"]).name, r["sha256"]) for r in rows] for side, rows in sides.items()}
    differing = [a[0] for a, b in zip(entries["fix"], entries["parent"], strict=True) if a != b]
    return out, len(entries["fix"]), differing


def without_line_numbers(data):
    """The class file with each source line in a LineNumberTable set to zero, and how many entries that was."""
    data, count, at = bytearray(data), 0, 8
    u2 = lambda i: int.from_bytes(data[i:i + 2])
    u4 = lambda i: int.from_bytes(data[i:i + 4])
    texts, index, total = {}, 1, u2(at)
    at += 2
    while index < total:
        tag = data[at]
        if tag == 1:
            texts[index] = bytes(data[at + 3:at + 3 + u2(at + 1)])
            at += 3 + u2(at + 1)
        else:
            at += {3: 5, 4: 5, 5: 9, 6: 9, 7: 3, 8: 3, 9: 5, 10: 5, 11: 5, 12: 5, 15: 4, 16: 3, 17: 5, 18: 5, 19: 3, 20: 3}[tag]
        index += 2 if tag in (5, 6) else 1

    def attributes(at):
        nonlocal count
        number, at = u2(at), at + 2
        for _ in range(number):
            name, body, end = texts[u2(at)], at + 6, at + 6 + u4(at + 2)
            if name == b"Code":
                code_end = body + 8 + u4(body + 4)
                inner = attributes(code_end + 2 + 8 * u2(code_end))
                assert inner == end
            elif name == b"LineNumberTable":
                for entry in range(u2(body)):
                    data[body + 4 + 4 * entry:body + 6 + 4 * entry] = b"\0\0"
                    count += 1
            at = end
        return at

    at += 6
    at += 2 + 2 * u2(at)
    for _ in range(2):
        number, at = u2(at), at + 2
        for _ in range(number):
            at = attributes(at + 6)
    if attributes(at) != len(data):
        raise SystemExit("the class file was not read to its end")
    return bytes(data), count


def rewrites(before, after):
    """How often `T[] name = new T[] {` became `T[] name = {`, if that is the only difference between two Java texts."""
    a, b, i, j, found = TOKEN.findall(before), TOKEN.findall(after), 0, 0, []
    while i < len(a) or j < len(b):
        if i < len(a) and j < len(b) and a[i] == b[j]:
            i, j = i + 1, j + 1
            continue
        if i >= len(a) or a[i] != "new" or a[i - 1] != "=" or j >= len(b) or b[j] != "{":
            return None
        end = a.index("{", i)
        created = a[i + 1:end]
        if created[-2:] != ["[", "]"] or a[i - 2 - len(created):i - 2] != created:
            return None
        found.append(a[i - 2])
        i = end
    return found


def added_rule(rev_before, rev_after):
    """The one Checkstyle module the landing adds, and the messages it changes."""
    def modules(rev):
        text = git("show", f"{rev}:{CHECKSTYLE}")
        return [{p.get("name"): p.get("value") for p in m.findall("property")} for m in ET.fromstring(text).iter("module") if m.get("name", "").endswith("RegexpSinglelineJavaCheck")]
    before, after = modules(rev_before), modules(rev_after)
    formats = {m["format"] for m in before}
    new = [m for m in after if m["format"] not in formats]
    reworded = [[o["message"], n["message"]] for o in before for n in after if o["format"] == n["format"] and o["message"] != n["message"]]
    assert len(new) == 1 and len(after) == len(before) + 1
    return new[0], reworded


def hits(rev, pattern):
    done = subprocess.run(["git", "-C", str(MIRROR), "grep", "-n", "-P", "-e", pattern, rev, "--", "*.java"], capture_output=True, text=True)
    if done.returncode > 1:
        raise SystemExit(done.stderr)
    return [line.split(":", 3)[1] for line in done.stdout.splitlines()]


def v05():
    jars, entries, differing = archives(V05)
    before, after = V05["parent"], V05["fix"]
    changed = git("diff", "--name-only", before, after).split()
    java = [p for p in changed if p.endswith(".java")]
    files, other = {}, []
    for path in java:
        found = rewrites(git("show", f"{before}:{path}"), git("show", f"{after}:{path}"))
        if found is None:
            other.append(path)
        else:
            files[path] = found
    mock = "core/spring-boot-test/src/main/java/org/springframework/boot/test/mock/web/SpringBootMockServletContext.java"
    old, new = git("show", f"{before}:{mock}"), git("show", f"{after}:{mock}")
    swapped = new.replace('"classpath:resources", "classpath:static"', '"classpath:static", "classpath:resources"')
    assert swapped != new
    rule, reworded = added_rule(before, after)
    matched = {side: hits(V05[side], rule["format"]) for side in ("parent", "fix")}
    authors = {side: hits(V05[side], AUTHORS_PATTERN) for side in ("parent", "fix")}
    assert AUTHORS_PATTERN in git("log", "-1", "--format=%B", f"{after}^2")
    own = ["buildSrc/config/checkstyle/checkstyle.xml", "gradle/plugins/config/checkstyle/checkstyle.xml"]
    conventions = {side: "checkstyle.getConfigDirectory().set(project.getRootProject().file(\"config/checkstyle\"));" in git("show", f"{V05[side]}:{CONVENTIONS}")
                   for side in ("parent", "fix")}
    sample = {"plain": "String[] a = new String[] { \"x\" };", "generic": "Class<?>[] a = new Class<?>[] { String.class };",
              "sized": "byte[] a = new byte[16];", "assignment": "a = new String[] { \"x\" };"}
    main = [p for p in java if "/src/main/" in p]
    return {
        "archives": {"launchEntriesPerSide": entries, "differingEntries": differing, "ownAndSiblingArchives": len(jars),
                     "changedModules": {n: s["fix"]["sha256"] for n, s in jars.items() if s["fix"]["kind"] == "own"}},
        "rewrite": {"changedFiles": len(changed), "javaFiles": len(java), "mainJavaFiles": len(main),
                    "onlyTheRewrite": len(files), "arrays": sum(map(len, files.values())), "arraysInMainFiles": sum(len(files[p]) for p in main if p in files),
                    "otherwiseChanged": other, "files": files,
                    "mainFilesOutsideTheKeptModules": [p for p in main if not p.startswith(tuple(m + "/" for m in V05["modules"]))]},
        "rewriteControl": {"change": "resources and static swapped in the landed text", "accepted": rewrites(old, swapped) is not None},
        "checkstyle": {"addedRule": rule, "rewordedMessages": reworded, "consumer": CONVENTIONS, "consumerReadsTheFile": conventions,
                       "buildsWithTheirOwnFile": {p: git("rev-parse", f"{before}:{p}").strip() == git("rev-parse", f"{after}:{p}").strip() for p in own},
                       "matches": {side: {"lines": len(paths), "files": len(set(paths))} for side, paths in matched.items()},
                       "authorsPattern": {"format": AUTHORS_PATTERN,
                                          "matches": {side: {"lines": len(paths), "files": len(set(paths))} for side, paths in authors.items()},
                                          "matchesEveryChangedJavaFileOnTheParent": set(authors["parent"]) == set(java)},
                       "changedJavaFilesWithoutAMatchOnTheParent": sorted(set(java) - set(matched["parent"])),
                       "matchedFilesTheLandingLeaves": sorted(set(matched["parent"]) - set(java)),
                       "patternOnSamples": {k: bool(re.search(rule["format"], v)) for k, v in sample.items()}},
    }


def v06():
    jars, entries, differing = archives(V06)
    (name, sides), = [(n, s) for n, s in jars.items() if s["fix"]["kind"] == "own"]
    fix, parent = sides["fix"]["members"], sides["parent"]["members"]
    changed = sorted(m for m in fix.keys() | parent.keys() if fix.get(m) != parent.get(m))
    (a, lines), (b, other) = without_line_numbers(parent[CUSTOMIZER]), without_line_numbers(fix[CUSTOMIZER])
    # Swapping two setter names of equal length in the constant pool is the fault the rows look for.
    altered = fix[CUSTOMIZER].replace(b"setMaxThreads", b"setSwappedXXX")
    assert altered != fix[CUSTOMIZER]
    return {
        "archives": {"launchEntriesPerSide": entries, "differingEntries": differing, "archive": name, "members": [len(parent), len(fix)], "changedMembers": changed},
        "class": {"parentSha256": sha(parent[CUSTOMIZER]), "fixSha256": sha(fix[CUSTOMIZER]), "lineNumberEntries": [lines, other],
                  "withoutLineNumbersSha256": {"parent": sha(a), "fix": sha(b)}, "equalApartFromLineNumbers": a == b},
        "classControl": {"change": "one setter name replaced in the landed class", "accepted": without_line_numbers(altered)[0] == a},
    }


if __name__ == "__main__":
    result = {"schema": "boot-v05-v06-source-checks/v1", "V05": v05(), "V06": v06()}
    (HERE / "source-checks.json").write_text(json.dumps(result, indent=1) + "\n")
    brief = json.loads(json.dumps(result))
    brief["V05"]["rewrite"].pop("files")
    print(json.dumps(brief, indent=1))
