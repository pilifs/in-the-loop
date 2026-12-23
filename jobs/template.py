#!/usr/bin/env python3
"""What a setup's request says for a case that uses the task template (jobs/case_task.py), written from what is known.

A setup of merged pull requests used to write all of this by hand in a `make_request.py` of its own: which tool builds
the repository and on which JDK, which Gradle distribution its wrapper names, which flags its offline build needs,
which test classes the landing changed, whether the parent has them. Each setup rediscovered the same settings from a
withheld log (VF-097 items 5 and 9 to 13, 2026-12-01). `python3 jobs/setup.py expand REQUEST` now writes them, for
every case that says `"template": "landed-tests"`, from three things:

- **the mirror**, read at the case's pins (never fetched from): the build tool, the wrapper's Gradle distribution, and
  the JDKs the build's own toolchain names (`detect`);
- **the repository's build profile**, `jobs/profiles/OWNER/REPO.json` (`itl-build-profile/v1`): the settings earlier
  setups found, each with its reason, the revisions it was seen at and the judgment that introduced it. The next
  setup of the project starts from it and adds to it; a setting with a condition (`when`) is applied by the step
  only where the checked-out tree meets it;
- **this machine's JDKs**, each by the release its `release` file states. A JDK the build or a claim names is taken
  from the machine when the machine holds that release, and is otherwise asked for by its publisher's checksum as a
  tool of the kind `jdk-distribution`, which the pin job pins and a resolution fetches as it does a Gradle
  distribution. No JDK is offered as another version unless the request says so with the judgment that allowed it.

It also holds the ladder for a pin whose build can no longer be configured because a SNAPSHOT parent has gone
(`fallback`): first the module built from its exact sources (a task `exact-sources`), and only where that is
withheld the released inputs, under the user's standing decision of 2026-11-26; each step records the condition
the claims then carry.

Nothing here fetches, clones or builds. Standard library only.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from pathlib import Path

from jdk import matches_release, normalize_jdk_release, parse_jdk_release

HERE = Path(__file__).resolve().parent
PROFILE = "itl-build-profile/v1"
PROFILES = HERE / "profiles"
SCRIPT = "jobs/case_task.py"
TASK, SOURCES, REBUILD = "landed-tests", "exact-sources", "rebuilt-inputs"
REBUILD_SCRIPT = "jobs/rebuild.py"
# How the revision of an unreleased input is chosen (`setup.py pin`, `chosen_revision`), in the words every record of it repeats.
REBUILD_RULE = ("the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, "
                "whose root POM states the version the case asks for")
# What a profile's setting may set, and what the step does with each (jobs/case_task.py).
SETS = {"mavenFlags": list, "gradleFlags": list, "alsoModules": list, "prepare": list, "env": dict, "gradleTmp": str, "agentPreload": str,
        "sourceTemplate": dict, "sourceDependencies": list, "sourceFiles": list, "sourceModules": list, "sourceJars": list,
        "javacRelease": (str, int), "gradleProject": (str, dict)}
# Who said a thing in a profile and where it was seen: what every decision of a profile carries beside what it sets.
SAID = ("reason", "seenAt", "judgment")
CENTRAL = "https://repo.maven.apache.org/maven2/"
DECISION = "the user's standing decision of 2026-11-26: a pin whose build cannot be configured from public sources is set up from released inputs"


class Problem(Exception):
    pass


def repository_of(url: str) -> str | None:
    """`owner/repo`, in lower case, of a repository's address on a forge: what a profile is kept under."""
    m = re.match(r"(?:https?://|ssh://git@|git@)[^/:]+[/:]([^/]+)/([^/]+?)(?:\.git)?/?$", url or "")
    return f"{m.group(1)}/{m.group(2)}".lower() if m else None


def profile_of(repository: str | None, folder: Path | None = None) -> dict:
    """A repository's build profile, or an empty one: a project nobody set up before starts from nothing."""
    empty = {"schema": PROFILE, "repository": repository, "settings": []}
    if not repository or not re.fullmatch(r"[a-z0-9._-]+/[a-z0-9._-]+", repository):
        return empty
    path = (folder or PROFILES) / f"{repository}.json"
    if not path.is_file():
        return empty
    profile = json.loads(path.read_text())
    wrong = profile_problems(profile, repository)
    if wrong:
        raise Problem(f"{path}: not a build profile:\n  " + "\n  ".join(wrong))
    return profile


def valid_when(when):
    if not isinstance(when,dict):
        return False
    for name,value in when.items():
        if name in ("pomMatches","gradleMatches","branchMatches"):
            try:
                if not isinstance(value,str) or not value:
                    return False
                re.compile(value)
            except re.error:
                return False
        elif name == "jdkFeature":
            if type(value) is not int or value < 8:
                return False
        elif (name not in ("pathExists","pathAbsent","withoutPrepared") or not isinstance(value,list)
              or not all(isinstance(p,str) and not p.startswith("/") and ".." not in Path(p).parts for p in value)):
            return False
    return True


def matches_build(when, files, branch, jdk):
    for key, paths in (("pomMatches",("pom.xml",)),("gradleMatches",("build.gradle","build.gradle.kts","gradle.properties"))):
        if key in when and not any(re.search(when[key], files(path) or "") for path in paths):
            return False
    return (("branchMatches" not in when or re.search(when["branchMatches"],branch or ""))
            and ("jdkFeature" not in when or jdk == when["jdkFeature"]))


def profile_problems(profile, repository: str | None = None) -> list[str]:
    """What is wrong with a build profile. Every setting says why it is there and where it was seen: a flag with no
    reason is one the next setup cannot judge."""
    if not isinstance(profile, dict) or profile.get("schema") != PROFILE:
        return [f"schema is not {PROFILE!r}"]
    found = []
    if repository and profile.get("repository") != repository:
        found.append(f"`repository` is {profile.get('repository')!r}, and the file is {repository}'s")
    if profile.get("tool") not in (None, "maven", "gradle"):
        found.append("`tool` is maven or gradle")
    found.extend(mode_problems(profile))
    if not re.fullmatch(r"[a-z0-9_.-]+/[a-z0-9_.-]+", str(profile.get("repository") or "")):
        found.append("repository needs a lower-case owner and project")
    if "base" in profile and (not isinstance(profile["base"],str) or not re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*",profile["base"])
                               or ".." in Path(profile["base"]).parts):
        found.append("base must be a relative subproject path")
    if "jdk" in profile and (type(profile["jdk"]) is not int or profile["jdk"] < 8):
        found.append("jdk must be a supported feature number")
    if not isinstance(profile.get("repositories",[]),list) or not all(isinstance(url,str) and url.startswith(("https://","file:///"))
                                                                 for url in profile.get("repositories",[])):
        found.append("repositories must list HTTPS or local file sources")
    def rows(name):
        value = profile.get(name, [])
        if not isinstance(value, list):
            found.append(f"{name} must be a list")
            return []
        return value

    for row in rows("inputRepositories"):
        if (not isinstance(row,dict) or not re.fullmatch(r"[\w.-]+/[\w.-]+/[\w.-]+", str(row.get("repository","")))
                or not row.get("evidence") or not isinstance(row.get("provides"),list) or not row["provides"]
                or not all(isinstance(gav,str) and re.fullmatch(r"[\w.-]+:[\w.-]+",gav) for gav in row["provides"])):
            found.append("inputRepositories needs a forge repository, group:artifact coordinates and evidence")
    for rule in rows("jdkRules"):
        if (not isinstance(rule, dict) or type(rule.get("jdk")) is not int or rule["jdk"] < 8
                or not rule.get("when") or not valid_when(rule["when"])):
            found.append("jdkRules need a feature number and valid when predicates")
    layout = profile.get("layout")
    if layout is not None:
        try:
            fits = isinstance(layout, dict) and set(layout) <= {"main", "test", "names", "reason"} and all(re.compile(layout[k]).groups == 2 for k in ("main", "test")) \
                and (layout.get("names") is None or re.compile(layout["names"]) is not None)
        except (re.error, KeyError, TypeError):
            fits = False
        if not fits or not str(layout.get("reason") or "").strip():
            found.append("`layout` is {\"main\", \"test\": each an expression over a changed file's path with two groups, the module's folder and the "
                         "class's path, \"names\": optionally an expression a test class's simple name matches, \"reason\"}: where a project's sources "
                         "are when they are not under src/main/java and src/test/java, or its test classes are not named as Surefire's defaults take them")

    def said(what: str, row: dict) -> None:
        """A decision of a profile says why it is there, where it was seen and which judgment call introduced it."""
        for key in ("reason", "judgment"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                found.append(f"{what}: `{key}` says " + ("why it is there" if key == "reason" else "which judgment call of which setup introduced it"))
        if not isinstance(row.get("seenAt"), list) or not row["seenAt"] or not all(isinstance(r, str) and re.fullmatch(r"[0-9a-f]{40}", r) for r in row["seenAt"]):
            found.append(f"{what}: `seenAt` lists the revisions it was seen at, each a full commit id")

    resources = profile.get("resources")
    if resources is not None:
        if not isinstance(resources, dict) or not set(resources) <= {"cpus", "memory", "memoryLimit", "duration", *SAID}:
            found.append("`resources` is the estimate of a task of this project: cpus, memory, memoryLimit, duration, and who said so (reason, seenAt, judgment)")
        elif resources.get("memoryLimit") is not None or any(k in resources for k in SAID):
            # A cap of its own is a finding about the project (a resolution killed at the default): it says where it was seen.
            said("`resources`", resources)
    digests = {"sha256": 64, "sha512": 128}
    for row in profile.get("pins") or []:
        # A file a repository of the build serves with nothing to vouch for it (no .sha1, .sha256 or .sha512 beside
        # it): the profile vouches for it by its digest, with where the digest was seen and by whose judgment, and a
        # door then takes the file by it (gRPC's settings class path names r8 from a repository that serves none).
        fits = isinstance(row, dict) and len(set(row) & {"path", "url"}) == 1 and len(set(row) & set(digests)) == 1 and set(row) <= {"path", "url", *digests, *SAID} \
            and all(isinstance(row[k], str) and re.fullmatch(rf"[0-9a-f]{{{n}}}", row[k]) for k, n in digests.items() if k in row) \
            and isinstance(row.get("path", row.get("url")), str)
        if not fits:
            found.append("`pins` lists files a repository serves with no checksum beside them, each {\"path\": the repository's path of it (or \"url\": the "
                         f"address, for an Ivy repository's file), \"sha256\" or \"sha512\", and who said so}}: {json.dumps(row)[:80]}")
            continue
        said(f"pin {row.get('path') or row.get('url')}", row)
    for row in profile.get("ivy") or []:
        if not (isinstance(row, dict) and isinstance(row.get("url"), str) and re.match(r"https://[^/?#]+(/[^?#]*)?$", row["url"]) and set(row) <= {"url", *SAID}):
            found.append(f"`ivy` lists the Ivy repositories the build names and a door may ask, each {{\"url\": its https address, and who said so}}: {json.dumps(row)[:80]}")
            continue
        said(f"Ivy repository {row['url']}", row)
    for row in profile.get("content") or []:
        # What a repository of the build holds, as the build's own content filter says: the door asks it for those
        # groups alone, and takes the statuses listed as its way of saying it lacks a file.
        fits = isinstance(row, dict) and {"repository", "groups"} <= set(row) <= {"repository", "groups", "absent", *SAID} \
            and row["repository"] in (profile.get("repositories") or []) and isinstance(row["groups"], list) and row["groups"] \
            and all(isinstance(g, str) and re.fullmatch(r"[\w-]+(\.[\w-]+)*(:[\w.-]+)?", g) for g in row["groups"]) \
            and isinstance(row.get("absent", []), list) and all(type(c) is int and 400 <= c < 500 for c in row.get("absent", []))
        if not fits:
            found.append("`content` says what one of the profile's `repositories` holds, each {\"repository\", \"groups\": the groups the build asks it "
                         f"for, \"absent\": the 4xx statuses it answers for a file it lacks, and who said so}}: {json.dumps(row)[:80]}")
            continue
        said(f"content of {row['repository']}", row)
    prepared_ids = set()
    for row in profile.get("prepared") or []:
        name = row.get("id") if isinstance(row, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name in prepared_ids:
            found.append(f"a prepared file has an `id` of its own (lower-case letters, digits, hyphens): {json.dumps(row)[:80]}")
            continue
        prepared_ids.add(name)
        said(f"prepared file {name}", row)
        if not set(row) <= {"id", "url", "from", "version", "serve", "at", "sha256", *SAID}:
            found.append(f"prepared file {name}: it says `url` (the address the build's own task opens), `from` (where it is fetched, when that is another "
                         "address of the same file), `version` ({\"path\", \"pattern\"}: where the pinned tree states the {version} of the address), `serve` "
                         "(true: answered on loopback at `url`), `at` (paths of the work tree it is laid at), and `sha256` ({version: digest}) where known")
        if not (isinstance(row.get("url"), str) and row["url"].startswith("https://")):
            found.append(f"prepared file {name}: `url` is the https address the build's own task opens")
        if row.get("from") is not None and not (isinstance(row["from"], str) and re.match(r"https?://", row["from"])):
            # (Whether it may be fetched from is the fetcher's rule to say, as for every source: an allowed one, or a mirror on this machine.)
            found.append(f"prepared file {name}: `from` is the address it is fetched from")
        version = row.get("version")
        try:
            fits = version is None or (isinstance(version, dict) and set(version) == {"path", "pattern"} and re.compile(version["pattern"]).groups == 1)
        except (re.error, TypeError):
            fits = False
        if not fits:
            found.append(f"prepared file {name}: `version` is {{\"path\": a file of the pinned tree, \"pattern\": an expression with one group, the version}}")
        at = row.get("at")
        if at is not None and not (isinstance(at, list) and at and all(isinstance(p, str) and p and not p.startswith("/") and ".." not in p.split("/") for p in at)):
            found.append(f"prepared file {name}: `at` lists paths inside the work tree")
        if row.get("serve") is not True and not at:
            found.append(f"prepared file {name}: it is served on loopback (`\"serve\": true`), laid in the work tree (`at`), or both")
        sums = row.get("sha256")
        if sums is not None and not (isinstance(sums, dict) and all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in sums.values())):
            found.append(f"prepared file {name}: `sha256` is {{version: the file's digest}}")
    ids = set()
    for setting in profile.get("settings") or []:
        name = setting.get("id") if isinstance(setting, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name in ids:
            found.append(f"a setting has an `id` of its own (lower-case letters, digits, hyphens): {json.dumps(setting)[:80]}")
            continue
        ids.add(name)
        said(f"setting {name}", setting)
        sets = setting.get("set")
        if not isinstance(sets, dict) or not sets:
            found.append(f"setting {name}: `set` is what it sets")
            continue
        for key, value in sets.items():
            if key not in SETS:
                found.append(f"setting {name}: `{key}` is not something a step is given (one of {', '.join(sorted(SETS))})")
            elif not isinstance(value, SETS[key]):
                found.append(f"setting {name}: `{key}` is not of the kind a step expects")
        when = setting.get("when")
        if when is not None and not valid_when(when):
            found.append(f"setting {name}: `when` is {{\"pathExists\": [paths the tree must hold], \"pathAbsent\": [paths it must not], "
                         "\"withoutPrepared\": [prepared files the step was not given: the setting is their recorded alternative]}")
        elif when and not set(when.get("withoutPrepared") or []) <= prepared_ids:
            found.append(f"setting {name}: `withoutPrepared` names prepared files of this profile")
    return found


def holds(profile: dict, sets: dict) -> list[str]:
    """What of a case's own settings (`set`, in a profile's words) no setting of the profile holds: each key, with
    the values of a list the profile lacks. A setting that readied a task is a fact about its repository, and the
    next setup of the project starts from the profile, not from a case's record (47's Caffeine, Spring Boot and
    Micronaut settings stayed in one case's request)."""
    known: dict = {}
    for setting in profile.get("settings") or []:
        for key, value in (setting.get("set") or {}).items():
            if isinstance(value, list):
                known.setdefault(key, []).extend(json.dumps(v, sort_keys=True) for v in value)
            elif isinstance(value, dict):
                known.setdefault(key, {}).update({k: json.dumps(v, sort_keys=True) for k, v in value.items()})
            else:
                known[key] = json.dumps(value, sort_keys=True)
    lacking = []
    for key, value in (sets or {}).items():
        if isinstance(value, list):
            have = known.get(key) if isinstance(known.get(key), list) else []
            rest = [v for v in value if json.dumps(v, sort_keys=True) not in have]
            if rest:
                lacking.append(f"{key}: {' '.join(v if isinstance(v, str) else json.dumps(v) for v in rest)}")
        elif isinstance(value, dict):
            have = known.get(key) if isinstance(known.get(key), dict) else {}
            rest = {k: v for k, v in value.items() if have.get(k) != json.dumps(v, sort_keys=True)}
            if rest:
                lacking.append(f"{key}: {json.dumps(rest, sort_keys=True)}")
        elif known.get(key) != json.dumps(value, sort_keys=True):
            lacking.append(f"{key}: {value}")
    return lacking


def prepared_for(profile: dict, mirror: Path, revisions: dict, base: str, without: list[str]) -> tuple[list[dict], list[dict]]:
    """A profile's prepared files for one case: a file a task of the build fetches by itself, outside dependency
    resolution, where no door can answer it (Caffeine's `downloadCaffeine` opens Maven Central from the build's own
    JVM: VF-097 item 15). Each is a tool of the request, a file pinned by its checksum and fetched by a resolution
    from a source the machine allows, and a row of the spec that says where the step lays it or at which address
    it answers. The address may state a `{version}` the pinned tree names, read here from the mirror at each pin."""
    prefix = base.strip("/") + "/" if base.strip("/") else ""
    tools, rows = [], {}
    for entry in profile.get("prepared") or []:
        if entry["id"] in without:
            continue
        for side, commit in sorted(revisions.items()):
            version = None
            if entry.get("version"):
                text = show(mirror, commit, prefix + entry["version"]["path"])
                m = re.search(entry["version"]["pattern"], text or "", re.M)
                if not m:
                    continue        # this pin's tree does not state it: its build has no such task to answer
                version = m.group(1)
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", version):
                    raise Problem(f"the prepared file {entry['id']}: {entry['version']['path']} at {commit} states a version that is no part of an address: {version!r}")
            fill = lambda text: text.replace("{version}", version or "")      # noqa: E731
            opens, fetched = fill(entry["url"]), fill(entry.get("from") or entry["url"])
            name = tool_id(f"prepared-{entry['id']}" + (f"-{version}" if version else ""))
            where = f"downloads/prepared/{entry['id']}/{version or 'file'}/{opens.rsplit('/', 1)[-1] or 'file'}"
            if name not in rows:
                digest = (entry.get("sha256") or {}).get(version or "")
                tools.append({"id": name, "kind": "file", "url": fetched, "as": where, **({"sha256": digest} if digest else {})})
                rows[name] = {"id": entry["id"], "tool": name, "opens": opens, "from": fetched, "path": where, "sides": [],
                              **({"version": version} if version else {}), **({"serve": True} if entry.get("serve") else {}),
                              **({"at": [fill(p) for p in entry["at"]]} if entry.get("at") else {})}
            rows[name]["sides"].append(side)
    return tools, list(rows.values())


# ------------------------------------------------------------------------------------------------- the mirror

def show(mirror: Path, revision: str, path: str) -> str | None:
    done = subprocess.run(["git", "-C", str(mirror), "show", f"{revision}:{path}"], capture_output=True)
    return done.stdout.decode(errors="replace") if done.returncode == 0 else None


def files_at(mirror: Path, revision: str) -> list[str]:
    done = subprocess.run(["git", "-C", str(mirror), "ls-tree", "-r", "--name-only", revision], capture_output=True, text=True)
    if done.returncode:
        raise Problem(f"revision {revision} is not in the mirror {mirror}: pin first (`setup.py pin`), then expand")
    return done.stdout.split("\n")


WRAPPER_PATHS = {"maven": ".mvn/wrapper/maven-wrapper.properties", "gradle": "gradle/wrapper/gradle-wrapper.properties"}


def wrapper_properties(text):
    properties = dict((key.strip(), value.strip()) for line in (text or "").splitlines()
                      if "=" in line and not line.lstrip().startswith(("#", "!")) for key, value in [line.split("=", 1)])
    url = properties.get("distributionUrl", "").replace("\\:", ":")
    checksum = properties.get("distributionSha256Sum")
    return {"url": url, **({"sha256": checksum.lower()} if checksum else {})} if url else None


def maven_distribution(text: str) -> dict:
    wrapper = wrapper_properties(text)
    filename = urlsplit(wrapper["url"]).path.rsplit("/", 1)[-1] if wrapper else ""
    version = re.fullmatch(r"apache-maven-(\d+(?:\.\d+)+(?:-[A-Za-z0-9.-]+)?)-bin\.(zip|tar\.gz)", filename)
    if not version:
        raise Problem("Maven wrapper properties must name a versioned Apache Maven binary distribution")
    return {**wrapper, "version": version[1], "filename": filename}


def root_gradle_jdks(script: str) -> set[int]:
    """Read literal toolchains of the root project. Nested test tasks and subprojects have their own scopes."""
    tokens = re.findall(r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[\w$]+|[^\s]""", script)
    tokens = [t for t in tokens if not t.startswith(("//", "/*"))]
    blocks, constants, found = [], {}, set()
    for i, token in enumerate(tokens):
        if token == "{":
            blocks.append(tokens[i - 1] if i else "")
        elif token == "}":
            if blocks:
                blocks.pop()
        elif not blocks and token in ("def", "val", "var") and tokens[i+2:i+3] == ["="] and i+3 < len(tokens):
            value = tokens[i+3].strip("\"'")
            if value.isdecimal():
                constants[tokens[i+1]] = value
        elif tokens[i+1:i+2] == ["("] and i+3 < len(tokens) and tokens[i+3] == ")":
            java = token == "of" and tokens[i-2:i] == ["JavaLanguageVersion", "."]
            kotlin = token == "jvmToolchain"
            # Match the assignment itself, including its owner when written outside a block.
            owners = {(): ["java", ".", "toolchain", "."], ("java",): ["toolchain", "."], ("java", "toolchain"): []}
            owner = owners.get(tuple(blocks))
            if java and owner is not None:
                setting = owner + ["languageVersion"]
                forms = [setting + op + ["JavaLanguageVersion", "."] for op in (["="], [".", "set", "("])]
                java = any(tokens[max(0, i-len(form)):i] == form for form in forms)
            else:
                java = False
            if java or kotlin and (blocks == ["kotlin"] or not blocks and tokens[i-2:i] == ["kotlin", "."]):
                value = tokens[i+2].strip("\"'")
                value = constants.get(value, value)
                if value.isdecimal():
                    found.add(int(value))
    return found


def maven_java_bounds(pom: str) -> tuple[int, int | None]:
    """The root compiler release is a minimum; an active Enforcer rule can also limit the build JVM."""
    try:
        project = ET.fromstring(pom)
    except ET.ParseError:
        return 0, None
    for node in project.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    props = {n.tag: (n.text or "").strip() for n in project.findall("properties/*")}
    def resolve(text):
        for _ in range(len(props) + 1):
            expanded = re.sub(r"\$\{([^}]+)\}", lambda m: props.get(m[1], m[0]), text)
            if expanded == text:
                break
            text = expanded
        return text.strip()
    def feature(value):
        m = re.fullmatch(r"(?:1\.)?(\d+)(?:\.(?:\d+|\*))*", value.strip())
        return int(m[1]) if m else None
    low, high = feature(resolve(props.get("maven.compiler.release", ""))) or 0, None
    for plugin in project.findall("build/plugins/plugin"):
        if plugin.findtext("artifactId") != "maven-enforcer-plugin":
            continue
        for element in plugin.findall(".//rules/requireJavaVersion/version"):
            value = resolve(element.text or "")
            if value.startswith(("[", "(")) and value.endswith(("]", ")")):
                left, comma, right = value[1:-1].partition(",")
                upper = feature(right if comma else left)
                if upper and comma and value.endswith(")") and re.fullmatch(r"(?:1\.)?\d+", right.strip()):
                    upper -= 1
                if upper is not None:
                    high = min(high, upper) if high is not None else upper
                low = max(low, feature(left) or 0)
            else:
                low = max(low, feature(value) or 0)
    return low, high


def declared_snapshots(mirror: Path, revision: str, base: str = "") -> list[dict]:
    """External `-SNAPSHOT` parents, properties, and dependency coordinates declared at the pinned commit.
    Excludes the project's own `<version>` / `version=` declaration."""
    prefix = base.strip("/") + "/" if base.strip("/") else ""
    found, seen = [], set()

    def add(role: str, version: str, *, coordinates: str | None = None, prop: str | None = None) -> None:
        key = (role, coordinates or "", prop or "", version)
        if key in seen:
            return
        seen.add(key)
        found.append({"role": role, "version": version,
                      **({"coordinates": coordinates} if coordinates else {}),
                      **({"property": prop} if prop else {})})

    pom = show(mirror, revision, f"{prefix}pom.xml")
    if pom:
        clean = re.sub(r"<!--.*?-->", "", pom, flags=re.S)
        props = {}
        if prop_block := re.search(r"<properties\b[^>]*>(.*?)</properties>", clean, re.S):
            for m in re.finditer(r"<([A-Za-z0-9_.-]+)>([^<]+)</\1>", prop_block.group(1)):
                name, val = m.group(1).strip(), m.group(2).strip()
                props[name] = val
                if val.endswith("-SNAPSHOT"):
                    add("property", val, prop=name)
        if parent := re.search(r"<parent\b[^>]*>(.*?)</parent>", clean, re.S):
            part = lambda tag: (re.search(rf"<{tag}>\s*([^<\s]+)\s*</{tag}>", parent.group(1)) or [None, None])[1]
            g, a, v = part("groupId"), part("artifactId"), part("version")
            if g and a and v and v.endswith("-SNAPSHOT"):
                add("parent", v, coordinates=f"{g}:{a}:{v}")
        for dep in re.finditer(r"<dependency\b[^>]*>(.*?)</dependency>", clean, re.S):
            part = lambda tag: (re.search(rf"<{tag}>\s*([^<\s]+)\s*</{tag}>", dep.group(1)) or [None, None])[1]
            g, a, v = part("groupId"), part("artifactId"), part("version")
            if not (g and a and v) or g.startswith("${project."):
                continue
            if v.startswith("${") and v.endswith("}"):
                v = props.get(v[2:-1], v)
            if v.endswith("-SNAPSHOT") and "${" not in v:
                add("dependency", v, coordinates=f"{g}:{a}:{v}")

    gradle_props = show(mirror, revision, f"{prefix}gradle.properties")
    if gradle_props:
        for m in re.finditer(r"^\s*([A-Za-z0-9_.-]+)\s*=\s*([A-Za-z0-9_.-]+-SNAPSHOT)\s*$", gradle_props, re.M):
            if m.group(1) != "version":
                add("property", m.group(2), prop=m.group(1))
    toml = show(mirror, revision, f"{prefix}gradle/libs.versions.toml")
    if toml:
        for m in re.finditer(r'^\s*([A-Za-z0-9_.-]+)\s*=\s*["\']([A-Za-z0-9_.-]+-SNAPSHOT)["\']', toml, re.M):
            add("property", m.group(2), prop=m.group(1))
    for build_file in ("build.gradle", "build.gradle.kts"):
        text = show(mirror, revision, f"{prefix}{build_file}") or ""
        for m in re.finditer(r'["\']([A-Za-z0-9_.-]+):([A-Za-z0-9_.-]+):([A-Za-z0-9_.-]+-SNAPSHOT)["\']', text):
            add("dependency", m.group(3), coordinates=f"{m.group(1)}:{m.group(2)}:{m.group(3)}")
    return found


# The first Gradle that runs on each Java, as docs.gradle.org/current/userguide/compatibility.html lists them (read on
# 2026-12-23, Gradle 9.8). Gradle 9 itself needs Java 17. Our 172 recorded Gradle cases all keep to it.
GRADLE_RUNS_ON = {8: (2, 0), 9: (4, 3), 10: (4, 7), 11: (5, 0), 12: (5, 4), 13: (6, 0), 14: (6, 3), 15: (6, 7), 16: (7, 0), 17: (7, 3), 18: (7, 5), 19: (7, 6),
                  20: (8, 3), 21: (8, 5), 22: (8, 8), 23: (8, 10), 24: (8, 14), 25: (9, 1), 26: (9, 4), 27: (9, 8)}


def gradle_runs_on(version: str, feature: int) -> bool:
    """Whether a Gradle runs on a Java. True for a pair the table can't judge: a newer Java may work before it is listed."""
    at = tuple(int(n) for n in re.findall(r"\d+", version)[:2])
    if len(at) < 2 or feature not in GRADLE_RUNS_ON:
        return True
    return at >= GRADLE_RUNS_ON[feature] and not (at >= (9, 0) and feature < 17)


def open_proposals(repository: str, folder: Path | None = None) -> list[dict]:
    """What earlier setups proposed for a repository's build profile and the profile doesn't have, each once, with where
    it was proposed. One that a person declined is named in jobs/profiles/declined.json: {the proposal's path: why}."""
    root, held, found = HERE.parent, profile_of(repository, folder), {}
    try:
        declined = json.loads(((folder or PROFILES) / "declined.json").read_text())
    except OSError:
        declined = {}
    for path in sorted((root / "verification/setups").glob("*/profile-proposal.json")):
        where = path.relative_to(root).as_posix()
        try:
            proposed = [p for p in json.loads(path.read_text()) if p.get("repository", "").lower() == repository.lower()]
        except (OSError, ValueError, AttributeError):
            continue
        for key, value in ((k, v) for p in proposed if where not in declined for k, v in p.items() if k not in ("schema", "repository", "note")):
            for item in value if isinstance(value, list) else [value]:
                if item != held.get(key) and not (isinstance(held.get(key), list) and item in held[key]):
                    found[key, json.dumps(item, sort_keys=True)] = {"key": key, "value": item, "from": where}
    return list(found.values())


def ci_jdk_hint(mirror: Path, revision: str, base: str = "", files: set[str] | None = None) -> dict | None:
    """Fallback JDK feature hint read from `.java-version`, `.sdkmanrc`, or `.github/workflows/*.yml` at the pinned
    commit (a workflow's matrix gives its highest release). `expanded` uses it only when no case `jdk`, no
    `buildJdkId`, no profile `jdk`, no Gradle daemon JVM criteria and no matching profile `jdkRules` name the JDK the
    build runs on; the root POM's Maven Enforcer bounds still clamp it, and a hint they move is not recorded as the
    JDK's source (`describes.jdkFrom`). Maven toolchains are not consulted: they pick the JDK a toolchain-aware
    plugin compiles with, not the one Maven runs on. A JDK chosen here is part of the task, so it is in its
    readiness key: a case whose repository gained such a file is resolved again."""
    prefix = base.strip("/") + "/" if base.strip("/") else ""
    present = files if files is not None else set(files_at(mirror, revision))

    def valid_feature(raw: str) -> int | None:
        m = re.match(r"^(?:1\.)?(\d+)(?:\b|[._+-])", raw.strip())
        if not m:
            return None
        n = int(m.group(1))
        return n if 8 <= n <= 35 else None

    for rel in dict.fromkeys([f"{prefix}.java-version", ".java-version"]):
        if rel in present:
            text = show(mirror, revision, rel) or ""
            for line in text.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                stripped = re.sub(r"^(?:temurin|adoptium|zulu|corretto|graalvm|openjdk)[-@]", "", stripped, flags=re.I)
                if feat := valid_feature(stripped):
                    return {"feature": feat, "source": rel}
                break

    for rel in dict.fromkeys([f"{prefix}.sdkmanrc", ".sdkmanrc"]):
        if rel in present:
            text = show(mirror, revision, rel) or ""
            if m := re.search(r"^\s*java\s*=\s*([^\s#]+)", text, re.M):
                if feat := valid_feature(m.group(1)):
                    return {"feature": feat, "source": rel}

    workflows = sorted(
        (f for f in present if re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", f)),
        key=lambda f: (not any(tok in Path(f).stem.lower() for tok in ("ci", "build", "test", "maven", "gradle")), f),
    )
    matrix_pick = None
    for wf in workflows:
        text = show(mirror, revision, wf) or ""
        # Direct scalar `java-version: 17` or `java-version: '21'` (skipping ${{ ... }} template expressions).
        for m in re.finditer(r"^\s*-?\s*java-version\s*:\s*['\"]?([^'\"#\n\r\[]+?)['\"]?\s*(?:#.*)?$", text, re.M):
            raw = m.group(1).strip()
            if "${{" in raw:
                continue
            if feat := valid_feature(raw):
                return {"feature": feat, "source": wf}
        if matrix_pick is None:
            for m in re.finditer(r"^\s*(?:java-version|java)\s*:\s*\[([^\]]+)\]", text, re.M):
                nums = [feat for item in m.group(1).split(",") if (feat := valid_feature(item.strip().strip("'\"")))]
                if nums:
                    matrix_pick = {"feature": max(nums), "source": wf}
                    break
    return matrix_pick


def detect(mirror: Path, revision: str, base: str = "", preferred: str | None = None) -> dict:
    """What a pinned tree says of its own build: the tool, the Gradle distribution its wrapper names, and the JDK
    versions its toolchain selects (a Maven `jdkToolchain` or toolchains plugin that states a number; Gradle's
    daemon JVM criteria). When `preferred` names `'maven'` or `'gradle'` and that build file exists, inspect
    using that tool rather than the default Gradle-over-Maven preference. Read from the mirror, by the commit id."""
    prefix = base.strip("/") + "/" if base.strip("/") else ""
    files = set(files_at(mirror, revision))
    wrapper = show(mirror, revision, f"{prefix}gradle/wrapper/gradle-wrapper.properties")
    named = re.search(r"^distributionUrl=.*gradle-(.+)-(bin|all)\.zip", wrapper or "", re.M)
    gradle = any(f"{prefix}{name}" in files for name in ("settings.gradle", "settings.gradle.kts", "build.gradle", "build.gradle.kts"))
    maven = f"{prefix}pom.xml" in files
    found: set[int] = set()
    daemon = None
    use_maven = maven and (preferred == "maven" or (preferred != "gradle" and not gradle))
    use_gradle = gradle and not use_maven
    if use_maven:
        tool = "maven"
        bounds = maven_java_bounds(show(mirror, revision, prefix + "pom.xml") or "")
        maven_props = show(mirror, revision, prefix + WRAPPER_PATHS["maven"])
        maven_wrapper = maven_distribution(maven_props) if maven_props is not None else None
        for path in sorted(f for f in files if f.startswith(prefix) and f.endswith("pom.xml") and f.count("/") <= prefix.count("/") + 1):
            text = show(mirror, revision, path) or ""
            for block in re.findall(r"<jdkToolchain>(.*?)</jdkToolchain>", text, re.S) + re.findall(r"<toolchains>\s*<jdk>(.*?)</jdk>", text, re.S):
                for version in re.findall(r"<version>\s*[\[(]?\s*(?:1\.)?(\d+)", block):      # 17, [17,18), 1.8, [1.8, 9)
                    found.add(int(version))
    elif use_gradle:
        tool = "gradle"
        criteria = show(mirror, revision, f"{prefix}gradle/gradle-daemon-jvm.properties") or ""
        if m := re.search(r"^toolchainVersion=(\d+)", criteria, re.M):
            daemon = int(m.group(1))
            found.add(daemon)
        # The JDK the build's own logic is compiled on: the build script of buildSrc and of each build the settings
        # include (Caffeine's gradle/plugins states 25 beside a daemon on 26, and no build starts without both).
        settings = "".join(show(mirror, revision, f"{prefix}{name}") or "" for name in ("settings.gradle.kts", "settings.gradle"))
        for folder in ["buildSrc", *re.findall(r"""includeBuild\(?\s*["']([^"'$]+)["']""", settings)]:
            script = "".join(show(mirror, revision, f"{prefix}{folder.strip('/')}/{name}") or "" for name in ("build.gradle.kts", "build.gradle"))
            for stated in re.findall(r"JavaLanguageVersion\.of\((\d+)\)|jvmToolchain\((\d+)\)", script):
                found.add(int(stated[0] or stated[1]))
        for filename in ("build.gradle", "build.gradle.kts"):
            if prefix + filename in files:
                found.update(root_gradle_jdks(show(mirror, revision, prefix + filename) or ""))
        # (The `JavaLanguageVersion.of(N)` of the other scripts are not read: a build names many, most of them for a
        # test matrix it does not run here. A project whose modules compile or test on another JDK says so in its
        # profile, under `toolchains`.)
    else:
        tool = None
    ci_hint = ci_jdk_hint(mirror, revision, base, files)
    return {**({"javaBounds": bounds} if tool == "maven" and bounds != (0, None) else {}),
            **({"mavenWrapper": maven_wrapper} if tool == "maven" and maven_wrapper else {}),
            **({"ciJdk": ci_hint} if ci_hint else {}),
            "tool": tool, "wrapper": {"version": named.group(1), "kind": named.group(2)} if named else None, "toolchains": sorted(found), "daemonJvm": daemon}


# ------------------------------------------------------------------------------------------------- the machine

def machine_jdks() -> list[dict]:
    """The JDKs this machine holds, each by what its `release` file states. `ITL_JDK_HOMES` names the folders that
    hold them (a test's stand-ins); else the user's SDKMAN candidates and the pipeline's own."""
    roots = os.environ.get("ITL_JDK_HOMES")
    folders = [Path(r) for r in roots.split(os.pathsep) if r] if roots is not None else \
        [Path.home() / ".sdkman/candidates/java", Path.home() / ".cache/in-the-loop/jdks", Path.home() / ".cache/in-the-loop/merged-pr-links/tools"]
    found = []
    for folder in folders:
        for home in sorted(folder.glob("*")) if folder.is_dir() else []:
            if home.is_symlink() or not (home / "release").is_file() or not (home / "bin/java").is_file():
                continue
            said = dict(re.findall(r'^([A-Z_]+)="?([^"\n]*)"?$', (home / "release").read_text(errors="replace"), re.M))
            version = said.get("JAVA_RUNTIME_VERSION") or said.get("JAVA_VERSION") or ""
            if feature := parse_jdk_release(version):
                found.append({"path": str(home).replace(str(Path.home()), "~", 1), "version": version, "feature": feature, "implementor": said.get("IMPLEMENTOR")})
    return found


def tool_id(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "-", text)


def jdk_for(feature: int, exact: str | None, held: list[dict]) -> dict:
    """The tool of a request for one JDK a build or a claim names: this machine's, when it holds that release (the
    feature version, and the exact release where one is named; Temurin's before another vendor's, the latest); else
    a `jdk-distribution`, which the pin job pins by its publisher's checksum and a resolution fetches."""
    fits = [j for j in held if j["feature"] == feature and (exact is None or matches_release(j["version"], exact))]
    fits.sort(key=lambda j: (j.get("implementor") == "Eclipse Adoptium", [int(n) for n in re.findall(r"\d+", j["version"])]))
    if fits:
        best = fits[-1]
        return {"id": tool_id(f"jdk-{best['version']}"), "kind": "jdk", "path": best["path"], "feature": feature, "version": best["version"]}
    # The publisher names a release without the `-LTS` its `release` file ends in (21.0.13+9-LTS is jdk-21.0.13+9
    # there): the distribution is named as it is published, and the folder it unpacks to states the rest.
    exact = normalize_jdk_release(exact) if exact else None
    name = tool_id(f"jdk-temurin-{exact or feature}")
    return {"id": name, "kind": "jdk-distribution", "vendor": "temurin", "feature": feature, **({"version": exact} if exact else {}), "as": f"downloads/{name}.tar.gz"}


def maven_tree() -> dict | None:
    roots = os.environ.get("ITL_MAVEN_HOMES")
    folders = [Path(r) for r in roots.split(os.pathsep) if r] if roots is not None else [Path.home() / ".sdkman/candidates/maven"]
    homes = [h for f in folders if f.is_dir() for h in sorted(f.glob("*")) if not h.is_symlink() and (h / "bin/mvn").is_file()]
    if not homes:
        return None
    def version(home):
        numbers, _, qualifier = home.name.partition("-")
        return (tuple(int(n) for n in numbers.split(".")) if re.fullmatch(r"\d+(?:\.\d+)*", numbers) else (),
                not qualifier, tuple((part.isdigit(), int(part) if part.isdigit() else part) for part in re.findall(r"\d+|\D+", qualifier)))
    chosen = max(homes, key=version)
    return {"id": tool_id(f"maven-{chosen.name}"), "kind": "tree", "path": str(chosen).replace(str(Path.home()), "~", 1)}


def gradle_tool(version: str, kind: str, source: str, revision: str) -> dict:
    """A Gradle distribution as a tool: the one a revision's wrapper names, laid in the view where the step looks,
    with the archive and the publisher's checksum this machine kept of it, where it kept them."""
    tool = {"id": tool_id(f"gradle-{version}" + ("" if kind == "bin" else f"-{kind}")), "kind": "gradle-distribution", "version": version,
            "wrapperOf": {"source": source, "revision": revision}, "as": f"downloads/gradle-{version}-{kind}.zip"}
    home = str(Path.home())
    sums = sorted(Path.home().glob(f".cache/in-the-loop/*/dl/gradle/gradle-{version}-{kind}.zip.sha256"))
    held = [s.with_suffix("") for s in sums if s.with_suffix("").is_file()]
    if held:
        tool.update(path=str(held[0]).replace(home, "~", 1), checksumFile=(str(held[0]) + ".sha256").replace(home, "~", 1))
    elif sums:
        tool["checksumFile"] = str(sums[0]).replace(home, "~", 1)
    return tool


# ------------------------------------------------------------------------------------------------- a case

def changed_paths(mirror: Path, revisions: dict, base: str) -> list[str]:
    """Paths relative to this build, as seen by the pinned task."""
    done = subprocess.run(["git", "-C", str(mirror), "diff", "--no-renames", "--name-only", revisions["parent"], revisions["fix"]], capture_output=True, text=True)
    if done.returncode:
        raise Problem(f"the mirror {mirror} cannot compare {revisions['parent']} with {revisions['fix']}: {done.stderr.strip()[-200:]}")
    prefix = base.strip("/") + "/" if base.strip("/") else ""
    return [f[len(prefix):] for f in done.stdout.splitlines() if f.startswith(prefix)]


def landed_classes(mirror: Path, revisions: dict, base: str, layout: dict | None, changed=None,
                   *, include_integration: bool = False, skipped_integration: list[dict] | None = None) -> list[str]:
    """The landed test classes of a case, as the step will find them (excluding integration tests, by
    `case_task.integration_test_marker`, unless `include_integration` is set)."""
    import case_task
    if changed is None:
        changed = changed_paths(mirror, revisions, base)
    prefix = base.strip("/") + "/" if base.strip("/") else ""
    present = {f[len(prefix):] for f in files_at(mirror, revisions["fix"]) if f.startswith(prefix)}
    case_task.use_layout(layout)
    try:
        pom_cache: dict[str, str] = {}
        root_pom: str | None = None
        classes: list[str] = []
        for f in case_task.landed(changed, present):
            module, name = case_task.test_class(f)
            if not include_integration:
                if root_pom is None:
                    root_pom = show(mirror, revisions["fix"], prefix + "pom.xml") or ""
                if module not in pom_cache:
                    parts = [root_pom] if root_pom else []
                    if module and module != ".":
                        mod_pom = show(mirror, revisions["fix"], f"{prefix}{module}/pom.xml")
                        if mod_pom:
                            parts.append(mod_pom)
                    pom_cache[module] = "\n".join(parts)
                text = show(mirror, revisions["fix"], prefix + f) or ""
                marker = case_task.integration_test_marker(f, text, pom_cache[module])
                if marker:
                    if skipped_integration is not None:
                        skipped_integration.append({"module": module, "class": name, "path": f, "marker": marker})
                    continue
            classes.append(name)
        return classes
    finally:
        case_task.use_layout(None)


def extra_jar_modules(changed: list[str], runtime: bool | list[str]) -> list[str]:
    """Override the worker's ordinary changed modules when another JAR is needed (Maven or Gradle).

    A caller can request an unchanged module's runtime scope. Versioned multi-release source sets
    (`src/main/java17/...`, `src/main/java21/...`) also contribute to their owning JAR.
    """
    import case_task
    versioned = {m[1] or "." for path in changed
                 if (m := re.fullmatch(r"(?:(.+)/)?src/main/java[1-9][0-9]*/.+\.java", path))}
    requested = runtime if isinstance(runtime, list) else []
    if not versioned and not requested:
        return []
    ordinary, _ = case_task.modules_of(changed, resources=True)
    modules = versioned.union(ordinary)
    if not modules.issuperset(requested):
        return list(dict.fromkeys([*requested, *sorted(modules)]))
    return sorted(modules) if versioned else []


gradle_jar_modules = extra_jar_modules


def options_of(case: dict) -> dict | None:
    """A case's template options, or None for a case that does not use the template. `"template": "landed-tests"`,
    or `{"task": "landed-tests", ...}` with what only the case can say: `tool` (`"maven"` or `"gradle"`, overriding
    auto-detection on dual-build repos without needing a profile commit), `tests` (MODULE:CLASS, for a landing that
    changed no test), `skipTests`, `jarModules`, `parentFailures`, `base` (the folder of the tree the build is in),
    `jdk` (the feature version the build tool runs on), `jdkExact` ({feature: the exact release a claim names}),
    `aliases` ([{"offeredAs", "jdk", "judgment"}]), `fetch` (`"resolve"`: a Gradle case's first fetch run only asks for
    what the builds need and makes none), `runtime` (true, or the modules: keep each one's runtime
    closure, for a brief that names a runtime observation), `withoutPrepared` (the profile's prepared files this
    case leaves out, taking their recorded alternative), `repositories` (an explicit repository list that replaces
    the request's `resolveFrom` and the profile's repositories for this case alone), `excludeRepositories` (URLs
    omitted from the request's `resolveFrom` and the profile's repositories for this case alone), and `set` with `why`:
    settings of this case alone, in a profile's words (a flag only this case's claims need; one that readied the task
    belongs in the profile, and the record says so until it is there)."""
    said = case.get("template")
    if said is None:
        return None
    options = {"task": said} if isinstance(said, str) else dict(said)
    if options.get("task", TASK) != TASK:
        raise Problem(f"case {case['case']}: the template has the task {TASK!r}, not {options.get('task')!r}")
    return options


def behavior_digest(mode: str, path=None) -> str:
    """Hash reachable executable syntax, selecting the branch that runs this task.

    Preserve assignment and call order. Module initializers and imports always count. The worker's
    local libraries are part of the implementation too. Historical requests retain their keys.
    """
    class Selected(ast.NodeTransformer):
        def visit_If(self, node):
            if isinstance(node.test, ast.Compare) and isinstance(node.test.left, ast.Name) and node.test.left.id == "tool":
                test = node.test
                if (len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq) and isinstance(test.comparators[0], ast.Constant)
                        and test.comparators[0].value in ("maven", "gradle")):
                    return self.generic_visit(node).body if test.comparators[0].value == mode else self.generic_visit(node).orelse
            if ast.unparse(node.test) == "step.startswith('source-')":
                return node.body if mode == SOURCES else []
            return self.generic_visit(node)

        def visit_FunctionDef(self, node):
            node = self.generic_visit(node)
            if node.name == "built" and mode == SOURCES:
                for index, stmt in enumerate(node.body):
                    if isinstance(stmt, ast.Return):
                        node.body = node.body[:index+1]
                        break
            return node

    module = Selected().visit(ast.parse((path or HERE / "case_task.py").read_text()))
    definitions = {}
    for node in module.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            definitions[node.name] = node
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                for part in ast.walk(target):
                    if isinstance(part, ast.Name):
                        definitions[part.id] = node
    selected = set(module.body) - set(definitions.values())
    if mode == REBUILD:
        # A change to an imported build helper matters to the rebuild even if its entry point stayed the same.
        implementation = ast.parse((HERE / "rebuild.py").read_text())
        selected = {node for node in selected if isinstance(node, (ast.Import, ast.ImportFrom))}
        selected.update(definitions[ref.attr] for ref in ast.walk(implementation)
                        if isinstance(ref, ast.Attribute) and isinstance(ref.value, ast.Name)
                        and ref.value.id == "case_task" and ref.attr in definitions)
    else:
        selected.add(definitions["main"])
    todo = list(selected)
    while todo:
        for ref in ast.walk(todo.pop()):
            if isinstance(ref, ast.Name) and ref.id in definitions and definitions[ref.id] not in selected:
                selected.add(definitions[ref.id])
                todo.append(definitions[ref.id])
    syntax = [mode, *(ast.dump(n) for n in module.body if n in selected)]
    if mode == REBUILD:
        syntax.append(ast.dump(implementation))
    for lib in ("jdk.py", "archives.py", "network_tests.py"):
        syntax.append(ast.dump(ast.parse((HERE / lib).read_text())))
    return hashlib.sha256(json.dumps(syntax).encode()).hexdigest()


CENTRAL = "https://repo.maven.apache.org/maven2/"

TASK_OPTIONS = ("attachedClassifiers", "classpathScopes", "effectivePom", "activeProfiles", "keepMavenPlugins",
                "pluginReports", "consumerCheck", "inspectConfigurations", "failsafe", "testTasks", "buildOnlyTasks",
                "defaultTests")


def mode_problems(settings):
    issues = []
    runtime = settings.get("runtime", False)
    if not isinstance(runtime, bool) and not (isinstance(runtime, list) and all(
            isinstance(m, str) and m and not Path(m).is_absolute() and ".." not in Path(m).parts for m in runtime)):
        issues.append("runtime needs a boolean or a list of relative module paths")
    for name in ("attachedClassifiers", "keepMavenPlugins", "testTasks", "buildOnlyTasks"):
        if name in settings and not (isinstance(settings[name], list) and all(isinstance(v, str) and
                re.fullmatch(r"[a-zA-Z0-9_:][a-zA-Z0-9.:_-]*", v) for v in settings[name])):
            issues.append(f"{name} needs a list of names")
    for name in ("defaultTests", "classpathScopes", "pluginReports"):
        if name in settings and not (isinstance(settings[name], list) and all(isinstance(v, str) and v and
                not v.startswith("/") and ".." not in Path(v).parts for v in settings[name])):
            issues.append(f"{name} needs a list of relative names")
    if "classpathScopes" in settings and not issues and set(settings["classpathScopes"]) - {"runtime","test","compile"}:
        issues.append("classpathScopes may contain runtime, test and compile")
    for name in ("effectivePom", "activeProfiles", "failsafe"):
        if name in settings and not isinstance(settings[name], bool):
            issues.append(f"{name} must be a boolean")
    conf = settings.get("inspectConfigurations", [])
    if not isinstance(conf, list) or not all(
        (isinstance(v, str) and re.fullmatch(r"[\w.-]+", v)) or
        (isinstance(v, dict) and re.fullmatch(r"[\w.-]+", str(v.get("name") or "")) and
         isinstance(v.get("dependencies"), list) and v["dependencies"] and
         all(isinstance(gav,str) and len(gav.split(":")) == 3 for gav in v["dependencies"])) for v in conf):
        issues.append("inspectConfigurations needs names or detached {name, dependencies} rows")
    if settings.get("fetch", "build") not in ("build", "resolve"):
        issues.append("fetch is build (the first fetch run makes the case's own builds) or resolve (it only asks for what they need)")
    check = settings.get("consumerCheck")
    if check is not None and not (check is True or isinstance(check, dict) and bool(check) and set(check) <= {"coordinates", "exclusions"}
            and all(isinstance(values, list) and values and all(isinstance(v,str) and len(v.split(":")) == (3 if k == "coordinates" else 2)
                and re.fullmatch(r"[\w.+:-]+", v) for v in values) for k,values in check.items())):
        issues.append("consumerCheck needs true or {coordinates, exclusions}")
    return issues


def expanded(request: dict, case: dict, folder: str, judgments: list[dict] | None = None, profiles: Path | None = None) -> dict:
    """One case from the template: the tools it adds to the request, what the case then says (its JDK, its tools, its
    door and repositories, its `landed-tests` task), and its spec for the step. Raises Problem where the mirror lacks
    a pin (pin first) or the tree is no build this template knows."""
    options = options_of(case)
    source = next(s for s in request["sources"] if s["name"] == case["source"])
    import storage
    mirror = storage.host_path(source["mirror"])
    revisions = case.get("revisions") or {}
    if set(revisions) != {"fix", "parent"}:
        raise Problem(f"case {case['case']}: the template takes a case's two pins, `fix` and `parent`")
    repository = repository_of(source.get("url") or "")
    profile = profile_of(repository, profiles)
    options = {**{name: profile[name] for name in TASK_OPTIONS if name in profile}, **options}
    if bad := mode_problems(options):
        raise Problem("; ".join(bad))
    base = (options.get("base") or profile.get("base") or "").strip("/")
    forced = options.get("tool") or profile.get("tool")
    if forced is not None and forced not in ("maven", "gradle"):
        raise Problem(f"case {case['case']}: template tool must be 'maven' or 'gradle', not {forced!r}")
    seen = {side: detect(mirror, commit, base, preferred=forced) for side, commit in revisions.items()}
    tool = forced or seen["fix"]["tool"]
    if tool is None:
        raise Problem(f"case {case['case']}: its tree at {revisions['fix']} has neither a pom.xml nor a Gradle build" + (f" under {base}" if base else "")
                      + ": the template builds Maven and Gradle projects (write the task yourself, or name the tool in the repository's profile)")
    compile_pin = options.get("jdkById",{}).get(options.get("buildJdkId"),{})
    explicit_jdk = options.get("jdk") or compile_pin.get("feature") or profile.get("jdk") or seen["fix"]["daemonJvm"]
    run_on = int(explicit_jdk or (21 if tool == "maven" else 25))
    branch = options.get("branch") or case.get("branch", "")
    rule_matched = False
    if not options.get("jdk") and not compile_pin:
        for rule in profile.get("jdkRules", []):
            when = rule["when"]
            at = lambda name: show(mirror,revisions["fix"],(base+"/" if base else "")+name)
            if (matches_build(when, at, branch, run_on) and all(at(p) is not None for p in when.get("pathExists",[]))
                    and all(at(p) is None for p in when.get("pathAbsent",[]))):
                run_on = rule["jdk"]
                rule_matched = True
                break
    ci_used = None
    if not explicit_jdk and not rule_matched and (ci_hint := seen["fix"].get("ciJdk")):
        run_on = int(ci_hint["feature"])
        ci_used = ci_hint
    wrappers = [fact["wrapper"]["version"] for fact in seen.values() if fact.get("wrapper")]
    if tool == "gradle" and not options.get("jdk") and not compile_pin and not all(gradle_runs_on(v, run_on) for v in wrappers):
        # Not a failure to repair afterwards: Gradle says which Java it runs on. The project's own choice comes first.
        hint = seen["fix"].get("ciJdk") or {}
        # (A toolchain of the build is what it compiles with, and says nothing of the Java that runs it.)
        for feature, said_by in [(hint.get("feature"), hint.get("source")), *((n, "the newest long-term release it runs on") for n in (25, 21, 17, 11, 8))]:
            if feature and all(gradle_runs_on(v, feature) for v in wrappers):
                ci_used = {"feature": feature, "source": f"{said_by}, since Gradle {' and '.join(dict.fromkeys(wrappers))} doesn't run on JDK {run_on}"}
                run_on = feature
                break
    if tool == "maven":
        bounds = [fact.get("javaBounds", (0, None)) for fact in seen.values()]
        low = max(v[0] for v in bounds)
        high = min((v[1] for v in bounds if v[1] is not None), default=None)
        selected = max(run_on, low)
        if high is not None:
            selected = min(high, selected)
        if selected < low or selected != run_on and options.get("jdk"):
            raise Problem(f"case {case['case']}: build JDK {run_on} conflicts with the root Maven requirements {bounds}")
        if selected != run_on:
            ci_used = None
        run_on = selected
    aliases = list(options.get("aliases") or [])
    for alias in aliases:
        call = (judgments or [])[alias["judgment"] - 1] if isinstance(alias.get("judgment"), int) and 0 < alias["judgment"] <= len(judgments or []) else None
        if not call or call.get("rely") != "may-not":
            raise Problem(f"case {case['case']}: a JDK is offered as another version ({alias.get('jdk')} as {alias.get('offeredAs')}) only by a judgment call on "
                          "record that a domain agent may not rely on the build's toolchain (`setup.py judge ... --rely may-not`, then `\"judgment\": N`)")
    aliased = {int(a["offeredAs"]) for a in aliases}
    exact = {int(k): v for k, v in (options.get("jdkExact") or {}).items()}
    features = sorted(({run_on} | set(seen["fix"]["toolchains"]) | set(seen["parent"]["toolchains"]) | set(profile.get("toolchains") or []) | set(exact)) - aliased)
    held = machine_jdks()
    features = sorted(set(features) | set(options.get("jdkFeatures", [])))
    jdks = []
    for feature in features:
        requirements = [pin for pin in case.get("planPins", []) if pin.get("feature") == feature and not pin.get("jdkId")]
        vendors = {p["vendor"] for p in requirements if p.get("vendor")}
        trees = {p["treeSha256"] for p in requirements if p.get("treeSha256")}
        if len(vendors) > 1 or len(trees) > 1:
            raise Problem(f"conflicting JDK {feature} identities. Give each release a distinct jdkId")
        candidates = [j for j in held if j["feature"] == feature and (not vendors or j.get("implementor") in vendors)]
        if trees:
            import readiness
            candidates = [j for j in candidates if readiness.read_digest(Path(j["path"]).expanduser())[0] in trees]
        selected = jdk_for(feature, exact.get(feature), candidates)
        if selected["kind"] == "jdk-distribution" and vendors - {"Eclipse Adoptium", "temurin"}:
            raise Problem(f"no installed {next(iter(vendors))} JDK {feature} matches the plan. Name its pinned distribution")
        jdks.append(selected)
    for ident, requirement in (options.get("jdkById") or {}).items():
        if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9._-]*", ident):
            raise Problem(f"invalid JDK tool id {ident}")
        vendor = requirement.get("vendor")
        candidates = [j for j in held if not vendor or j.get("implementor") == vendor]
        if requirement.get("treeSha256"):
            import readiness
            candidates = [j for j in candidates if j["feature"] == requirement["feature"] and
                          readiness.read_digest(Path(j["path"]).expanduser())[0] == requirement["treeSha256"]]
        jdk = jdk_for(requirement["feature"], requirement.get("version"), candidates)
        if jdk.get("kind") == "jdk-distribution":
            if vendor and vendor not in ("Eclipse Adoptium", "temurin"):
                raise Problem(f"no installed {vendor} JDK matches {ident}. Name its pinned distribution")
            jdk["as"] = f"downloads/{ident}.tar.gz"
        jdk["id"] = ident
        previous = next((j for j in jdks if j["id"] == ident), None)
        if previous and previous != jdk:
            raise Problem(f"two releases share the JDK id {ident}")
        if not previous:
            jdks.append(jdk)
    if ident := options.get("buildJdkId"):
        selected = next((j for j in jdks if j["id"] == ident), None)
        if not selected or selected["feature"] != run_on:
            raise Problem(f"the pinned compiler {ident} is incompatible with the build JDK {run_on}")
        jdks = [selected, *(j for j in jdks if j is not selected and (j["feature"] != run_on
                          or j["id"] in options["jdkById"] or run_on in exact))]
    tools = [{"id": j["id"], "kind": "jdk", "path": j["path"]} if j["kind"] == "jdk" else {**j, "autoInstall":True} for j in jdks]
    without = list(options.get("withoutPrepared") or [])
    unknown = [name for name in without if name not in {p["id"] for p in profile.get("prepared") or []}]
    if unknown:
        raise Problem(f"case {case['case']}: `withoutPrepared` names no prepared file of {repository}'s profile: {', '.join(unknown)}")
    files, prepared = prepared_for(profile, mirror, revisions, base, without)
    tools += files
    spec = {"schema": "itl-case-task/v1", "case": case["case"], "repository": repository, "mirror": source["mirror"], "revisions": revisions, "tool": tool,
            "jdk": next(j["id"] for j in jdks if j["feature"] == run_on),
            **({"branch":branch} if branch else {}),
            "jdks": [{"id": j["id"], "feature": j["feature"], **({"version": j["version"]} if j.get("version") else {}),
                      **({"path": j["path"]} if j["kind"] == "jdk" else {"archive": j["as"]})} for j in jdks],
            "settings": [{k: s[k] for k in ("id", "set", "when", "reason", "seenAt", "judgment") if k in s} for s in profile.get("settings") or []]
                        + ([{"id": "this-case", "set": options["set"], "reason": options.get("why") or "the request says so for this case"}] if options.get("set") else []),
            **({"viewEnv": (request.get("operation") or {}).get("view", {}).get("env")} if (request.get("operation") or {}).get("view", {}).get("env") else {}),
            **({"aliases": aliases} if aliases else {}), **({"base": base} if base else {}),
            **({"layout": {k: profile["layout"][k] for k in ("main", "test", "names") if profile["layout"].get(k)}} if profile.get("layout") else {}),
            **({"prepared": prepared} if prepared else {}), **({"withoutPrepared": without} if without else {}),
            **{k: options[k] for k in ("tests", "skipTests", "jarModules", "parentFailures", "runtime", *TASK_OPTIONS) if options.get(k)}}
    if tool == "maven":
        by_side = {}
        for side, revision in revisions.items():
            wrapper = seen[side].get("mavenWrapper")
            if wrapper:
                identity = hashlib.sha256(json.dumps(wrapper, sort_keys=True).encode()).hexdigest()[:16]
                ident = f"maven-wrapper-{wrapper['version']}-{identity}"
                dest = f"downloads/{ident}/{wrapper['filename']}"
                maven = {"id": ident, "kind": "maven-distribution", "version": wrapper["version"], "as": dest,
                         "wrapperOf": {"source": case["source"], "revision": revision, **({"base": base} if base else {})},
                         "url": wrapper["url"], **({"sha256": wrapper["sha256"]} if wrapper.get("sha256") else {})}
                by_side[side] = {"archive": dest, "version": wrapper["version"]}
            else:
                maven = maven_tree()
                if maven is None:
                    raise Problem(f"case {case['case']}: no Maven wrapper at {revision} and this machine holds no Maven to build with")
                by_side[side] = {"path": maven["path"]}
            if maven["id"] not in {t["id"] for t in tools}:
                tools.append(maven)
        if all("path" in row for row in by_side.values()):
            spec["maven"] = by_side["fix"]["path"]
        else:
            spec["mavenBySide"] = by_side
    else:
        for side, commit in revisions.items():
            wrapper = seen[side]["wrapper"]
            if wrapper is None:
                raise Problem(f"case {case['case']}: its {side} at {commit} has no Gradle wrapper to name a distribution")
            named = gradle_tool(wrapper["version"], wrapper["kind"], case["source"], commit)
            if base:
                named["wrapperOf"]["base"] = base
            if named["id"] not in {t["id"] for t in tools}:
                tools.append(named)
    # A landing that changed no test class, in a case that names none: there is no test to hold the task to, and it
    # is ready at the level `builds`, with the jars of both pins. (A task promised tests it could not have: Guava
    # #8921 changed two production files alone, and its setup named the class to run by hand, as a case still may.)
    changed = None
    if not spec.get("jarModules") and not profile.get("layout"):
        changed = changed_paths(mirror, revisions, base)
        # Keep the existing build task and its cache key for all unaffected cases.
        if modules := extra_jar_modules(changed, spec.get("runtime", False)):
            spec["jarModules"] = modules
    skipped_it: list[dict] = []
    found_landed = [] if options.get("tests") else landed_classes(
        mirror, revisions, base, profile.get("layout"), changed,
        include_integration=bool(options.get("failsafe")), skipped_integration=skipped_it,
    )
    runs_tests = bool(options.get("tests") or found_landed)
    if not runs_tests and options.get("defaultTests"):
        spec["tests"] = options["defaultTests"]
        runs_tests = True
    spec_path = f"{folder}/cases/{case['case']}.json"
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    step = lambda name: f'python3 {SCRIPT} {spec_path} {name} "$ITL_READINESS_OUT"'      # noqa: E731
    out = f"{folder}/out/{case['case']}/{TASK}"
    heavy = tool == "gradle"
    resolve_first = heavy and options.get("fetch") == "resolve"
    stated = {k: v for k, v in (profile.get("resources") or {}).items() if k not in SAID}
    resources = stated or ({"cpus": 4, "memory": "6G", "duration": "20m"} if heavy else {"cpus": 2, "memory": "4G", "duration": "15m"})
    outputs = [f"{kind}-{name}.json" for name in ("fix", "parent") for kind in ("tests", "artifacts")] + ["tests-transplant.json"]
    outputs += [f"{stem}-{side}.{ext}" for flag, stem, ext in (
        ("effectivePom", "effective-pom", "xml"), ("activeProfiles", "active-profiles", "txt"),
        ("consumerCheck", "consumer", "json"), ("pluginReports", "plugin-reports", "json"))
        if options.get(flag) for side in ("fix","parent")]
    # An inventory of the archives a side built: its receipt then records each archive at both levels, so that the
    # job's own build of the same pin is bound to the build the resolution proved (jobs/archives.py). Also retain the
    # built artifacts folder by tree digest when present so domain workers verify and reuse setup JARs without rebuilding.
    declared = [{"path": o, **({"archives": True} if o.startswith("artifacts-") else {})} for o in outputs]
    declared.append({"path": "artifacts", "tree": True, "optional": True})
    snaps = declared_snapshots(mirror, revisions["fix"], base)
    task = {"name": TASK, "level": "tests-run" if runs_tests else "builds", "independent": True, "timeout": int(profile.get("timeout") or (5400 if heavy else 3600)),
            "title": f"{case['case']}: build the jars" + (" and run the landed test classes" if runs_tests else "") + ", at the fix and at the parent (the task template)",
            # The transplant is evidence and brings nothing the two pins didn't, so the fetch run leaves it out.
            "steps": [{"name": name, "run": step(name)} for name in ("fix", "parent", "transplant")],
            "fetchSteps": [{"name": name, "run": step(name)} for name in (("resolve-fix", "resolve-parent") if resolve_first else ("fix", "parent"))],
            **({"tests": {"reports": [f"reports/{side}/**/TEST-*.xml" for side in (("fix",) if options.get("parentFailures") == "allowed" else ("fix", "parent"))], "min": 1, "setAside": ["tests-fix.json"]}} if runs_tests else {}), "outputs": declared, "resources": resources,
            # (The step's own code is part of what an operation describes: a receipt says that this step made the task
            # ready, and a step that has learned to keep more since is another operation, resolved again. Until
            # 2026-12-03 a changed step met the receipt of the old one, ready, and nothing ran.)
            "describes": {"template": SCRIPT, "templateSha256": behavior_digest(tool),
                          "spec": {"path": spec_path, "sha256": digest}, "build": f"{tool} on JDK {run_on}",
                          **({"jdkFrom": f"{ci_used['source']} (JDK {ci_used['feature']})"} if ci_used else {}),
                          **({"snapshots": snaps} if snaps else {}),
                          **({"skippedIntegrationTests": skipped_it} if skipped_it else {}),
                          **({} if runs_tests else {"tests": (
                              "none: the landing only changed integration tests excluded from unit runs ("
                              + ", ".join(f"{r['class']} ({r['marker']})" for r in skipped_it)
                              + "), so the task builds and is ready at the level builds"
                              if skipped_it else
                              "none: the landing changed no test class and the case names none, so the task builds and is ready at the level builds"
                          )}),
                          "checkout": "each pin fetched by its id from the bare mirror into a repository of the step's own (depth 1), then checked out",
                          "parentSide": "decided by the step: build-only where the parent holds none of the landed test classes, or its copies run no test",
                          "agentPreload": "Byte Buddy's agent is loaded at the start of a test JVM whose class path holds it",
                          **({"gradleHome": "the step's own, kept between a resolution's rounds"} if heavy else {}),
                          **({"prepared": [{k: p[k] for k in ("id", "opens", "from", "sides") if k in p} | {"how": " and ".join(
                              ([f"answered on loopback at the address the build opens"] if p.get("serve") else []) + ([f"laid at {', '.join(p['at'])}"] if p.get("at") else []))}
                              for p in prepared]} if prepared else {}),
                          **({"withoutPrepared": without} if without else {}),
                          **({"runtime": "the runtime closure of " + ("each changed module" if options["runtime"] is True else ", ".join(options["runtime"]))
                              + " is kept: its sibling modules' jars at the same pin, and the resolved runtime scope by coordinates and digest"} if options.get("runtime") else {}),
                          "profile": {"repository": repository, "settings": [s["id"] for s in spec["settings"]]},
                          **({"aliases": aliases} if aliases else {})},
            # The resolution built both pins with no network and kept what it built. The job reads that back.
            "consumer": {"purpose": "build", "steps": [{"name": "verify-kept", "run": f"python3 {SCRIPT} {spec_path} verify {out}", "phase": "build"}],
                         "outputs": [f"{out}/{o}" for o in [*outputs, "kept.json"]], "resources": {"cpus": 1, "memory": "1G", "duration": "2m"},
                         "expected": "the archives that the resolution built with no network are here, each as its inventory names it"}}
    # The case's operation: what the case itself says stays, the door is the template's, and its repositories are
    # the request's, then the profile's as it is now, then what the case names beyond them — unless the case scopes
    # its own repositories (`repositories` to replace, or `excludeRepositories` to drop batch/profile entries).
    # (An expansion is run again, and what the one before wrote is then in the case: a profile's new repository must
    # still reach it, while excluded or replaced entries stay out.)
    if options.get("repositories") is not None and options.get("excludeRepositories") is not None:
        raise Problem(f"case {case['case']}: set either template `repositories` or `excludeRepositories`, not both")
    for repo_key in ("repositories", "excludeRepositories"):
        if options.get(repo_key) is not None:
            vals = options[repo_key]
            if not isinstance(vals, list) or not vals or not all(isinstance(u, str) and re.match(r"(https?|file)://", u) for u in vals):
                raise Problem(f"case {case['case']}: template `{repo_key}` must be a non-empty list of repository URLs")
    own = dict(case.get("operation") or {})
    existing_door = {**request.get("operation",{}).get("door",{}), **own.pop("door", {})}
    prior_repos = own.pop("repositories", None) or []
    if options.get("repositories") is not None:
        effective_repos = list(dict.fromkeys(options["repositories"]))
        explicit_repos = True
    else:
        excluded = {r.rstrip("/") for r in (options.get("excludeRepositories") or [])}
        base_repos = [*(request.get("resolveFrom") or []), *[r for r in profile.get("repositories") or [] if r not in (request.get("resolveFrom") or [])]]
        filtered = [r for r in base_repos if r.rstrip("/") not in excluded]
        beyond = [r for r in prior_repos if r not in base_repos and r.rstrip("/") not in excluded]
        effective_repos = filtered + beyond
        explicit_repos = bool(profile.get("repositories") or beyond or excluded)
    # What the door takes by a digest of the profile's: its pins, and a prepared file where the build also asks a
    # repository for it (the same file, vouched for once). And the Ivy repositories the build names.
    pins = [{k: p[k] for k in ("path", "url", "sha256", "sha512") if k in p} for p in profile.get("pins") or []]
    for entry in profile.get("prepared") or []:
        for version, digest_ in sorted((entry.get("sha256") or {}).items()):
            address = (entry.get("from") or entry["url"]).replace("{version}", version)
            under = next((r for r in effective_repos if address.startswith(r.rstrip("/") + "/")), None)
            if under and not any(p.get("path") == address[len(under.rstrip("/")) + 1:] for p in pins):
                pins.append({"path": address[len(under.rstrip("/")) + 1:], "sha256": digest_})
    # Under their own names too: a test may ask a repository from its own JVM, past the build tool.
    names = sorted({r.rstrip("/") + "/" for r in (CENTRAL, *effective_repos) if re.fullmatch(r"https://[a-z0-9.-]+(/[\w.-]+)*/?", r)}) if runs_tests else []
    held_by = [{k: row[k] for k in ("repository", "groups", "absent") if k in row} for row in profile.get("content") or []]
    door = {"tools": [tool], **({"pins": pins} if pins else {}), **({"ivy": [row["url"] for row in profile["ivy"]]} if profile.get("ivy") else {}),
            **({"content": held_by} if held_by else {}), **({"names": names} if names else {})}
    for key, prior in existing_door.items():
        if isinstance(prior, list):
            items = list(door.get(key,[]))
            door[key] = items + [row for row in prior if row not in items]
        else:
            door.setdefault(key,prior)
    more, more_tools, more_specs = [], [], {}
    if case.get("rebuild"):
        rebuilt = rebuild_task(request, case, folder, spec["jdk"], spec["jdks"], door=door,
                               repositories=effective_repos, resources=options.get("rebuildResources") or profile.get("rebuildResources"))
        more, more_tools, more_specs = [rebuilt["task"]], rebuilt["tools"], {rebuilt["specPath"]: rebuilt["spec"]}
        tools += [t for t in more_tools if t["id"] not in {x["id"] for x in tools}]
    return {"tools": tools, "spec": spec, "specPath": spec_path, "task": task, "tasks": more, "specs": more_specs,
            "case": {"jdk": spec["jdk"], "tools": [t["id"] for t in tools],
                     "operation": {**own, "door": door, **({"repositories": effective_repos} if explicit_repos else {})}}}


def rebuild_task(request: dict, case: dict, folder: str, jdk: str, jdks: list[dict], *, door=None, repositories=None, resources=None) -> dict:
    """The task that rebuilds a case's unreleased inputs from their own repositories (jobs/rebuild.py): each a
    Maven or Gradle project, built in the order the case lists them at the revision the pin job chose by `REBUILD_RULE`, and
    what they install laid as one tree in Maven's layout, which a resolution keeps by its digest and the case's
    other tasks read at the door. The pinned revision of an active project routinely takes inputs its project never
    released (a SNAPSHOT parent, a sibling repository's SNAPSHOT), and no repository serves those for long: two of
    guided-java-pr-calibration-10's ten cases were withheld for want of them."""
    maven = maven_tree() if any(row.get("tool", "maven") == "maven" for row in case["rebuild"]) else None
    spec_path = f"{folder}/cases/{case['case']}.rebuild.json"
    by_name = {s["name"]: s for s in request["sources"]}
    view_env = ((request.get("operation") or {}).get("view") or {}).get("env")
    spec = {"schema": "itl-rebuild/v1", "case": case["case"], "lock": f"{folder}/input-lock.json", "jdk": jdk, "jdks": jdks, **({"maven": maven["path"]} if maven else {}),
            "rule": REBUILD_RULE, **({"viewEnv": view_env} if view_env else {}),
            "inputs": [{"source": row["source"], "mirror": by_name[row["source"]]["mirror"], "version": row["version"],
                        **{k: row[k] for k in ("branch", "provides", "flags", "tool", "base", "keepMavenPlugins") if row.get(k)}} for row in case["rebuild"]]}
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    out = f"{folder}/out/{case['case']}/{REBUILD}"
    names = ", ".join(row["source"] for row in case["rebuild"])
    task = {"name": REBUILD, "level": "builds", "timeout": 3600, "tools": [*(j["id"] for j in jdks), *([maven["id"]] if maven else [])],
            "title": f"{case['case']}: rebuild its unreleased inputs ({names}) from their own repositories",
            "steps": [{"name": "rebuild", "run": f'python3 {REBUILD_SCRIPT} {spec_path} "$ITL_READINESS_OUT"'}],
            # The tree is a folder the resolution keeps by its digest; the inventory beside it names every file of it.
            "outputs": [{"path": "rebuilt.json"}, {"path": "rebuilt", "tree": True}],
            "resources": resources or {"cpus": 2, "memory":"2G", "duration":"5m"},
            "operation": {"door": {**(door or {}), "tools": list(dict.fromkeys(
                [*(door or {}).get("tools",[]), *(row.get("tool","maven") for row in case["rebuild"])]))},
                **({"repositories":repositories} if repositories else {})},
            "describes": {"template": REBUILD_SCRIPT, "templateSha256": behavior_digest(REBUILD),
                          "recipe": {k:v for k,v in spec.items() if k not in ("case","lock")},
                          "spec": {"path": spec_path, "sha256": digest}, "rule": REBUILD_RULE,
                          "inputs": [{k: row[k] for k in ("source", "branch", "version", "provides", "why") if row.get(k)} for row in case["rebuild"]],
                          "is": "a reconstruction: what the inputs' own repositories build at the chosen revisions, not what their project published"},
            # The resolver already ran the build offline. Its consumer validates the retained inputs.
            "consumer": {"steps": [{"name": "verify-rebuilt", "run": f"python3 {REBUILD_SCRIPT} --verify {out}", "phase": "build"}],
                         "outputs": [f"{out}/rebuilt.json"]}}
    return {"task": task, "spec": spec, "specPath": spec_path, "tools": [maven] if maven else []}


# ------------------------------------------------------------------------------------------------- the ladder

SNAPSHOT_POM = re.compile(r"([A-Za-z0-9_.\-]+):([A-Za-z0-9_.\-]+):([A-Za-z0-9_.\-]+-SNAPSHOT)\b")


def gone_parent(withheld: dict) -> str | None:
    """The SNAPSHOT a withheld task lacked, when that is why it was withheld: no repository of its operation has it."""
    if withheld.get("stage") != "fetch" or withheld.get("outcome") != "absent":
        return None
    m = SNAPSHOT_POM.search(str(withheld.get("why") or ""))
    return ":".join(m.groups()) if m else None


def exact_sources_task(case: dict, folder: str, gone: str) -> dict:
    """The task that builds a case's changed module from its exact pinned sources (jobs/case_task.py, `source-*`)."""
    spec_path = f"{folder}/cases/{case['case']}.json"
    step = lambda name: f'python3 {SCRIPT} {spec_path} {name} "$ITL_READINESS_OUT"'      # noqa: E731
    return {"name": SOURCES, "level": "builds", "independent": True, "timeout": 1800,
            "title": f"{case['case']}: the changed module from its exact pinned sources, at the fix and at the parent ({gone} has gone)",
            "steps": [{"name": "source-fix", "run": step("source-fix")}, {"name": "source-parent", "run": step("source-parent")}],
            "outputs": [{"path": "artifacts-fix.json", "archives": True}, {"path": "artifacts-parent.json", "archives": True},
                        {"path": "artifacts", "tree": True, "optional": True}],
            "resources": {"cpus": 2, "memory": "4G", "duration": "10m"},
            "describes": {"template": SCRIPT, "templateSha256": behavior_digest(SOURCES), "how": "javac over the module's own sources, resources and version template; its declared dependencies through the door",
                          "because": f"the build's parent {gone} is gone from every repository the request names"}}


def release_candidates(mirror: Path, revision: str, changed: list[str], repositories: list[str]) -> list[dict]:
    """The releases that may hold a SNAPSHOT pin's changed files: the release of its own version and the ones beside
    it, by the coordinates the pin's own POM states, at the first repository of the request that is not a mirror on
    this machine (Maven Central where it names none)."""
    modules = sorted({re.sub(r"/?src/main/java(?:[1-9][0-9]*)?/.*", "", f) for f in changed if re.search(r"src/main/java(?:[1-9][0-9]*)?/", f)})
    module = modules[0] if len(modules) == 1 else ""
    text = show(mirror, revision, f"{module}/pom.xml" if module else "pom.xml")
    if text is None:
        return []
    block = re.sub(r"<parent>.*?</parent>", "", text, flags=re.S)
    parent = re.search(r"<parent>(.*?)</parent>", text, re.S)
    first = lambda name, where: (m.group(1).strip() if (m := re.search(rf"<{name}>([^<]+)</{name}>", where or "")) else None)      # noqa: E731
    head = block.split("<dependencies>")[0].split("<build>")[0].split("<properties>")[0]
    group = first("groupId", head) or first("groupId", parent.group(1) if parent else "")
    artifact, version = first("artifactId", head), first("version", head) or first("version", parent.group(1) if parent else "")
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)-SNAPSHOT", version or "")
    if not (group and artifact and m):
        return []
    major, minor, patch = map(int, m.groups())
    versions = [f"{major}.{minor}.{p}" for p in (patch - 1, patch, patch + 1) if p >= 0]
    base = next((r for r in repositories if r.startswith("https://")), CENTRAL).rstrip("/") + "/" + group.replace(".", "/") + "/" + artifact
    return [{"coordinates": f"{group}:{artifact}:{v}", "sources": [f"{base}/{v}/{artifact}-{v}-sources.jar"], "jar": [f"{base}/{v}/{artifact}-{v}.jar"]} for v in versions]
