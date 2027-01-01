"""Locations are part of a brief's identity. Never redirect an explicit path across layouts."""
from . import layout
from .problem import Problem

ACCEPTED = layout.places("briefs/accepted")
ARTIFACTS = layout.places("briefs/artifacts")
INBOXES = layout.places("briefs/inbox")    # private notes at either place. Only the second is watched
REVIEWED = tuple(p + "/" for p in ACCEPTED + ARTIFACTS)


def copies(name):
    return tuple(f"{folder}/{name}.md" for folder in ACCEPTED)


def accepted(path):
    """Whether a path lies where accepted definitions are kept, in either layout."""
    return path.startswith(tuple(folder + "/" for folder in ACCEPTED)) and path.endswith(".md")


def check_destination(root, copy):
    """An existing queue entry pins its path. Never overwrite or shadow its namesake."""
    folder, _, file = copy.rpartition("/")
    if folder in ACCEPTED:
        for other in ACCEPTED:
            if other != folder:
                try:
                    (root / other / file).lstat()
                except FileNotFoundError:
                    continue
                raise Problem(f"{other}/{file} already exists. Reconcile the accepted brief before proceeding")


def artifact_base(copy):
    """Imported legacy records outside the accepted folders keep the original convention."""
    return ARTIFACTS[1] if copy.rpartition("/")[0] == ACCEPTED[1] else ARTIFACTS[0]


def select(name, present, *, pinned=None):
    """A name alone needs one location. A path additionally needs that exact file."""
    matches = [path for path in copies(name) if path in present]
    if len(matches) > 1:
        raise ValueError("brief exists in both accepted folders")
    if not matches or pinned is not None and matches[0] != pinned:
        raise ValueError(f"missing accepted brief {pinned or name}")
    return matches[0]


def conflicts(left, right):
    """Competing moves, deletions and edits are not independent changes to different files."""
    def by_name(paths):
        names = {}
        for path in paths:
            folder, _, file = path.rpartition("/")
            if folder in ACCEPTED and file.endswith(".md"):
                names.setdefault(file, set()).add(folder)
        return names

    a, b = by_name(left), by_name(right)
    return sorted(file for file in a.keys() & b.keys() if len(a[file] | b[file]) > 1)
