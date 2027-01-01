"""Historical workspace spellings and their test inventory inputs, without invoking Cargo."""
from factory.rules import landings
import run_evidence

WATCH = [landings, run_evidence]


def history():
    return iter(())


def answer(given):
    return [[run_evidence.engine_prefix(path), bool(landings.ENGINE_COST_INPUT.fullmatch(path))] for path in given]
