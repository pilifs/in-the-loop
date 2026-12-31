"""Pure membership decisions on invented inputs. Campaigns have no operational history."""
import sys
from pathlib import Path

# The Pairs identity helpers import engine.python from this same checkout.
code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.base.problem import Problem
    from factory.rules import campaigns
finally:
    sys.path.pop(0)

WATCH = [campaigns]


def history():
    return iter(())


def answer(given):
    state = given["before"]
    answers = []
    for decision in given["steps"]:
        try:
            state = campaigns.decide(state, **decision)
        except Problem as error:
            answers.append({"refusal": str(error)})
        else:
            answers.append({k: state[k] for k in ("state", "generation", "retained", "holds", "outstanding")})
    return answers
