"""Share immutable Git reads for one factory now report. No runner or keeper state."""
from collections import Counter
import re
import subprocess


_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def _objects(root, revisions, kind, suffix=""):
    """Check immutable Git objects in order. Leave uncertain answers to the normal reader."""
    heads = list(dict.fromkeys(rev for rev in revisions if _OID.fullmatch(rev)))
    if len(heads) < 2:
        return {}
    try:
        result = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype) %(objectname)"],
                                cwd=root, input="".join(f"{rev}{suffix}\n" for rev in heads),
                                capture_output=True, text=True)
    except (OSError, UnicodeError):
        return {}
    lines = result.stdout.splitlines()
    if result.returncode or len(lines) != len(heads):
        return {}
    found = {}
    for rev, line in zip(heads, lines):
        actual, _, oid = line.partition(" ")
        if actual == kind and len(oid) == len(rev) and _OID.fullmatch(oid):
            found[rev] = oid
    return found


def _additions(root, folder, base, trees):
    """List paths absent from the base tree. Git prints one pair header even for an empty diff."""
    pairs = [f"{base} {tree}" for tree in trees]
    # An empty final pair lets us detect a short reply even on a line boundary.
    end = f"{base} {base}\n"
    try:
        result = subprocess.run(["git", "diff-tree", "--stdin", "-r", "--raw", "--no-abbrev", "--no-color",
                                 "--no-renames", "--ignore-submodules=none", "--diff-filter=A"],
                                cwd=root, input="".join(pair + "\n" for pair in pairs) + end, capture_output=True, text=True)
    except (OSError, UnicodeError):
        return {}
    if result.returncode or result.stderr or not result.stdout.endswith("\n" + end):
        return {}
    found = {}
    for line in result.stdout.removesuffix("\n" + end).split("\n"):
        if len(found) < len(pairs) and line == pairs[len(found)]:
            listing = {}
            found[trees[len(found)]] = listing
            continue
        fields, _, path = line.partition("\t")
        fields = fields.split()
        if (not found or len(fields) != 5 or fields[0] != ":000000" or fields[4] != "A" or not _OID.fullmatch(fields[3])
                or len(fields[3]) != len(base) or not path or path.startswith('"')):
            return {}  # Includes Git-quoted paths. Let ls-tree handle them.
        listing[f"{folder}/{path}"] = fields[3]
    return found if len(found) == len(trees) else {}


class Reads:
    def __init__(self, root, folder, revisions, last=None, *, list_trees=True):
        self.root, self.folder = root, folder
        self.trees = _objects(root, revisions, "tree", ":" + folder) if list_trees else {}
        self.remaining = Counter(self.trees[rev] for rev in revisions if rev in self.trees)
        self.listings = {}
        self.commits = {}
        self.base = None
        self.pending = list(self.remaining)
        # For each commit reported on: path -> (last commit, its subject). A caller that reports again can keep it.
        self.last = {} if last is None else last
        for rev in self.last.keys() - set(revisions):
            del self.last[rev]
        if self.last:
            self.check_commits(commit for paths in self.last.values() for commit, _ in paths.values())

    def listing(self, rev, read, held, job_id_of):
        # Only the path-to-blob map is shared. Identical trees can have different
        # history, diagnostics, and landings of the briefs a job waits for.
        tree = self.trees.get(rev)
        if tree is None:
            return read(rev)
        self.remaining[tree] -= 1
        if self.pending and tree == self.pending[0]:
            if self.base is None:
                self.pending.pop(0)
                listing = self.listings[tree] = read(rev)
                self.base = tree, {job_id_of(path) for path in listing} - {None}
            else:
                base, ids = self.base
                # held only grows. Once it contains every job path in the first
                # tree, even edits to those paths would be filtered out. A WIP,
                # bad job or mismatched ID can prevent this shortcut entirely.
                if len(self.pending) >= 2 and ids <= held:
                    # Bound each diff even when several workspaces diverge.
                    self.listings.update(_additions(self.root, self.folder, base, self.pending[:16]))
                    del self.pending[:16]
                else:
                    self.pending.clear()
        if tree not in self.listings:
            self.listings[tree] = read(rev)
        return self.listings[tree] if self.remaining[tree] else self.listings.pop(tree)

    def last_commits(self, rev):
        """The last commit of each path as of REV, filled in by the caller. The answer for a commit never changes."""
        return self.last.setdefault(rev, {}) if _OID.fullmatch(rev) else {}

    def check_commits(self, revisions):
        # The history walk gives full commit names. Confirm them in one Git
        # process. Tags, missing objects and unexpected replies need resolve().
        found = _objects(self.root, (rev for rev in revisions if rev not in self.commits), "commit")
        self.commits.update((rev, rev) for rev, oid in found.items() if oid == rev)

    def resolve(self, rev, read):
        # A symbolic source may move even during the command. Do not cache errors.
        if not isinstance(rev, str) or not _OID.fullmatch(rev):
            return read(rev)
        if rev not in self.commits:
            self.commits[rev] = read(rev)
        return self.commits[rev]
