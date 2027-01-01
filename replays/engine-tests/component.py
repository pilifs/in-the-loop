"""Historical workspace spellings, their test inventory inputs and the places that a reader asks for, without invoking Cargo."""
from factory.rules import landings
import run_evidence

WATCH = [landings, run_evidence]


def history():
    return iter(())


def answer(given):
    if "places" in given:
        return {path: list(run_evidence.engine_places(path)) for path in given["places"]}
    return [[run_evidence.engine_prefix(path), bool(landings.ENGINE_COST_INPUT.fullmatch(path))] for path in given]
