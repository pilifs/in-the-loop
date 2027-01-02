"""Who still goes by the old path of a moved file. Part of rehearse_move.py.

An old name helps whoever imports or starts the file. It doesn't help whoever reads its text, copies it or keeps the path in a list."""
import re
import subprocess

# Records say what was true when they were written.
RECORDS = tuple(f":!{path}" for path in ("verification", "examples", "briefs", "itl/changes", "llm-dlc/traces", "llm-dlc/loops", "llm-dlc/loop-summaries", "llm-dlc/decisions"))


def beside(root, moved):
    """The modules that stay and name a moved file as one that lies beside them, although it left no old name. MOVED has old and new places."""
    gone = {}
    for old in moved:
        if not (root / old).is_file():
            folder, _, name = old.rpartition("/")
            gone.setdefault(folder, []).append(name)
    return [f"{path.relative_to(root).as_posix()} (it reads {name} beside itself)" for folder, names in sorted(gone.items())
            for path in sorted((root / folder).glob("*.py")) for text in [path.read_text()]
            for name in sorted(names) if re.search(rf"""["']{re.escape(name)}["']""", text)]


def commands(text, moved, *, script=False):
    """The lines of a guide's code blocks, or of a shell script, that take a moved file by its old path. Starting a Python file is fine."""
    found, inside = [], script
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            inside = script or not inside
            continue
        if not inside or line.lstrip().startswith("#"):
            continue
        for named in re.finditer(r"(?<![\w.-])(?:[\w.@$~{}-]+/)*?(factory/[\w./@-]*\w)", line):
            before = re.split(r"[|;&]", line[:named.start(1)])[-1]
            if named[1] in moved and not (named[1].endswith(".py") and re.search(r"\bpython3?\s(?:-\w+\s+)*\S*$", before)):
                found.append(number)
                break
    return found


def left(root, repo, rev, moved):
    """All of them: modules of ROOT, the tree after the move, and the guides and scripts of REPO at REV."""
    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)

    folders = sorted({old.rpartition("/")[0] + "/" for old in moved})
    named = git("grep", "-lF", *(part for folder in folders for part in ("-e", folder)), rev, "--", "*.md", "*.sh", *RECORDS)
    if named.returncode not in (0, 1):
        raise ValueError(f"cannot search the guides at {rev}")
    found = beside(root, moved)
    for path in (row.partition(":")[2] for row in named.stdout.splitlines()):
        if lines := commands(git("show", f"{rev}:{path}").stdout, moved, script=path.endswith(".sh")):
            found.append(f"{path} (a command takes a moved file by its old path: {', '.join(map(str, lines))})")
    return found
