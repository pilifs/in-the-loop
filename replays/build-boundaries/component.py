"""Replay ownership and Cargo decisions without reading a checkout or invoking Cargo."""
from factory import borders, rust_borders
from factory.base import area_map, layout, operation_callers, own_code
from factory.services import rehearse_engine

WATCH = [area_map, borders, rust_borders, operation_callers, rehearse_engine, layout, own_code]


def history():
    return iter(())


def answer(given):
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
