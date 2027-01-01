"""Recorded spellings of the engine and the checks, their test inventory inputs and the places that a reader asks for. Starts nothing."""
from factory.rules import landings
import pipeline
import run_evidence

WATCH = [landings, pipeline, run_evidence]


def history():
    return iter(())


def answer(given):
    if "commands" in given:
        return {command: pipeline.repository_test_summary({"run": command, "promises": {"tests": {"min": 1}}}) for command in given["commands"]}
    if "places" in given:
        return {path: list(run_evidence.recorded_places(path)) for path in given["places"]}
    return [[run_evidence.engine_prefix(path), bool(landings.ENGINE_COST_INPUT.fullmatch(path))] for path in given]
