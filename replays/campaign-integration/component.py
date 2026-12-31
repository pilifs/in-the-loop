"""Synthetic facts of a moved line and a failed trial, before and after writer reconciliation."""
import sys

code: str
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.base.problem import Problem
    from factory.rules import campaign_integration, campaigns
finally:
    sys.path.pop(0)

WATCH = [campaign_integration, campaigns]


def history():
    return iter(())


def answer(given):
    answers = []
    for case in given["attempts"]:
        actor = campaigns.DISPATCHER if case["dispatcher"] else given["manager"]
        try:
            receipt = campaign_integration.ticket(actor, given["view"], given["freeze"], case["reply"],
                                                  given["trial"], given["trial"]["line"])
            answers.append(receipt)
        except Problem as error:
            answers.append(dict(refusal=str(error)))
    return answers
