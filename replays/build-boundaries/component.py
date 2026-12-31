"""Replay ownership and Cargo decisions without reading a checkout or invoking Cargo."""
from factory import borders, rust_borders
from factory.base import area_map

WATCH = [area_map, borders, rust_borders]


def history():
    return iter(())


def answer(given):
    if "aliases" in given:
        return borders.destinations(given["aliases"])
    if "folders" in given:
        return [[area_map.module(folder, "reader"), area_map.owner(folder, given["folders"])]
                for folder in given["paths"]]
    return [list(rust_borders.dependency_errors(name, dep, rust_borders.ENGINE[name], given["members"]))
            for name, dep in given["edges"]]
