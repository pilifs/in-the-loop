"""Share immutable Git reads for one factory now report. No runner or keeper state."""
from collections import Counter
import re
import subprocess


_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def _trees(root, folder, revisions):
    """Resolve the job folders in order. An uncertain answer means list the head itself."""
    heads = [rev for rev in revisions if _OID.fullmatch(rev)]
    if len(heads) < 2:
        return {}
    try:
        result = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype) %(objectname)"],
                                cwd=root, input="".join(f"{rev}:{folder}\n" for rev in heads),
                                capture_output=True, text=True)
    except (OSError, UnicodeError):
        return {}
    lines = result.stdout.splitlines()
    if result.returncode or len(lines) != len(heads):
        return {}
    trees = {}
    for rev, line in zip(heads, lines):
        kind, _, oid = line.partition(" ")
        if kind == "tree" and len(oid) == len(rev) and _OID.fullmatch(oid):
            trees[rev] = oid
    return trees


class Reads:
    def __init__(self, root, folder, revisions):
        self.trees = _trees(root, folder, revisions)
        self.remaining = Counter(self.trees.values())
        self.listings = {}
        self.commits = {}

    def listing(self, rev, read):
        # Only the path-to-blob map is shared. Identical trees can have different
        # history, diagnostics, and landings of the briefs a job waits for.
        tree = self.trees.get(rev)
        if tree is None:
            return read(rev)
        self.remaining[tree] -= 1
        if tree not in self.listings:
            self.listings[tree] = read(rev)
        return self.listings[tree] if self.remaining[tree] else self.listings.pop(tree)

    def resolve(self, rev, read):
        # A symbolic source may move even during the command. Do not cache errors.
        if not isinstance(rev, str) or not _OID.fullmatch(rev):
            return read(rev)
        if rev not in self.commits:
            self.commits[rev] = read(rev)
        return self.commits[rev]
