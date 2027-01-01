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
        bundle = [name for name in dispatch_bundle.members(read) if "engine/" in name]
    except ValueError as exc:
        bundle = f"refused: {exc}"
    return {"bundle": bundle, "records": "events" not in managed_recording.missing_tools(lambda path: read(path) or b"")}


def answer(given):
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
