"""Find declared interfaces in this checkout. Never import the subject or invoke its commands."""
import ast
from pathlib import Path
import shlex

from factory import run
from factory.base import area_map, layout

__all__ = ["declarations", "describe", "documentation", "exports", "lines", "selections"]

# Non-host areas outside area_map.FOLDERS whose interfaces are still discoverable from declarations.
PRODUCT_OWNERS = (
    ("core/engine", "engine"),
    ("core/orchestration", "orchestration"),
    ("projects/pelican-swarm-benchmark", "pelican"),
    ("projects/discovery", "discovery"),
    ("projects/java-proof-workflow", "java"),
    ("projects", "projects"),
    ("planning", "planning"),
)
LEGACY_PYTHON_ROOTS = ("engine", "loops")


def _owner(folder):
    mapped = area_map.owner(folder, area_map.FOLDERS)
    if mapped:
        return mapped, True
    for prefix, name in PRODUCT_OWNERS:
        if folder == prefix or folder.startswith(prefix + "/"):
            return name, False
    return None, False


def _module_name(parent, stem, mapped):
    if mapped or parent == area_map.FLAT:
        return area_map.module(parent, stem)
    parts = parent.split("/")
    if all(part.isidentifier() for part in parts):
        return ".".join(part for part in (*parts, "" if stem == "__init__" else stem) if part)
    return "" if stem == "__init__" else stem


def declarations(source):
    """Read the module's own introduction and explicit exports in a single parse."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return dict(about=None, exports=None)
    doc = ast.get_docstring(tree)
    first = doc.splitlines()[0] if doc else None
    return dict(about=first if first and first.isprintable() else None, exports=exports(tree))


def exports(tree):
    """One literal __all__ declaration. Don't infer a supported API from every non-private definition."""
    references = [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "__all__"]
    if len(references) != 1:
        return None
    value = None
    for statement in tree.body:
        if (isinstance(statement, ast.Assign) and statement.targets == references or
                isinstance(statement, ast.AnnAssign) and statement.target is references[0]):
            value = statement.value
    if not isinstance(value, (ast.List, ast.Tuple)) or any(
            not isinstance(item, ast.Constant) or not isinstance(item.value, str) or not item.value.isidentifier()
            for item in value.elts):
        return None
    return [item.value for item in value.elts]


def documentation(root, pages):
    """Use only maintained guides. The nearest one with an interface section wins."""
    from factory.older import doc_links

    if not pages:
        return dict(guide=None, documentation=None)
    guides = set(doc_links.guides(root))
    nearest = None
    for page in pages:
        if page not in guides or page.resolve() != page:
            continue
        path = page.relative_to(root).as_posix()
        nearest = nearest or path
        text = doc_links.retired.text_of(page, root)
        if text and any(name == "interface-and-dependencies" for _, _, name in doc_links.headings(text)):
            return dict(guide=path + "#interface-and-dependencies",
                        documentation=doc_links.format_section(root, path, "interface-and-dependencies", text))
    return dict(guide=nearest, documentation=None)


def selections(root, path):
    """Only the registered manifest or a colocated module named in its public API identifies a provider."""
    from engine.python import itl_plugins

    manifest = path.with_name("component.toml")
    catalog = itl_plugins.load(root)
    if not catalog.usable:
        raise ValueError("Cannot read the plugin catalog · " + " · ".join(catalog.problems))
    for name, source in catalog.manifests.items():
        if source != manifest.as_posix():
            continue
        component = catalog.providers.get(name)
        if component is None:
            raise ValueError(catalog.broken[name])
        if path != manifest and not (path.suffix == ".py" and any(
                public.startswith(path.stem + ".") for public in component.public)):
            continue
        for interface in component.provides:
            projects = [key for key, spec in catalog.projects.items() if spec.get("bindings", {}).get(interface) == name]
            for project in projects or [None]:
                yield catalog.resolve(None if project else name, interface=interface, project=project)


def source(root, entry):
    file = Path(entry.call.__code__.co_filename).resolve()
    return file.relative_to(root).as_posix() if file.is_relative_to(root) else None


def describe(root, subject, scripts):
    """Read the same registered command, script plan or local source a caller would use."""
    import script_targets

    words = subject.removeprefix("python3 factory ").removeprefix("python3 build ").split()
    name = " ".join(words)
    data = dict(subject=subject)
    targets = []
    if name in run.TABLE:
        path = source(root, run.TABLE[name])
    elif words[:-1] in (["scripts"], ["scripts", "run"]):
        targets = [words[-1]]
        path = "toolchains.toml"
    else:
        path = subject.rstrip("/")
    if not path:
        raise ValueError("No command source in this checkout")
    relative = Path(path)
    if not relative.parts or not path.isprintable() or relative.is_absolute() or ".." in relative.parts or relative.as_posix() != path:
        raise ValueError("Give a repository path or a Factory command name")
    file = root / relative
    if file.resolve() != file or not (file.is_dir() or file.is_file()):
        raise ValueError("No unlinked source or command here. Use a path from the checkout root or a Factory command name")
    if path in script_targets.FILES.values():
        targets = [key for key, spec in scripts.catalog().items() if script_targets.FILES.get(spec.get("action")) == path]
    if targets:
        plans = [scripts.shown(target).data for target in targets]
        return dict(data, kind="script", owner="Factory", path=path, plans=plans,
                    **documentation(root, [root / "factory/scripts.md"]))
    folder = file if file.is_dir() else file.parent
    folder_rel = folder.relative_to(root).as_posix()
    if area_map.test_support(folder_rel):
        return dict(data, path=path, kind="path", owner=None, guide=None, documentation=None)
    pages = [parent / "README.md" for parent in (folder, *folder.parents) if root in parent.parents]
    if relative.parts[:2] == ("build", "commands"):
        pages.append(root / "factory/README.md")
    elif relative.parts[:2] in (("planning", "briefs"), ("planning", "intake")):
        pages.append(root / "briefs/README.md")
    owner, mapped = _owner(folder_rel)
    data.update(path=path, owner=owner, **documentation(root, pages))
    if file.is_file() and (file.name == "component.toml" or file.suffix == ".py" and (folder / "component.toml").is_file()):
        choices = list(selections(root, relative))
        if choices:
            return dict(data, kind="adapter", owner=choices[0]["owner"], selections=choices)
    paths = {path}
    if relative.parent == Path("factory/commands") and file.suffix == ".py" and file.is_file():
        with file.open(encoding="utf-8") as stream:
            header = stream.readline(4096)
        moved = area_map.MOVED.match(header)
        if moved and moved[1] + ".py" == layout.planned(path):
            paths.add(moved[1] + ".py")
            data.update(declarations(header))
    commands = [run.TABLE[name]] if name in run.TABLE else [
        entry for entry in run.TABLE.values() if source(root, entry) in paths]
    if commands:
        return dict(data, kind="command", commands=[
            dict(name=e.name, usage=f"{run.CALL} {e.use}", effect=e.kind, help=e.text) for e in commands])
    if file.is_dir():
        file /= "__init__.py"
    parent = file.parent.relative_to(root).as_posix()
    legacy = parent == area_map.FLAT or any(parent == top or parent.startswith(top + "/") for top in LEGACY_PYTHON_ROOTS)
    if ((data["owner"] or legacy) and file.suffix == ".py" and file.is_file()
            and file.resolve() == file and file.stat().st_size <= 1_000_000):
        data.update(declarations(file.read_text(encoding="utf-8")))
        if parent == area_map.FLAT:
            data["owner"] = next((key for key, names in area_map.AREAS.items() if file.stem in names.split()), None)
            mapped = bool(data["owner"])
        if data["owner"]:
            module = _module_name(parent, file.stem, mapped)
            if module:
                data["module"] = module
    return dict(data, kind="module" if data.get("module") else "path")


def lines(data):
    path = data["path"]
    out = [f"{data['kind']}  {path}", f"Owner  {data['owner'] or 'not declared'}"]
    if data.get("about"):
        out.append("About  " + data["about"])
    for entry in data.get("commands", []):
        out += [entry["usage"] + " · " + entry["effect"], entry["help"].splitlines()[0]]
    for plan in data.get("plans", []):
        out += [f"python3 factory scripts run {plan['target']} --dry-run", "Tools  " + ", ".join(plan["tools"])]
        for row in plan["checks"]:
            out.append(f"{row['name']}  {row['summary']}  " + " ".join(row.get("command", [row["action"]])))
    for choice in data.get("selections", []):
        needs = [r["interface"] + (" (optional)" if r.get("optional") else "") for r in choice["requires"]]
        needs.extend(r["name"] + (r["version"] or "") + (" (optional)" if r["optional"] else "") for r in choice["external"])
        out += [f"{choice['id']}  {choice['selected_by']}  {choice['project'] or ''}".rstrip(),
                f"{choice['interface']}  {choice['contract']['path']}  {choice['manifest']['path']}",
                "Calls  " + ", ".join(choice["public"]),
                "Effects  " + (", ".join(choice["effects"]) or "none declared"),
                "Needs  " + (", ".join(needs) or "none declared")]
    if data.get("module"):
        names = data["exports"]
        out.append(data["module"] + "  " + (", ".join(names) if names is not None else "No literal __all__ found"))
    if data["guide"]:
        out.append("python3 factory guide " + data["guide"])
    if data["documentation"]:
        out += data["documentation"].splitlines()[2:]
    else:
        out.append("No interface section here. Check the owning guide and path restrictions before use.")
    out.append("Observed uses and gaps  python3 factory change callers " + shlex.quote(path))
    return out
