"""A disposable bare Git store for the session release rehearsal. No checkout or transport."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess

from factory.base.places import scratch
from factory.services.session_journal import _environment
from records import layout


MAIN = "refs/heads/main"
DEVELOP = "refs/heads/develop"
TAG = "promotion-alpha/"
SESSION = r"[A-Za-z0-9_-]{1,128}"
MANIFEST = re.compile(rf"(?:llm-dlc/|changes/)?traces/({SESSION})/manifest\.json")
DIGEST = re.compile("[0-9a-f]{64}")


def _require(ok):
    if not ok:
        raise ValueError("invalid release fixture or conflicting Git evidence")


def _job(path):
    result = layout.result_id_of(path)
    _require(result and result[1] == "result.json" and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,254}", result[0]))
    _require(any(path == layout.result_rel(result[0], name) + "/result.json" for name in ("flat", "shards")))
    return result[0]


def _unique(items):
    result = dict(items)
    _require(len(result) == len(items))
    return result


def _manifest(raw, sid):
    """Keep only the current log, children and denials. The inventory of prior logs grants nothing."""
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=lambda _: _require(False))
    _require(type(data) is dict and data.get("session_id", sid) == sid)
    logs, children = data.get("logs", {}), data.get("subagents", [])
    _require(type(logs) is dict and type(children) is list and (logs or children or "log" in data))
    listed, withdrawn = set(), set()
    for item in ([data] if "log" in data else []) + children:
        _require(type(item) is dict and type(item.get("log")) is dict)
        sha = item["log"].get("sha256")
        _require(isinstance(sha, str) and DIGEST.fullmatch(sha))
        listed.add((sid, sha))
    for sha, info in logs.items():
        _require(DIGEST.fullmatch(sha) and type(info) is dict)
        if info.get("withdrawn"):
            withdrawn.add((sid, sha))
    return listed, withdrawn


class _Remote:
    def __init__(self, run):
        self._git = run
        self._commits = set()

    def commit(self, parents=(), files=None, trailers=()):
        """A synthetic snapshot starts from its first parent, also for a merge."""
        _require(len(parents) == len(set(parents)) and set(parents) <= self._commits)
        self._git("read-tree", parents[0] if parents else "--empty")
        entries = []
        for path, content in (files or {}).items():
            _require(MANIFEST.fullmatch(path) or _job(path))
            _require(type(content) is bytes)
            blob = self._git("hash-object", "-w", "--stdin", data=content).decode().strip()
            entries.append(f"100644 {blob}\t{path}\n")
        if entries:
            self._git("update-index", "--index-info", data="".join(entries).encode())
        tree = self._git("write-tree").decode().strip()
        message = f"Fixture revision {len(self._commits)}\n\n"
        for sid, sha in trailers:
            _require(re.fullmatch(SESSION, sid) and (sha is None or re.fullmatch("[a-zA-Z0-9_-]{0,128}", sha)))
            message += f"LLM-Trace: {sid}" + (f" sha256:{sha}" if sha else "") + "\n"
        args = [a for parent in parents for a in ("-p", parent)]
        rev = self._git("commit-tree", tree, *args, data=message.encode()).decode().strip()
        _require(re.fullmatch("[0-9a-f]{40}", rev))
        self._commits.add(rev)
        return rev

    def _update(self, lines):
        self._git("update-ref", "--no-deref", "--stdin", data=lines.encode())

    def seed(self, base):
        _require(base in self._commits)
        self._update(f"create {MAIN} {base}\ncreate {DEVELOP} {base}\n")

    def _refs(self):
        lines = self._git("for-each-ref", "--format=%(refname) %(objectname)").decode().splitlines()
        return dict(line.split() for line in lines)

    def refs(self):
        refs = self._refs()
        return refs.get(MAIN), refs.get(DEVELOP)

    def checkpoint(self, before, head, *, marker=None):
        self.range(before, head)
        if marker is None:
            self._update(f"update {DEVELOP} {head} {before}\n")
        else:
            # The watcher rehearsal needs evidence even if the process stops before
            # it can write a receipt. The marker travels in the same ref transaction.
            _require(DIGEST.fullmatch(marker) and before != head)
            self._git("update-ref", "--no-deref", "--create-reflog", "-m", f"checkpoint {marker}",
                      DEVELOP, head, before)

    def witnessed(self, head, marker):
        _require(head in self._commits and DIGEST.fullmatch(marker))
        log = self._git("reflog", "show", "--format=%H %gs", DEVELOP).decode().splitlines()
        return f"{head} checkpoint {marker}" in log

    def destination(self):
        """The actual disposable store, including replacement at the same path."""
        root = Path(self._git("rev-parse", "--absolute-git-dir").decode().strip())
        stat = root.stat()
        return str(root), stat.st_dev, stat.st_ino, DEVELOP

    def tree(self, rev):
        _require(rev in self._commits)
        return self._git("rev-parse", "--verify", f"{rev}^{{tree}}").decode().strip()

    def contains(self, head, revision):
        _require(head in self._commits and revision in self._commits)
        return revision in self._git("rev-list", head).decode().splitlines()

    def range(self, base, head):
        _require(base in self._commits and head in self._commits)
        self._git("merge-base", "--is-ancestor", base, head)
        return tuple(self._git("rev-list", "--topo-order", head, "--not", base).decode().split())

    def _tree(self, rev):
        tree = {}
        for line in self._git("ls-tree", "-r", rev).decode().splitlines():
            mode, kind, blob, path = line.split()
            _require(mode == "100644" and kind == "blob")
            tree[path] = blob
        return tree

    def inventory(self, base, head, *, all_snapshots=False):
        """Every in-range trailer and job, plus the selected manifests at the exact tip."""
        revisions = self.range(base, head)
        logs, jobs, withdrawn = set(), set(), set()
        trees = {rev: self._tree(rev) for rev in (base, *revisions)}
        manifests = {}
        for rev, tree in trees.items():
            headers, _, body = self._git("cat-file", "commit", rev).decode().partition("\n\n")
            if rev != base:
                for line in body.splitlines()[2:]:
                    pair = re.fullmatch(rf"LLM-Trace: ({SESSION}) sha256:([0-9a-f]{{64}})", line)
                    _require(pair)
                    logs.add(pair.groups())
                first = next((line[7:] for line in headers.splitlines() if line.startswith("parent ")), None)
                prior = trees.get(first, {})
                if first and first not in trees:
                    prior = self._tree(first)
            for path, blob in tree.items():
                if match := MANIFEST.fullmatch(path):
                    sid = match[1]
                    if (sid, blob) not in manifests:
                        listed, denied = _manifest(self._git("cat-file", "blob", blob), sid)
                        manifests[sid, blob] = listed
                        withdrawn.update(denied)
                    if all_snapshots and rev != base:
                        logs.update(manifests[sid, blob])
                elif rev != base and prior.get(path) != blob:
                    jobs.add(_job(path))
        named = {sid for sid, _ in logs}
        for path, blob in trees[head].items():
            if match := MANIFEST.fullmatch(path):
                sid = match[1]
                if sid in named or trees[base].get(path) != blob:
                    logs.update(manifests[sid, blob])
        return logs, jobs, withdrawn

    def _tag(self, base, head, receipt):
        _require(base != head and type(receipt) is bytes and receipt and b"\0" not in receipt)
        self.range(base, head)
        # Bind the lease in the fixture tagger while leaving the receipt byte-exact.
        return (f"object {head}\ntype commit\ntag {TAG}{head}\n"
                f"tagger Fixture {base} <fixture@example.invalid> 946684800 +0000\n\n").encode() + receipt

    def promote(self, base, head, receipt):
        tag = self._git("mktag", data=self._tag(base, head, receipt)).decode().strip()
        self._update(f"verify {DEVELOP} {head}\nupdate {MAIN} {head} {base}\ncreate refs/tags/{TAG}{head} {tag}\n")

    def published(self, base, head, receipt):
        expected = self._tag(base, head, receipt)
        refs = self._refs()
        tag = refs.get(f"refs/tags/{TAG}{head}")
        if tag is None:
            _require(refs.get(MAIN) == base and refs.get(DEVELOP) == head)
            return False
        _require(refs.get(MAIN) == head and self._git("cat-file", "tag", tag) == expected)
        _require(self._git("rev-parse", "--verify", tag + "^{commit}").decode().strip() == head)
        return True


@contextmanager
def rehearsal():
    """Only create a new local object store. Accept no destination, program or configuration."""
    with scratch("session-release-") as folder:
        root = Path(folder).resolve()
        env = _environment(root)
        env.update(GIT_DIR=str(root), GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0",
                   GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
                   GIT_AUTHOR_EMAIL="fixture@example.invalid", GIT_COMMITTER_EMAIL="fixture@example.invalid",
                   GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
        identity = root.stat()

        def run(*args, data=b""):
            _require(root.is_dir() and os.path.samestat(root.lstat(), identity))
            command = ["git", "--no-replace-objects", "-c", "core.hooksPath=/dev/null", *args]
            result = subprocess.run(command, input=data, cwd=root, env=env, capture_output=True, timeout=5)
            _require(not result.returncode)
            return result.stdout

        run("init", "--bare", "-q", "--template=", "--object-format=sha1")
        yield _Remote(run)
