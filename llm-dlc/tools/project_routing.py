"""Classify an exact Git tree difference before the Proof Workflow chooses its work."""
from __future__ import annotations

import hashlib
import difflib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import xml.etree.ElementTree as ET

import project_pr
from project_pr import antora_descriptor, maven_test_input

# A file over the inspection budget still has a place, both blob IDs and an explicit stop.
MAX_BLOB = 1024 * 1024
ZERO = "0" * 40

# The lexer recognizes literals before comments and preserves operator/word boundaries.
# Unicode escapes are translated before Java tokenization. Decline the shortcut for those and text blocks.
JAVA = re.compile(r'''//[^\r\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*'|[ \t\r\n\f]+|[^/"'\s]+|.''')
SUBJECTS = {
    "documentation": ("API readers", "pinned-source", "scope", "changed source blobs"),
    "repository-test": ("upstream test authors", "pinned-source", "scope", "test invocation or oracle in the pinned blobs"),
    "ci-build": ("build and CI users", "artifact-check", "focused", "pinned configuration and its reader"),
    "workflow-reference": ("GitHub Actions runner", "pinned-source", "scope", "workflow blobs and the before and after action references"),
    "repository-metadata": ("Git users of the checkout", "pinned-source", "scope", "changed repository metadata"),
    "benchmark": ("JMH benchmark runner", "benchmark", "focused", "both benchmark profiles, original library and a registered measurement protocol"),
    "runtime-deployment": ("downstream JVM users of the published artifact", "artifact-check", "build-proof",
                           "the published artifacts, their ordered runtime classpath and an independent caller control"),
    "shipped-resource": ("consumers of the packaged resource", "artifact-check", "focused", "packaged resource and its reader"),
    "published-test-tooling": ("downstream suite authors", "artifact-check", "focused", "published tester, shared generator and consumer"),
    "shipped-runtime": ("callers of the shipped API", "original-jvm", "build-proof", "original module, ordered dependencies and observation JVM"),
    "unresolved": ("unknown", "unknown", "open", "complete pinned source or packaging evidence"),
}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def java_without_comments(data):
    if not data or r"\u" in data or '"""' in data:
        return None
    # Replacing a comment with whitespace preserves the separation between adjacent Java tokens.
    result = []
    for token in JAVA.findall(data):
        if token.startswith(("/*", "//")) or token.isspace():
            if result and result[-1] != " ":
                result.append(" ")
        else:
            result.append(token)
    return "".join(result).strip()


def git(mirror, *args, required=True):
    proc = subprocess.run(["git", "--no-replace-objects", "--git-dir", str(mirror), *args],
                          capture_output=True, timeout=30)
    if proc.returncode and required:
        raise project_pr.Problem(f"read the pinned Git {args[0]} objects in the project mirror")
    return proc.stdout if not proc.returncode else None


def mirror_for(pair):
    owner, repo, _ = project_pr.identity(pair["url"])
    base = Path.home() / ".cache/in-the-loop/git-mirrors"
    for mirror in (base / owner / (repo + ".git"), base / (repo + ".git")):
        if mirror.is_dir():
            remote = git(mirror, "config", "--get", "remote.origin.url", required=False) or b""
            if remote.decode().strip().lower().removesuffix(".git").rstrip("/") == f"https://github.com/{owner}/{repo}":
                return mirror
    return None


def tree_packet(pair, mirror):
    """Only source objects at the two named commits enter this packet. No project review or history input."""
    revisions = {side: project_pr.sha(pair[key], key) for side, key in (("parent", "before"), ("fix", "after"))}
    packet = {"url": pair["url"], "revisions": revisions, "files": [], "trees": {}, "packaging": {}}
    if mirror is None:
        packet["unknown"] = "Pin the two Git trees in the project's source mirror and classify their complete difference."
        return packet
    before, after = revisions.values()
    for side, rev in revisions.items():
        tree = git(mirror, "rev-parse", "--verify", rev + "^{tree}", required=False)
        if not tree:
            packet["unknown"] = f"Pin the missing {side} tree at {rev} and read its complete difference."
            return packet
        packet["trees"][side] = tree.decode().strip()
    delta = git(mirror, "diff-tree", "-r", "--no-commit-id", "--no-ext-diff", "--raw", "-z", "--no-abbrev",
                "--find-renames", before, after, "--").split(b"\0")
    fields = iter(delta[:-1])
    blobs = {}
    def read(oid):
        if oid not in blobs:
            size = int(git(mirror, "cat-file", "-s", oid))
            data = git(mirror, "cat-file", "blob", oid) if size <= MAX_BLOB else None
            try:
                blobs[oid] = data.decode("utf-8") if data is not None and b"\0" not in data else None
            except UnicodeDecodeError:
                blobs[oid] = None
        return blobs[oid]
    for header in fields:
        old_mode, new_mode, old_oid, new_oid, status = header.decode().removeprefix(":").split()
        old_path = next(fields).decode("utf-8", "surrogateescape")
        new_path = next(fields).decode("utf-8", "surrogateescape") if status.startswith(("R", "C")) else old_path
        row = {"status": status, "parent": None, "fix": None}
        for side, path, oid, mode in (("parent", old_path, old_oid, old_mode), ("fix", new_path, new_oid, new_mode)):
            if oid == ZERO:
                continue
            item = row[side] = {"path": path, "blob": oid, "mode": mode}
            if mode not in ("100644", "100755"):
                continue
            item["text"] = read(oid)
            if descriptor := antora_descriptor(path):
                key = side + ":" + descriptor
                if key not in packet["packaging"]:
                    entry = git(mirror, "ls-tree", "-z", revisions[side], "--", descriptor)
                    match = re.match(rb"100644 blob ([0-9a-f]{40})\t", entry)
                    packet["packaging"][key] = None
                    if match:
                        ref = match[1].decode()
                        packet["packaging"][key] = {"path": descriptor, "blob": ref, "text": read(ref)}
                if packet["packaging"][key]:
                    item["antora"] = key
            if not path.endswith(".java") and not maven_test_input(path):
                continue
            for directory in PurePosixPath(path).parents:
                manifest = str(directory / "pom.xml")
                key = side + ":" + manifest
                if key not in packet["packaging"]:
                    found = git(mirror, "rev-parse", "--verify", revisions[side] + ":" + manifest, required=False)
                    packet["packaging"][key] = None
                    if found:
                        pom = found.decode().strip()
                        packet["packaging"][key] = {"path": manifest, "blob": pom, "text": read(pom)}
                if packet["packaging"][key]:
                    item["pom"] = key
                    break
        packet["files"].append(row)
    return packet


def test_archives(pom):
    """A direct test-jar execution nominates an archive. Conditional or filtered output needs its inventory."""
    archives = set()
    uncertain = False
    direct = pom.findall("{*}build/{*}plugins/{*}plugin")
    optional = pom.findall("{*}build/{*}pluginManagement/{*}plugins/{*}plugin")
    for profile in pom.findall("{*}profiles/{*}profile/{*}build"):
        optional.extend(profile.findall("{*}plugins/{*}plugin"))
        optional.extend(profile.findall("{*}pluginManagement/{*}plugins/{*}plugin"))
    for plugin in direct + optional:
        if (plugin.findtext("{*}artifactId") != "maven-jar-plugin"
                or plugin.findtext("{*}groupId", "org.apache.maven.plugins") != "org.apache.maven.plugins"):
            continue
        for execution in plugin.findall("{*}executions/{*}execution"):
            if "test-jar" not in [g.text for g in execution.findall("{*}goals/{*}goal")]:
                continue
            options = {tag.tag.rsplit("}", 1)[-1]: (tag.text or "").strip() for node in (plugin, execution)
                       for tag in node.findall("{*}configuration/*")}
            if options.get("attach") == "false" or options.get("skip") == "true" or execution.findtext("{*}phase") == "none":
                continue
            classifier = options.get("classifier", "tests")
            if (plugin not in direct or options.get("attach", "true") != "true" or options.get("skip", "false") != "false"
                    or not re.fullmatch(r"[A-Za-z0-9_.-]+", classifier)
                    or options.keys() & {"includes", "excludes", "testClassesDirectory"}):
                uncertain = True
            else:
                archives.add(classifier)
    if uncertain or len(archives) > 1:
        return {"testArchiveUnresolved": True}
    return {"testArchive": archives.pop()} if archives else {}


def pom_artifact(manifest, test_input=False):
    if manifest and manifest.get("text"):
        try:
            node = ET.fromstring(manifest["text"])
            artifact = node.findtext("{*}artifactId")
            if artifact:
                return {"id": artifact, "type": node.findtext("{*}packaging") or "jar",
                        "path": manifest["path"], "blob": manifest["blob"], **(test_archives(node) if test_input else {})}
        except ET.ParseError:
            pass
    return None


def subject(item, both_comments, packaging, component=None):
    path = PurePosixPath(item["path"])
    parts = [p.lower() for p in path.parts]
    name = parts[-1]
    if item["mode"] not in ("100644", "100755"):
        return "unresolved", "Resolve the changed link, file mode or submodule in its deployed context."
    if item.get("text") is None:
        return "unresolved", "Inspect the complete binary or oversized blob and its packaging."
    if name == ".gitignore" and not any(p in parts for p in ("resources", "fixtures", "test")):
        return "repository-metadata", "Git reads this checkout's ignore patterns."
    if maven_test_input(item["path"]) and item.get("pom"):
        if not packaging or packaging.get("testArchiveUnresolved"):
            return "unresolved", "Inspect the effective Maven test packaging and the artifact member inventory for this file."
        if packaging.get("testArchive"):
            return "published-test-tooling", "The declaring POM binds the test-jar goal to package test classes and resources."
    if any(parts[i:i+2] in (["src", "test"], ["src", "testfixtures"], ["src", "integrationtest"])
           for i in range(len(parts)-1)) or any(p.endswith("-tests") for p in parts[:-1]):
        return "repository-test", "The changed file is an upstream test source or fixture."
    if any(parts[i:i+3] == ["src", "main", "resources"] for i in range(len(parts)-2)):
        return "shipped-resource", "The main source set packages this resource for application consumers."
    if ".github" in parts and "workflows" in parts or name in ("pom.xml", "gradlew", "mvnw") or name.endswith((".gradle", ".gradle.kts")):
        return "ci-build", "The changed input is consumed by a workflow or build system."
    if both_comments:
        return "documentation", "The complete Java sources have identical code after lexing comments."
    if (component and component["path"] == antora_descriptor(item["path"]) and
            re.search(r"^name:[ \t]+[\w.-]+[ \t]*$", component.get("text") or "", re.M) and
            item["mode"] == "100644" and not item["text"].startswith("#!")):
        return "documentation", "The pinned Antora component publishes this AsciiDoc page or partial."
    prose = name.endswith((".md", ".rst", ".adoc"))
    named_document = name.split(".", 1)[0] in ("readme", "changes", "changelog") and (
        "." not in name or prose or name.endswith(".txt"))
    release_note = (
        ("release-notes" in parts[:-1] and (name == "credits" or name == "version" or name.startswith(("credits-", "version-"))))
        or (len(parts) >= 3 and parts[-3:] == ["src", "changes", "changes.xml"])
        or (len(parts) >= 3 and any(parts[i:i+2] == ["src", "changelog"] for i in range(len(parts) - 2)) and name.endswith(".xml"))
        or (len(parts) >= 3 and parts[-3:] == ["docsrc", "html", "changelog.html"])
    )
    if named_document or release_note or prose and ("docs" in parts or len(parts) == 1):
        if item["mode"] == "100755" or item["text"].startswith("#!"):
            return "unresolved", "Check how the executable document is invoked before concluding source-only scope."
        return "documentation", ("The changed top-level document is read as project documentation."
                                 if len(parts) == 1 and not named_document and not release_note
                                 else "The changed release note or changelog is read as project documentation." if release_note
                                 else "The changed document is read as project documentation.")
    if name.endswith(".java") and "src" in parts:
        if packaging and packaging["type"] in ("jar", "bundle") and re.search(r"(?:^|-)(?:testlib|testkit|test-kit)(?:-|$)", packaging["id"]):
            return "published-test-tooling", "The declaring Maven module packages these main sources as a test library."
        if packaging or "main" in parts or "java" in parts:
            return "shipped-runtime", "The changed Java source belongs to the module's main implementation."
    return "unresolved", "Identify this file's consumer from the pinned packaging or a built artifact."


def maven_runtime_inputs(text):
    """Direct production dependencies and service merging declared in the module's own build."""
    try:
        pom = ET.fromstring(text or "")
    except ET.ParseError:
        return None
    if pom.tag.rsplit("}", 1)[-1] != "project":
        return None
    dependencies = set()
    for dep in pom.findall("{*}dependencies/{*}dependency"):
        scope = dep.findtext("{*}scope", "compile").strip()
        if scope in ("compile", "runtime") and dep.findtext("{*}optional", "false").strip() == "false":
            dependencies.add(tuple(dep.findtext("{*}" + k, "").strip() for k in
                                   ("groupId", "artifactId", "type", "classifier", "version")) + (scope,))
    mergers = set()
    for plugin in pom.findall("{*}build/{*}plugins/{*}plugin"):
        if (plugin.findtext("{*}artifactId") != "maven-shade-plugin"
                or plugin.findtext("{*}groupId", "org.apache.maven.plugins") != "org.apache.maven.plugins"):
            continue
        for config in [plugin, *plugin.findall("{*}executions/{*}execution")]:
            if config is not plugin and (config.findtext("{*}phase") == "none" or
                    "shade" not in [g.text for g in config.findall("{*}goals/{*}goal")]):
                continue
            for transformer in config.findall("{*}configuration/{*}transformers/{*}transformer"):
                if transformer.get("implementation") == "org.apache.maven.plugins.shade.resource.ServicesResourceTransformer":
                    mergers.add(config.findtext("{*}id", "plugin configuration"))
    return dependencies, mergers


def consumer_checks(old, new):
    """Nominate observations from a change to packaging. Actual class origin must still be measured."""
    if not old or not new or old["path"] != new["path"] or PurePosixPath(old["path"]).name != "pom.xml":
        return []
    before, after = (maven_runtime_inputs(i.get("text")) for i in (old, new))
    if before is None or after is None:
        return []
    checks = []
    if before[1] != after[1]:
        checks.append("Read the shipped service descriptor, enumerate and instantiate its provider from the "
                      "bundle, check its defining archive and load an unchanged provider from the same bundle.")
    if before[0] != after[0]:
        modules = sorted({f"{dep[0]}:{dep[1]}" for dep in before[0] ^ after[0]})
        checks.append("Resolve the published module as a downstream consumer. Identify the loaded class and "
                      "defining archive for " + ", ".join(modules) + " and exercise an unchanged public operation.")
    return checks


def benchmark_source(item, manifest):
    text = item.get("text") or ""
    if not manifest or not manifest.get("text") or not re.search(r"@(?:org\.openjdk\.jmh\.annotations\.)?Benchmark\b", text):
        return False
    if "org.openjdk.jmh.annotations" not in text:
        return False
    try:
        pom = ET.fromstring(manifest["text"])
    except ET.ParseError:
        return False
    return any(d.findtext("{*}groupId") == "org.openjdk.jmh" and d.findtext("{*}artifactId") == "jmh-core"
               for d in pom.findall("{*}dependencies/{*}dependency"))


def workflow_references(old, new):
    if (not old or not new or old["path"] != new["path"] or old["mode"] != new["mode"]
            or not re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", new["path"])
            or not old.get("text") or not new.get("text")):
        return []
    before, after = old["text"].splitlines(), new["text"].splitlines()
    if len(before) != len(after):
        return []
    changes = []
    uses = re.compile(r"(\s*(?:-\s+)?uses:\s*)([\w.-]+/[\w./-]+)@([\w./-]+)(?:[ \t]+#.*|[ \t]*)")
    for index, (left, right) in enumerate(zip(before, after)):
        if left == right:
            continue
        a, b = uses.fullmatch(left), uses.fullmatch(right)
        if not a or not b or (a[1], a[2]) != (b[1], b[2]) or a[3] == b[3]:
            return []
        changes.append({"path": new["path"], "line": index + 1, "action": a[2], "parent": a[3], "fix": b[3]})
    if not changes:
        return []
    try:
        import yaml
    except ImportError:
        return []
    def mapping(node):
        if not isinstance(node, yaml.MappingNode):
            return {}
        fields = {k.value: v for k, v in node.value if isinstance(k, yaml.ScalarNode)}
        return fields if len(fields) == len(node.value) else {}
    try:
        for item, side in ((old, "parent"), (new, "fix")):
            doc = mapping(yaml.compose(item["text"], Loader=yaml.BaseLoader))
            lines = {}
            for job in mapping(doc.get("jobs")).values():
                fields = mapping(job)
                steps = fields.get("steps")
                calls = [fields.get("uses"), *(mapping(s).get("uses") for s in (steps.value if isinstance(steps, yaml.SequenceNode) else []))]
                for call in calls:
                    if isinstance(call, yaml.ScalarNode):
                        lines[call.start_mark.line + 1] = call.value
            if any(lines.get(c["line"]) != c["action"] + "@" + c[side] for c in changes):
                return []
    except (yaml.YAMLError, RecursionError):
        return []
    return changes


def source_observations(old, new, kind, manifest, comments):
    if not old or not new or old["path"] != new["path"] or not old.get("text") or not new.get("text"):
        return []
    if kind == "documentation" and comments:
        return [{"observation": "identical Java tokens outside comments", "path": new["path"],
                 "scope": "source or Javadoc example; execution of a snippet needs a separate check"}]
    if kind == "documentation" and PurePosixPath(new["path"]).name.lower().startswith("readme"):
        tag = re.compile(r"<version>([\w.-]+)</version>")
        if tag.sub("<version/>", old["text"]) != tag.sub("<version/>", new["text"]):
            return []
        changes = []
        for a, b in zip(tag.findall(old["text"]), tag.findall(new["text"])):
            if a != b:
                changes.append({"observation": "Maven version in the published instructions", "path": new["path"],
                                "parent": a, "fix": b, "control": "all text outside version values agrees"})
        return changes
    if kind != "repository-test" or not new["path"].endswith(".java") or "org.junit.jupiter.api.Test" not in new["text"]:
        return []
    a, b = old["text"].splitlines(), new["text"].splitlines()
    methods = []
    for op, _, _, begin, end in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op != "insert" or end - begin != 1 or b[begin].strip() != "@Test":
            return []
        method = re.search(r"\bvoid\s+([A-Za-z_$][\w$]*)\s*\(", "\n".join(b[end:end+3]))
        if not method:
            return []
        methods.append(method[1])
    if not methods:
        return []
    return [{"observation": "JUnit Jupiter discovery annotations added", "methods": methods, "path": new["path"],
             "control": "the method bodies and all other source lines agree",
             "declaringPom": (manifest or {}).get("blob"),
             "packaging": ("the declaring module has no active test archive for this source; verify inherited or external attachments"
                           if manifest else "inspect the effective test packaging")}]


def classify(packet, *, audit=False):
    rows = {}
    for change in packet["files"]:
        old, new = change["parent"], change["fix"]
        checks = consumer_checks(old, new)
        workflow = workflow_references(old, new)
        comments = False
        if (old and new and old["path"] == new["path"] and old["mode"] == new["mode"]
                and old["path"].endswith(".java") and old.get("text") != new.get("text")):
            code = java_without_comments(old.get("text"))
            comments = code is not None and code == java_without_comments(new.get("text"))
        changed_lines = []
        if (old or new)["path"].endswith(".java"):
            before = (old or {}).get("text") or ""
            after = (new or {}).get("text") or ""
            changed_lines = [line[1:] for line in difflib.unified_diff(before.splitlines(), after.splitlines(), n=0)
                             if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))]
        for side, item in (("parent", old), ("fix", new)):
            if not item:
                continue
            manifest = packet["packaging"].get(item.get("pom"))
            pom = pom_artifact(manifest, maven_test_input(item["path"]))
            component = packet["packaging"].get(item.get("antora"))
            kind, why = subject(item, comments, pom, component)
            if kind == "ci-build" and workflow:
                kind, why = "workflow-reference", "Only the versions of the named GitHub Actions changed in the pinned workflow."
            if kind == "shipped-runtime" and benchmark_source(item, manifest):
                kind, why = "benchmark", "The declaring module depends on JMH and this class declares a JMH benchmark."
            if kind == "ci-build" and checks:
                kind, why = "runtime-deployment", "The pinned Maven declarations change the downstream runtime deployment."
            # Preserve both consumers when a rename crosses source sets or a module's packaging changes.
            if old and new and old["mode"] != new["mode"]:
                kind, why = "unresolved", "Determine the effect of the changed Git mode before concluding scope."
            if old and new and old["path"] != new["path"] and kind in ("documentation", "repository-test"):
                kind, why = "unresolved", "Check consumers of the moved path before concluding source-only scope."
            key = (kind, pom["id"] if pom else "")
            if pom and pom.get("testArchive") and kind == "published-test-tooling":
                key += (pom["testArchive"],)
            if key not in rows:
                consumer, method, route, need = SUBJECTS[kind]
                if audit and route == "scope":
                    method, route, need = "artifact-check", "focused", "the requested audit's original implementation and independent oracle"
                rows[key] = {"id": "subject-" + digest(key)[:12], "subject": kind, "consumer": consumer,
                             "relation": "contract-audit" if audit and kind == "documentation" else "intent",
                             "method": method, "decision": route, "minimumInput": need, "rationale": [], "files": []}
            row = rows[key]
            if side == "fix" and (observations := source_observations(old, new, kind, manifest, comments)):
                row.setdefault("sourceChecks", []).extend(observations)
            if workflow and kind == "workflow-reference" and side == "fix":
                row.setdefault("actionReferences", []).extend(workflow)
            if kind == "runtime-deployment":
                row["consumerChecks"] = list(dict.fromkeys(row.get("consumerChecks", []) + checks))
            path = PurePosixPath(item["path"])
            if pom and pom.get("testArchive") and kind == "published-test-tooling":
                row.update(consumer="downstream consumers of the attached test JAR",
                           minimumInput=f"the {pom['id']}:{pom['testArchive']} test JAR, its member inventory and a consumer")
            if manifest and not pom:
                row["packagingToInspect"] = {k: manifest[k] for k in ("path", "blob")}
            if kind == "ci-build" and (path.name == "pom.xml" or path.name.endswith((".gradle", ".gradle.kts"))):
                row.update(method="artifact-check", decision="build-proof",
                           minimumInput="resolved build configuration and packaged artifact for each changed module")
            if kind == "shipped-runtime" and any(re.search(
                    r"\b(synchronized|concurrency|concurrent|atomically|race condition|compareAndSet|"
                    r"putIfAbsent|computeIfPresent|ConcurrentHashMap|ReentrantLock)\b", line, re.I) for line in changed_lines):
                row.update(method="controlled-schedule", minimumInput="original implementation and a registered concurrency invariant")
            if comments and side == "fix":
                changes = difflib.unified_diff(old["text"].splitlines(), new["text"].splitlines(), n=0)
                row["changedDocumentation"] = [line[:600] for line in changes if line.startswith(("+", "-"))
                                               and not line.startswith(("+++", "---"))][:30]
            if why not in row["rationale"]:
                row["rationale"].append(why)
            ref = {k: item[k] for k in ("path", "blob", "mode")}
            if component and kind == "documentation":
                ref["componentDescriptor"] = {k: component[k] for k in ("path", "blob")}
            row["files"].append({"side": side, **ref, "change": change["status"], **({"module": pom} if pom else {})})
    result = list(rows.values())
    unknown = packet.get("unknown") or ("Inspect why these two pinned trees have no changed members." if not result else None)
    decisions = {r["decision"] for r in result}
    if unknown or ("open" in decisions and not decisions.intersection({"focused", "build-proof"})):
        route = "open"
    elif "build-proof" in decisions:
        route = "build-proof"
    elif "focused" in decisions:
        route = "focused"
    else:
        route = "scope"
    for row in result:
        row["question"] = (" ".join(row["consumerChecks"]) if row.get("consumerChecks") else
                           "Which source contract or test invocation changed?" if row["decision"] == "scope" else
                           f"What does the change to {row['subject']} mean for {row['consumer']}?")
    return {"schema": "project-routing/v1", "url": packet["url"], "revisions": packet["revisions"],
            "trees": packet["trees"], "changedFiles": len(packet["files"]) if not packet.get("unknown") else None,
            "complete": not bool(packet.get("unknown")), "rows": result, "decision": route,
            "auditRequested": audit, "decidedBy": "pinned Git tree classifier",
            "firstBlocker": unknown or next((r["rationale"][0] for r in result if r["decision"] == "open"), None),
            "reviseWith": "A complete pinned inventory, evidence of a different consumer, or a separately requested audit."}


def assess(pair, audit=False, get=None):
    packet = tree_packet(pair, mirror_for(pair))
    if packet.get("unknown") and get:
        import project_remote_source
        packet = project_remote_source.inventory(pair, get)
        if not packet.get("unknown"):
            return {**classify(packet, audit=audit), "inventorySource": "GitHub Git trees"}
    return classify(packet, audit=audit)


def checked(directory, pair):
    if "routingSha256" not in pair:
        return None
    decision = json.loads((directory / "routing.json").read_bytes())
    if (digest(decision) != pair["routingSha256"] or decision.get("schema") != "project-routing/v1"
            or decision.get("url") != pair["url"] or decision.get("revisions") != {"parent": pair["before"], "fix": pair["after"]}):
        raise project_pr.Problem("the routing decision differs from its pinned comparison")
    if decision.get("supersedes"):
        prior = json.loads((directory/"routing-before.json").read_bytes())
        correction = json.loads((directory/"routing-correction.json").read_bytes())
        if amend(prior,correction) != decision:
            raise project_pr.Problem("the corrected source decision differs from its registered basis")
    return decision


def behavioral_stop(decision, subject):
    """The frozen subject's first missing prerequisite for an executable question."""
    if decision["decision"] == "open" or not decision["complete"]:
        return decision["firstBlocker"] or "Recover the complete pinned change before qualifying behavioral evidence."
    if not subject:
        return "Bind the question to a classified subject and its evidence method on this comparison."
    if subject["decision"] == "open":
        return subject["rationale"][0]
    if subject["decision"] == "scope":
        return "This subject has a source disposition. Request a separate behavioral audit."
    return None


def source_handoff(directory, pair):
    decision = checked(directory, pair)
    if not decision or decision["decision"] != "scope" or not decision["complete"] or not decision["rows"]:
        raise project_pr.Problem("source completion requires a complete pinned source disposition")
    remote = project_pr.github if decision.get("inventorySource") == "GitHub Git trees" else None
    if remote:
        import project_remote_source
        replay = {**classify(project_remote_source.inventory(pair, remote), audit=decision["auditRequested"]),
                  "inventorySource": "GitHub Git trees"}
    else:
        replay = assess(pair, decision["auditRequested"])
    if decision.get("supersedes"):
        prior = json.loads((directory / "routing-before.json").read_bytes())
        correction = json.loads((directory / "routing-correction.json").read_bytes())
        if replay != prior:
            raise project_pr.Problem("the superseded classification no longer matches the pinned trees")
        replay = amend(prior, correction)
    if replay != decision:
        raise project_pr.Problem("the pinned tree and source blobs do not reproduce the registered scope")
    return {"schema": "project-source-handoff/v1", "url": pair["url"], "revisions": decision["revisions"],
            "assessment": pair.get("assessment"), "routingSha256": pair["routingSha256"],
            "trees": decision["trees"], "tasks": []}


def source_plan(pair, decision):
    return {"schema": "project-review-plan/v1", "url": pair["url"], "revisions": decision["revisions"],
            "assessment": pair.get("assessment"), "routingSha256": pair["routingSha256"],
            "summary": pair["title"], "claims": [], "route": {"kind": "pinned-source"},
            "auditRequested": decision["auditRequested"]}


def source_report(pair, plan, decision, handoff):
    return {"schema": "project-pr-review/v1", "workflow": "Proof Workflow", "url": pair["url"], "kind": pair["kind"],
            "state": "reported", "summary": plan["summary"], "revisions": decision["revisions"],
            "compare": pair["compare"], "assessment": pair.get("assessment"), "previousReport": (
                os.path.relpath(pair["previousReport"],project_pr.folder(pair)) if pair.get("previousReport") else None),
            "routing": decision, "sourceEvidence": handoff, "claims": [], "attempts": [], "setup": None,
            "metrics": {"scopedSources": len(decision["rows"]), "behavioralClaims": 0, "proofAdmissions": 0,
                        "newSetupTasks": 0, "maintainerQuestions": 0, "pairedProductProofs": 0},
            "primaryOutcome": "source scope established", "evidenceClass": "pinned-source",
            "limitation": "Behavior on deployed artifacts remains unmeasured in this assessment.",
            "preservation": {"changedMethodDenominator": 0 if all(r["subject"] == "documentation" for r in decision["rows"])
                             else None}}


def render_source(review):
    lines = ["# Proof Workflow review", "", review["summary"], "", "**Source scope established.** " +
             review["limitation"], "", "| Changed subject | Consumer | Evidence |", "|---|---|---|"]
    for row in review["routing"]["rows"]:
        lines.append(f"| {row['subject']} | {row['consumer']} | {' '.join(row['rationale'])} |")
    for row in review["routing"]["rows"]:
        excerpts = row.get("changedDocumentation", [])
        if excerpts:
            lines += ["", "Changed documentation", "", "```diff", *excerpts, "```"]
    lines += ["", f"Parent `{review['revisions']['parent']}` → landed `{review['revisions']['fix']}`.",
              "", "The complete pinned tree difference supports this disposition. The watcher admitted zero upstream builds "
              "and zero proof jobs.", "", "[Pinned tree and blob evidence](routing.json) · [Source handoff](handoff.json) · "
              "[Registered scope](plan.json)"]
    if review.get("previousReport"):
        lines += ["",f"[Previous assessment]({review['previousReport']})"]
    return "\n".join(lines) + "\n"


def pinned_list(source):
    rows = json.loads(Path(source).read_bytes())
    if not isinstance(rows, list) or not rows:
        raise project_pr.Problem("supply an ordered list of URL, before and after records")
    pins = []
    for row in rows:
        url = project_pr.canonical(row["url"])
        if isinstance(row.get("blocker"),str) and row["blocker"].strip():
            pins.append({"url":url,"blocker":row["blocker"]})
        else:
            pins.append({"url":url,"before":project_pr.sha(row["before"],"parent"),
                         "after":project_pr.sha(row["after"],"landed revision")})
    return pins


def isolated_decision(packet):
    """The classification process sees stdin, the shipped classifier and the system interpreter alone."""
    folder = Path(__file__).resolve().parent
    command = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr",
               "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--dir", "/author"]
    for name in ("project_routing.py", "project_pr.py"):
        command += ["--ro-bind", str(folder / name), "/author/" + name]
    command += ["--chdir", "/author", "/usr/bin/python3", "-ISB", "-c",
                "import json,sys;sys.path.insert(0,'/author');from project_routing import classify;"
                "print(json.dumps(classify(json.load(sys.stdin))))"]
    proc = subprocess.run(command, input=json.dumps(packet).encode(), capture_output=True, timeout=60)
    if proc.returncode:
        raise project_pr.Problem("the isolated source classifier could not start: " + proc.stderr.decode(errors="replace")[:200])
    return json.loads(proc.stdout)


def generation_batch(pairs, *, isolated=False):
    positions = []
    for position, pair in enumerate(pairs, 1):
        packet = ({"url":pair["url"],"revisions":{"parent":None,"fix":None},"trees":{},"files":[],"packaging":{},
                   "unknown":pair["blocker"]} if pair.get("blocker") else tree_packet(pair, mirror_for(pair)))
        remote = bool(packet.get("unknown")) and not pair.get("blocker")
        if remote:
            import project_remote_source
            packet = project_remote_source.inventory(pair, project_pr.github)
        decision = isolated_decision(packet) if isolated else classify(packet)
        if remote and not packet.get("unknown"):
            decision["inventorySource"] = "GitHub Git trees"
        positions.append({"position": position, "url": pair["url"], "revisions": packet["revisions"],
                          "inputSha256": digest(packet), "routingSha256": digest(decision), "routing": decision})
    return {"schema": "project-generation-routing/v1", "positions": positions,
            "author": {"implementationSha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       "input": "pinned source and packaging", "isolated": isolated,
                       "projectHintsRead": False, "priorPlansRead": False}}


def amend(decision, correction):
    """A generation author can revise a subject with pinned evidence; each revision owns a new assessment."""
    if (correction.get("schema") != "project-routing-correction/v1" or correction.get("url") != decision["url"]
            or correction.get("revisions") != decision["revisions"] or correction.get("supersedes") != digest(decision)
            or not correction.get("by") or not correction.get("reason") or not decision["complete"]):
        raise project_pr.Problem("the correction needs the complete pinned decision, its author and its basis")
    replacement = json.loads(json.dumps(decision))
    by_id = {row["id"]:row for row in replacement["rows"]}
    revised = set()
    for proposal in correction.get("rows", []):
        ident = proposal.get("id")
        if ident not in by_id or ident in revised:
            raise project_pr.Problem("a correction must select each modified subject exactly once")
        row = by_id[ident]
        evidence = {(f["side"], f["path"], f["blob"]) for f in row["files"]}
        for f in row["files"]:
            if module := f.get("module"):
                evidence.add((f["side"], module["path"], module["blob"]))
        basis = proposal.get("basis", {})
        if (basis.get("side"),basis.get("path"),basis.get("blob")) not in evidence:
            raise project_pr.Problem("the correction's basis is outside this pinned subject")
        kind = proposal.get("subject")
        if kind not in SUBJECTS or not proposal.get("question"):
            raise project_pr.Problem("name the corrected subject and its primary question")
        consumer, method, route, need = SUBJECTS[kind]
        if route == "scope" and row["decision"] != "scope":
            # The source classifier could not establish this scope. A packaging or artifact check can do so.
            method, route, need = "artifact-check","focused","verify the proposed source scope against the packaged artifacts"
        row.update(subject=kind, consumer=proposal.get("consumer") or consumer, method=method, decision=route,
                   minimumInput=need, question=proposal["question"], rationale=[correction["reason"]], correctionBasis=basis)
        revised.add(ident)
    if not revised:
        raise project_pr.Problem("the correction selects no subject")
    routes = {row["decision"] for row in replacement["rows"]}
    replacement["decision"] = next(r for r in ("build-proof","focused","open","scope") if r in routes)
    replacement["firstBlocker"] = next((r["rationale"][0] for r in replacement["rows"] if r["decision"] == "open"), None)
    replacement.update(supersedes=digest(decision),decidedBy=correction["by"],correctionSha256=digest(correction))
    return replacement
