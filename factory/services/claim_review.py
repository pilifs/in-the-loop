"""The watcher's proof review check. Read committed verdicts and expose counts only."""
import json
import re

import git_objects

RUN = re.compile(r"(?:verification/results/.+?/outputs/)?verification/experiments/(proof-\d\d-[^/]+)/runs/[^/]+/[^/]+/(.+)")
OUTPUT = re.compile(r"verification/results/\d{4}/\d\d/\d\d/[^/]+/outputs/(.+)")
SETUP = ("verification/readiness/", "verification/setups/", "verification/batches/")


class OlderSummary(ValueError):
    """A summary with `rows`, from before a summary listed its `checks`. This reader finds no verdicts in it."""


def claims(part, data):
    """Use the same review names for a full result, a summary and a partial job."""
    doc = json.loads(data)

    def check(name, verdict, jvm=None):
        if verdict not in {"refuted", "violation", "established", "verified", "open", "undecided", "unverifiable", None}:
            raise ValueError("unknown verdict")
        if verdict in ("refuted", "violation") or jvm and (jvm.get("false") or jvm.get("threw")):
            if not name or any(c.isspace() for c in name):
                raise ValueError("unreadable claim name")
            yield name

    if part == "result.json":
        for name, answers in doc["answers"].items():
            for side, answer in answers.items():
                if side != "parent":
                    yield from check(name, (answer.get("strict") or {}).get("verdict"), answer.get("jvm"))
    elif part == "summary.json":
        if "checks" not in doc and "rows" in doc:
            raise OlderSummary("a summary of the older layout")
        for row in doc["checks"]:
            if row["side"] != "parent":
                yield from check(f"{row['id']}/{row['side']}", row["outcome"])
    else:
        name, side = part[4:-5].rsplit("-", 1)
        if side != "parent":
            for answer in doc if isinstance(doc, list) else [doc]:
                yield from check(f"{name}/{side}", answer["verdict"])


def tree(root, commit):
    result = git_objects.git(root, "ls-tree", "-rz", commit, "--", "verification/experiments", "verification/results")
    result.check_returncode()
    rows = {}
    for entry in result.stdout.split(b"\0"):
        if entry:
            header, path = entry.split(b"\t", 1)
            rows[path.decode()] = header.split()[2].decode()
    return rows


def review(root, base, revision, reviewed):
    paths = tree(root, revision)
    public = tree(root, base)
    briefs, seen, inputs = set(), set(), []
    for path, oid in paths.items():
        if brief := re.match(r"verification/experiments/(proof-\d\d-[^/]+)/", path):
            briefs.add(brief[1])
        if run := RUN.fullmatch(path):
            seen.add(run[1])
            part = run[2]
            if part == "raw.tar.gz" and path.removesuffix(part) + "result.json" in paths:
                continue
            if part not in ("summary.json", "result.json") and not re.fullmatch(r"raw/[^/]+\.json", part):
                raise ValueError("unreadable proof output")
            inputs.append((oid, part, path))
        elif (output := OUTPUT.fullmatch(path)) and path not in public and not output[1].startswith(SETUP):
            raise ValueError("unclassified output")
    if briefs - seen or not inputs:
        raise ValueError("incomplete proof inventory")
    names, by_hand = set(), 0
    known = set(reviewed.read_text().splitlines())
    for (oid, part, path), (_, _, raw) in zip(inputs, git_objects.blobs(root, [(oid, None) for oid, _, _ in inputs]), strict=True):
        try:
            names.update(claims(part, raw))
        except OlderSummary:
            # TODO TEMPORARY, needs a repair (esc-77e6454e1f9149d4858b1a3bf48418db): read the verdicts in `rows` instead. Until then the
            # watcher's list can say `unread:PATH` for a summary that was read by hand. That counts only for the bytes
            # that develop already has, so a new or changed file still stops the push.
            if "unread:" + path not in known or public.get(path) != oid:
                raise
            by_hand += 1
    missing = names - known
    older = f", {by_hand} older summaries read by hand" if by_hand else ""
    return bool(names) and not missing, f"{len(names)} claims, {len(missing)} unreviewed{older}"
