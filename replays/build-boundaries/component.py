"""Replay ownership and Cargo decisions without reading a checkout or invoking Cargo."""
import managed_recording

from factory import borders, dispatch_bundle, rust_borders
from factory.base import area_map, layout, operation_callers, own_code
from factory.operational import revision
from factory.services import rehearse_engine

WATCH = [area_map, borders, dispatch_bundle, layout, managed_recording, operation_callers, own_code, rehearse_engine, revision,
         rust_borders]


def history():
    return iter(())


def host(files):
    """What the bundle takes along and whether a worker can record, for one made-up tree."""
    def read(path):
        return files[path].encode() if path in files else None
    try:
        bundle = list(dispatch_bundle.members(read, [name for name in dispatch_bundle.MODULES if name.startswith("engine/")]))
    except ValueError as exc:
        bundle = f"refused: {exc}"
    return {"bundle": bundle, "records": "events" not in managed_recording.missing_tools(lambda path: read(path) or b"")}


def service(files):
    """What the follower must read and what a bundle of the same modules takes along, for one made-up set of old names."""
    forwards = {path: target for path, target in files.items() if target}
    listed = revision.both([path for path in files if not path.startswith(("build/", "core/"))])
    def read(path):
        return None if path not in files else f'"""Moved to {files[path]}."""'.encode() if files[path] else b""
    def said(ask):
        try:
            return sorted(ask())
        except (FileNotFoundError, ValueError) as exc:
            return f"refused: {exc}"
    return {"needs": said(lambda: revision.behind(listed, forwards.values())),
            "bundle": said(lambda: dispatch_bundle.members(read, [path.removesuffix(".py") for path in files if path.startswith("factory/")]))}


def answer(given):
    if "servicePlaces" in given:
        return {name: service(files) for name, files in given["servicePlaces"].items()}
    if "engineHost" in given:
        return {"restartsOver": list(revision.both(given["watched"])),
                "trees": {name: host(files) for name, files in given["engineHost"].items()}}
    if "bootstrap" in given:
        return {path: [area_map.owner(path.rpartition("/")[0], area_map.FOLDERS),
                       own_code.belongs(path, own_code.SHARED), layout.planned(path)] for path in given["bootstrap"]}
    if "engineMove" in given:
        return {folder: {
            "missing": rehearse_engine.missing_includes(folder, given["rust"], files),
            "release": rehearse_engine.release_paths(folder, given["fixture"], given["instructions"]),
        } for folder, files in given["engineMove"].items()}
    if "sources" in given:
        return operation_callers.check(((path, source.encode()) for path, source in given["sources"].items()),
                                       given["aliases"])
    if "aliases" in given:
        return borders.destinations(given["aliases"])
    if "folders" in given:
        return [[area_map.module(folder, "reader"), area_map.owner(folder, given["folders"])]
                for folder in given["paths"]]
    return [list(rust_borders.dependency_errors(name, dep, rust_borders.ENGINE[name], given["members"]))
            for name, dep in given["edges"]]
