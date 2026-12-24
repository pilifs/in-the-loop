"""What a rule may see: the files of a revision, from Git or as a record kept them."""
import json
from types import SimpleNamespace

from factory.landing.commit_writer import WriterError
import git_objects


class Files:
    """The files in Git. Anything else that a rule asks Git for is refused."""

    def __init__(self, root):
        self.root = root

    def command(self, *args, data=None):
        asked = next(word for word in args if not word.startswith("-"))
        if asked not in ("cat-file", "ls-tree"):
            raise PermissionError("a rule may not ask for git " + asked)
        return git_objects.git(self.root, "--no-replace-objects", *args, data=data)

    def call(self, *args, data=None):
        done = self.command(*args, data=data)
        if done.returncode:
            raise WriterError("a rule could not read the landed files")
        return done.stdout


class Recorded(Files):
    """What a decision read. READ holds it: `trees`, the entry of a path at a revision, and `blobs`, the content of an
    object. With a repository, what is missing is read there and kept."""

    def __init__(self, read, root=None):
        super().__init__(root)
        self.read = read

    def command(self, *args, data=None):
        if args[:2] == ("cat-file", "blob"):
            _, _, name = args
            if self.root and name not in self.read["blobs"]:
                done = super().command(*args)
                self.read["blobs"][name] = None if done.returncode else _content(done.stdout)
            found = self.read["blobs"].get(name)
            text = found if isinstance(found, str) else json.dumps(found)
            return SimpleNamespace(returncode=128 * (found is None), stdout=text.encode(), stderr=b"")
        at = args.index("--")
        (*how, revision), paths, end = args[:at], args[at + 1:], b"\0" if "-z" in args else b"\n"
        if set(how) - {"--literal-pathspecs", "-z"} != {"ls-tree"} or not isinstance(revision, str):
            raise PermissionError(f"no decision has asked Git this way: {args}")
        tree = self.read["trees"].setdefault(revision, {})
        if self.root and (new := [p for p in paths if p not in tree]):
            # Cache absence only after a successful Git read. Use the live reader, not this replay's command.
            listed = Files(self.root).call("--literal-pathspecs", "ls-tree", "-z", revision, "--", *new).decode()
            tree.update(dict.fromkeys(new), **{path: entry for entry, path in (row.split("\t") for row in listed.split("\0") if row)})
        rows = [f"{tree[p]}\t{p}".encode() for p in paths if tree.get(p)]
        return SimpleNamespace(returncode=0, stdout=b"".join(row + end for row in rows), stderr=b"")


def _content(data):
    try:
        return json.loads(data)
    except ValueError:
        return data.decode(errors="replace")
