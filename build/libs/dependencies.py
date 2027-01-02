"""A revision's paths, areas and import names. The Python in the observed tree is only data."""
from __future__ import annotations

import ast
from collections import defaultdict
from functools import lru_cache
import os
from pathlib import PurePosixPath

from . import area_map, layout, references
from .git_pinned import GitPinned

MAP = "factory/base/area_map.py"
RULES = "factory/deprecations/"
MAPS, RULE_FOLDERS = layout.places(MAP), layout.places(RULES)    # the restructure moves both. One tree has each at one place
VERSION = "factory-deprecation/v1"
ROOTS = ("llm-dlc/tools/", "lib/tools/", "jobs/", "verification/", "build/checks/", "build/jobs/")


def tables(data):
    """Read only the two literal dictionaries. A missing map in an earlier tree classifies no modules."""
    values = {}
    for node in ast.parse(data, MAP).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("FOLDERS", "AREAS"):
                value = ast.literal_eval(node.value)
                if (name in values or not isinstance(value, dict) or len(value) != len(node.value.keys)
                        or not all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())):
                    raise ValueError(f"{MAP} needs one literal {name} table with unique string keys")
                values[name] = value
    if set(values) != {"FOLDERS", "AREAS"} or not set(values["FOLDERS"].values()) <= values["AREAS"].keys():
        raise ValueError(f"invalid area tables in {MAP}")
    return values["FOLDERS"], values["AREAS"]


def is_rule(path):
    """A file of the rules, or an entry that stands where their folder belongs."""
    return path.startswith(RULE_FOLDERS) or path + "/" in RULE_FOLDERS


def only(found, what):
    """The place in use. Two of them could each say something else, so neither is chosen."""
    if len(found) > 1:
        raise ValueError(f"{what} at two places: {' and '.join(sorted(found))}")
    return next(iter(found), None)


def name_of(path):
    return path.removesuffix(".py").removesuffix("/__init__").replace("/", ".")


def moved(data):
    header = data.split(b"\n", 2)
    line = header[1] if len(header) > 1 and header[0].startswith(b"#!") else header[0]
    if match := area_map.MOVED.match(line.decode(errors="replace")):
        return match[1] + ".py"


@lru_cache(maxsize=8192)    # both trees of the largest comparison. Each rule reads them again, and parsing is most of the time
def parsed(version, source, package):
    # Cache syntax only, never a resolution, policy decision or fact about another revision.
    return references.scan(source, package)


class Tree:
    def __init__(self, revision, paths, read):
        self.revision, self.paths, self.read = revision, paths, read
        self.python = {p for p in paths if p.endswith(".py")}
        self.records = sorted(filter(is_rule, paths))
        only({at for at in RULE_FOLDERS for p in self.records if (p + "/").startswith(at)}, "deprecation rules")
        self.names = defaultdict(set)
        self.moves, self.cycles, self.areas = {}, set(), {}
        self.folders, self.listed = {}, {}
        # A name left behind at the old place is a forward and holds no table.
        maps = self.contents([p for p in MAPS if p in paths])
        if at := only({p for p, data in maps.items() if not moved(data)}, "area map"):
            self.folders, self.listed = tables(maps[at])
        self.flat = {name: area for area, names in self.listed.items() for name in names.split()}
        wrappers = self.contents([p for p in self.python if p.startswith(area_map.FORWARDS)
                                  and (not (file := p.split("/")[-1]).startswith("test_") or file == "test_costs.py") and paths[p]])
        direct = {path: target for path, data in wrappers.items() if (target := moved(data))}
        for path in direct:
            seen, target = {path}, direct[path]
            while target in direct and target not in seen:
                seen.add(target)
                target = direct[target]
            if target in seen:
                self.cycles.add(path)
            self.moves[path] = target
        for path in self.python:
            self.names[name_of(path)].add(path)
            for root in ROOTS:
                if path.startswith(root):
                    self.names[name_of(path[len(root):])].add(path)
            if area := self.area(path):
                self.areas[path] = area

    def contents(self, paths):
        for path in paths:
            if not self.paths.get(path):
                raise ValueError(f"expected regular file at {path}")
        data = self.read(paths)
        if missing := set(paths) - data.keys():
            raise ValueError(f"missing object for {min(missing)} at {self.revision}")
        return data

    def area(self, path):
        folder, _, file = path.rpartition("/")
        if not file.endswith(".py") or (file.startswith("test_") and file != "test_costs.py"):
            return None
        area = area_map.owner(folder, self.folders)
        if area is None and folder != area_map.FLAT:
            return None
        if path == "verification/pipeline.py" or (path in self.moves and area_map.host_destination(self.moves[path])):
            return None
        name = area_map.module(folder, file[:-3])
        return self.flat.get(name, area) if name else None

    def standing(self, path):
        """The area of a file, or UNOWNED for production code that nobody has given one. Without an area map nobody could."""
        folder, _, file = path.rpartition("/")
        if (area := self.area(path)) or not self.folders or not file.endswith(".py") or file.startswith("test_"):
            return area
        outside = not (folder + "/").startswith(area_map.PREFIXES) or area_map.test_support(folder) or path in self.moves
        return None if outside else area_map.UNOWNED

    def unclaimed(self, path):
        """Whether production code needs an owner and has none. Only the check for owners asks this. Every older rule goes by `standing`, which
        also holds files in generated and hidden folders to it. An exception that is made here can't open one of those rules."""
        folder, _, file = path.rpartition("/")
        forwards = path in self.moves and area_map.host_destination(self.moves[path])    # a launcher into a project is the host's own and needs an owner
        if not file.endswith(".py") or file.startswith("test_") and file != "test_costs.py" or forwards:
            return False
        if folder == area_map.FLAT:    # its modules belong to many areas, so an entry for the whole folder names no owner
            return file[:-3] not in self.flat
        made = any(part in area_map.GENERATED or part.startswith(".") for part in folder.split("/")[1:])
        # The initializer of a bare folder has no name, and so no area of its own.
        owned = self.area(path) or area_map.owner(folder, self.folders)
        return not (made or owned or area_map.test_support(folder)) and (folder + "/").startswith(area_map.PREFIXES)

    def named(self, spelling):
        """The files an import can mean. A name left behind beside its own destination is one module, and the old name
        speaks for both, so that a rule on either still sees the use. Two real files or two old names stay two."""
        paths = self.names.get(spelling, set())
        if len(paths) == 2 and (old := {p for p in paths if self.moves.get(p) in paths}) and len(old) == 1:
            return old
        return paths

    def resolve(self, ref):
        """Return the first path, implementation and uncertainty. Never choose between competing imports."""
        paths = {str(PurePosixPath(ref.spelling))} if ref.kind == "tool" else self.named(ref.spelling)
        if len(paths) != 1:
            return "", "", "ambiguous module" if paths else ref.uncertain
        path, = paths
        target = self.moves.get(path, path)
        why = ref.uncertain
        if path in self.cycles:
            why = why or "circular module forwarding"
        elif not self.paths.get(path) or not self.paths.get(target):
            why = why or "missing or non-regular destination"
        return path, target, why

    def references(self, paths, *, mentions=None):
        files = sorted(self.python.intersection(paths))
        for i in range(0, len(files), 64):
            batch = files[i:i+64]
            source = self.contents([p for p in batch if self.paths[p]])
            for path in batch:
                if path not in source:
                    yield path, (), "not a regular Python source"
                    continue
                package = name_of(path) if path.endswith("/__init__.py") else name_of(path).rpartition(".")[0]
                if mentions:
                    mentions(path, source[path])
                try:
                    yield path, parsed(VERSION, source[path], package), ""
                except (SyntaxError, ValueError, UnicodeError) as exc:
                    yield path, (), f"cannot parse Python ({exc})"


def pinned(pin: GitPinned):
    raw = pin._git_bytes("ls-tree", "-rz", pin.sha)
    paths = {}
    for row in raw.split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            paths[os.fsdecode(path)] = meta.split()[2] if meta.startswith(b"100") else None
    return Tree(pin.sha, paths, pin.read_many)


def snapshot(revision, files):
    """A small recorded tree for replay, keyed by path with source text as the value."""
    data = {p: s.encode() for p, s in files.items()}
    return Tree(revision, {p: b"blob " + s for p, s in data.items()}, lambda paths: {p: data[p] for p in paths})
