"""Bind one private question selection to every attempt in a local source review."""
from dataclasses import dataclass
from typing import Callable

from . import digest, encode, impact, paths, scope_exchange, witness

FRAME = "factory-question-review/v1"


@dataclass(frozen=True)
class Comparison:
    study: paths.Scope
    target: dict
    apply: Callable

    def __call__(self, answer):
        source, rounds = self.apply(answer)
        result = self.study.implemented(self.target, source)
        return dict(source, paths=result), rounds


def original(study, page, page_sha):
    initial, rule = study.select(page["scope"])
    regenerated = scope_exchange.render(page["history"], page["inputs"], initial, digest(encode(initial)), None)
    if digest(regenerated) != page_sha:
        raise ValueError("original question page differs from the regenerated review")
    return initial, rule, regenerated


def bind(page, page_sha, scope):
    """Reproduce the actual starting page, then the possibly different selection returned by its reader."""
    if page["answers"] is not None:
        raise ValueError("start from a proposal page without implementation answers")
    sha, pin = scope_exchange.validate(page)
    parent, history, inputs = page["scope"], page["history"], page["inputs"]
    study = paths.Scope(history, sha, inputs, pin, parent["intent"], parent["branch"])
    initial, rule, _ = original(study, page, page_sha)
    if scope["selected"] != "rule":
        raise ValueError("select the estimate rule before reviewing its implementation")
    target = initial
    if encode(scope) != encode(parent):
        target, rule = study.select(scope, implementing=True)
    return rule, Comparison(study, target, impact.fit(history, sha, scope, rule))


def prepare(plan):
    if set(plan) != {"page", "pageSha256", "scope", "candidates"}:
        raise ValueError("unexpected question review registration")
    candidates = plan["candidates"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= witness.MAX_ATTEMPTS:
        raise ValueError(f"register between one and {witness.MAX_ATTEMPTS} candidates")
    _, compare = bind(plan["page"], plan["pageSha256"], plan["scope"])
    evidence = dict(pageSha256=plan["pageSha256"], scopeSha256=digest(encode(plan["scope"])))
    return [(candidate, compare) for candidate in candidates], evidence


def outcome(report):
    choice = report["choices"]["rule"]
    questions = choice["summary"]["questions"]
    diff = choice["scope"]
    result = dict(intendedQuestions=len(diff["intended"]), missedQuestions=len(diff["missed"]),
                  outsideQuestions=len(diff["unexpected"]), blockedQuestions=questions["blocked"],
                  unknownQuestions=questions["unknown"], pathsSha256=digest(encode(report)))
    if check := choice.get("protection"):
        result.update(protectedPassesLost=len(check["exposed"]), missedWindows=len(check["missed"]))
    return result
