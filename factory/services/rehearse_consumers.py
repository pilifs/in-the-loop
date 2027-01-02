"""Who still goes by the old path of a moved file. Part of rehearse_move.py.

An old name helps whoever imports or starts the file. It doesn't help whoever reads its text, copies it or keeps the path in a list."""
import ast
from collections import Counter
import re
import subprocess

# Records say what was true when they were written.
RECORDS = tuple(f":!{path}" for path in ("verification", "examples", "briefs", "itl/changes", "llm-dlc/traces", "llm-dlc/loops", "llm-dlc/loop-summaries", "llm-dlc/decisions"))

CLAIMS = "llm-dlc/regressions"    # what the tests stand for, with the rule or the test as FILE::NAME

# Asked in the tree after the move, about every file's old and new path. ASKED maps the old paths to the new ones.
JUDGED = """
sys.path.append(str(Path.cwd() / "build/checks"))
import quick_tests, writer_projections
from factory.base import deprecation
from factory.rules import landings
lists = {
    "the landing's cost estimate": writer_projections.test_cost_input,
    "the landing's session figures": lambda path: path in landings.SHARED_INPUTS or bool(landings.SESSION_INPUT.fullmatch(path)),
    "the tests run for every change": lambda path: path in quick_tests.EVERYWHERE,
    "the guides searched for callers": getattr(deprecation, "maintained", lambda path: False),
}
say = [f"{new}: {name} " + ("no longer has it" if judge(old) else "has it only now")
       for old, new in sorted(asked.items()) for name, judge in lists.items() if bool(judge(old)) != bool(judge(new))]
"""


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


def quoted(code):
    """Every text in quotes of a module, with the line of the last one. A module can write it somewhere, or run it in another program."""
    found = [(node.value, node.lineno) for node in ast.walk(ast.parse(code)) if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes))]
    return Counter(text for text, _ in found), dict(found)


def namer(moved):
    """All names of the moved files, each path and each module's dotted name, and a pattern that finds them in a text."""
    names = {**moved, **{old.removesuffix(".py").replace("/", "."): new.removesuffix(".py").replace("/", ".") for old, new in moved.items() if old.endswith(".py")}}
    return names, re.compile(r"(?<![\w.-])(?:" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r")(?![\w-])")


def tested(root, moved):
    """The tests that have a moved file or module as a text in quotes, with the lines. No import leads such a name to the new place.
    Some try an old name on purpose, so a person looks at each."""
    _, named = namer(moved)
    found = []
    for path in sorted(root.rglob("test_*.py")):
        text = path.read_text()
        if named.search(text) and (lines := sorted({node.lineno for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Constant)
                                                    and isinstance(node.value, str) and named.search(node.value)})):
            found.append(f"{path.relative_to(root).as_posix()} (look at line {', '.join(map(str, lines))}: a moved name as text)")
    return found


def rewritten(before, after, moved):
    """The moved modules with other text in quotes than before, apart from the names of moved files. BEFORE and AFTER are the two trees.
    What a program writes or starts elsewhere changes with such a text, and nothing else here would notice."""
    names, named = namer(moved)

    def renamed(text):
        return named.sub(lambda found: names[found[0]], text) if isinstance(text, str) else renamed(text.decode("latin1")).encode("latin1")

    found = []
    for old, new in sorted(moved.items()):
        if old.endswith(".py"):
            (was, _), (now, lines) = quoted((before / old).read_text()), quoted((after / new).read_text())
            gone, come = was - now, now - was
            fresh = come - Counter(renamed(text) for text in gone.elements())
            if fresh or come.total() != gone.total():
                found.append(f"{new} (text in quotes changed{', line ' + str(min(lines[text] for text in fresh)) if fresh else ''})")
    return found


def pattern(word):
    """What a word of a command stands for in a shell: *, ?, [ab] and {a,b} within one folder."""
    parts = re.split(r"(\*|\?|\[[^]/]+\]|\{[^{}/]*,[^{}/]*\})", word)
    known = {"*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(known.get(part) or (part if part[:1] == "[" and part[-1:] == "]" else "(" + "|".join(map(re.escape, part[1:-1].split(","))) + ")"
                                                  if part[:1] == "{" and part[-1:] == "}" else re.escape(part)) for part in parts))


def commands(text, moved, *, script=False):
    """The lines of a guide's shell blocks, or of a shell script, that take a moved file by its old path. Starting a Python file is fine.
    A block in another language, or in none, holds data, a listing or an answer."""
    found, fence, shell = [], "", script
    roots = "|".join(sorted({re.escape(path.partition("/")[0]) for path in moved}))
    # A function of the same text that hands everything to Python is a start too.
    starts = "|".join(["python3?", *(name for name, body in re.findall(r"^[ \t]*(\w+)\(\)\s*\{(.*?)^[ \t]*\}", text, re.M | re.S)
                                     if re.search(r'\bpython3?(?:\s+-\w+)*\s+"\$@"\s*$', body))])
    for number, line in enumerate(text.splitlines(), 1):
        if not script and (mark := line.lstrip()[:3]) in ("```", "~~~"):
            if not fence:
                fence, shell = mark, line.strip().strip("`~").strip().partition(" ")[0] in ("sh", "bash", "shell", "zsh", "console")
            elif mark == fence:
                fence, shell = "", False
            continue
        if not shell or line.lstrip().startswith("#"):
            continue
        for named in re.finditer(rf"(?<![\w.-])(?:[\w.@$~{{}}-]+/)*?((?:{roots})/[\w./@*?{{}},\[\]-]*[\w*?}}\]])", line):
            before = re.split(r"[|;&]", line[:named.start(1)])[-1]
            started = named[1].endswith(".py") and re.search(rf"\b(?:{starts})\s+(?:-\w+\s+)*\S*$", before)
            if not started and any(map(pattern(named[1]).fullmatch, moved)):
                found.append(number)
                break
    return found


def claims(repo, rev, moved):
    """The test strategies and the records of defects that name a rule or a test in a moved file by its old path, as two lists.
    The checker of the line judges a landing. It doesn't know the new places yet and finds no such rule or test under the old name."""
    found = subprocess.run(["git", "-C", str(repo), "grep", "-oIE", "--null", "--full-name", r'"[^" ]+\.(py|rs)::', rev, "--", CLAIMS],
                           capture_output=True, text=True)
    if found.returncode not in (0, 1):
        raise ValueError(f"cannot search the strategies at {rev}")
    rows = {(place.partition(":")[2], old) for place, _, hit in (line.partition("\0") for line in found.stdout.splitlines())
            if (old := hit.strip('"').removesuffix("::")) in moved}
    strategies, records = [], []
    for path, old in sorted(rows):
        if path.startswith(CLAIMS + "/strategies/"):
            strategies.append(f"{path} (it names {old}, give {moved[old]})")
        else:
            records.append(f"{path} (it keeps {old}, so the line needs the new place in its tables first)")
    return strategies, records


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
