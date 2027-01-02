"""Trusted checks for the disposable Markdown pilot. Never import or execute a producer file."""
from __future__ import annotations

from hashlib import sha256
import json
import re
import subprocess

from factory.base.refs import encoded, WriterError
from factory.landing import writer_workspace
from factory.services import watcher_gate_git as graph, watcher_gate_paths as paths

ROOTS = ["docs"]
# The pilot never accepts a change below these by itself, also where a file has gone or will go in a move (build/libs/layout.py).
RUNNER = ["build", "factory", "lib/tools", "llm-dlc/tools", "planning", "projects"]
DOCUMENT = re.compile(r"docs/[a-zA-Z0-9_-]{1,64}\.md")
MAX_FILES, MAX_BYTES = 64, 256 << 10

# This is the entire quick suite of the invented repository. The candidate contributes data only.
# Check every document together, even if the last commit is empty or only removed a document.
SUITE = r"""
import hashlib,json,os,sys
raw=sys.stdin.buffer.read()
data=json.loads(raw)
assert not os.listdir('.') and not os.path.exists('/.git') and 'GIT_DIR' not in os.environ
checks=['lint','headings','distinct-headings']
result=dict(inputs=hashlib.sha256(raw).hexdigest(),selected=checks,executed=[],failed=[])
if sys.argv[1]=='run':
    docs=data['documents']
    checks={
        'lint': all(s.endswith('\n') and all(line==line.rstrip() for line in s.splitlines())
                    and '\x00' not in s for s in docs.values()),
        'headings': all(s.startswith('# ') and s.splitlines()[0][2:].strip() for s in docs.values()),
        'distinct-headings': len({s.split('\n')[0].casefold() for s in docs.values()})==len(docs),
    }
    result.update(executed=list(checks),failed=[k for k,v in checks.items() if not v])
print(json.dumps(result))
"""


def require(condition, reason):
    if not condition:
        raise WriterError(reason)


def changed(writer, line, incoming):
    """All introduced edges, including reverts, without changes already on the admitted side."""
    rows = writer.call("rev-list", "--parents", "--max-count="+str(MAX_FILES+1),
                       incoming, "--not", line).decode().splitlines()
    require(0 < len(rows) <= MAX_FILES, "history.bounds")
    added = {row.split()[0] for row in rows}
    for row in rows:
        rev, *parents = row.split()
        require(0 < len(parents) <= 2, "history.parents")
        for parent in set(parents) - added or parents:
            yield from graph.changes(writer.call, parent, rev).items()


def scope(writer, line, incoming):
    """Exclude untrusted paths before running any merge helper."""
    for name, mode in changed(writer, line, incoming):
        require(not paths.reason(name, {tuple(mode)}, RUNNER) and DOCUMENT.fullmatch(name),
                "paths.outside-pilot")


def ranges(proposal, objects):
    """An explicit comparison with the line, plus each introduced commit against every parent."""
    sides = [{"base": parent, "revision": revision, "paths": sorted(delta)}
             for revision, comparisons in sorted(objects["edges"].items())
             for parent, delta in sorted(comparisons.items())]
    combined = dict(base=proposal["expectedLine"], revision=proposal["candidate"], paths=sorted(objects["combined"]))
    # Diffing the merge against its second parent also shows previously admitted line changes.
    # Retain those comparisons, but classify only newly introduced paths.
    _, touched = graph.coverage(proposal, objects)
    return dict(combined=combined, sides=sides, paths=sorted(touched))


def snapshot(writer, proposal, objects):
    """Take immutable bytes by blob ID. The only mutable files in this pilot are plain documents."""
    evidence = ranges(proposal, objects)
    require(evidence["paths"] and all(DOCUMENT.fullmatch(p) for p in evidence["paths"]), "paths.incomplete")
    docs, size = {}, 0
    for raw in writer.call("ls-tree", "-rlz", proposal["tree"], "--", "docs").split(b"\0"):
        if not raw:
            continue
        fields, path = raw.decode().split("\t", 1)
        mode, kind, oid, length = fields.split()
        size += int(length)
        require(mode == "100644" and kind == "blob" and DOCUMENT.fullmatch(path)
                and len(docs) < MAX_FILES and size <= MAX_BYTES, "snapshot.bounds")
        docs[path] = writer.call("cat-file", "blob", oid).decode("utf-8")
    return dict(version=1, suite=sha256(SUITE.encode()).hexdigest(), tree=proposal["tree"],
                parents=objects["graph"][proposal["candidate"]], ranges=evidence, documents=docs)


def _child(raw, action):
    # An empty mount namespace gets only the interpreter, a new home and the input on stdin.
    command = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
               "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64",
               "--dev", "/dev", "--tmpfs", "/case", "--chdir", "/case"]
    for name in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                 "ITL_TRANSFERS_HOME", "ITL_ORIGINALS_HOME", "ITL_ORIGINALS_CACHE", "ITL_ORIGINALS_STORE"):
        command += ["--setenv", name, ("dir:" if name == "ITL_ORIGINALS_STORE" else "") + "/case/" + name]
    try:
        result = subprocess.run([*command, "/usr/bin/python3", "-I", "-B", "-c", SUITE, action],
                                input=raw, capture_output=True, check=True, timeout=5)
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise WriterError("verification.incomplete") from None


def quick(data):
    raw = encoded(data).encode()
    stamp = sha256(raw).hexdigest()
    plan = _child(raw, "--dry-run")
    require(plan == dict(inputs=stamp, selected=["lint", "headings", "distinct-headings"], executed=[], failed=[]),
            "selection.unknown")
    run = _child(raw, "run")
    require(run["inputs"] == stamp and run["selected"] == run["executed"] == plan["selected"], "run.incomplete")
    return dict(run, firstAttempt=True, tree=data["tree"], parents=data["parents"], ranges=data["ranges"],
                status="failed" if run["failed"] else "passed")


def guards(root, proposal, objects):
    result = dict(state="clean", tree=proposal["tree"], history="checked", issues=[], errors=0)
    for parent in dict.fromkeys([proposal["expectedLine"], *objects["graph"][proposal["candidate"]]]):
        require(writer_workspace._guard_preview(root, parent, proposal["candidate"]) == result, "guards.unknown")
    return result
