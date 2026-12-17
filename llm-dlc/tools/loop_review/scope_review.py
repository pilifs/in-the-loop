"""Bind one private question selection to every attempt in a local source review."""
from dataclasses import dataclass
from typing import Callable

from . import digest, encode, files, impact, paths, scope_exchange, witness

FRAME = "factory-question-review/v1"


@dataclass(frozen=True)
class Comparison:
    study: paths.Scope
    target: dict
    apply: Callable
    payload: bytes
    page_sha: str

    def __call__(self, answer):
        source, rounds = self.apply(answer)
        result = self.study.implemented(self.target, source)
        return dict(source, paths=result), rounds

    def witnessed(self, answer):
        report, raw, paths_pin = self.encoded(answer)
        return report, digest(raw), paths_pin

    def encoded(self, answer):
        """The same verified rows occur in both the source and enclosing report."""
        source, _ = self.apply(answer)
        rows = encode(source["rows"])
        result = self.study.implemented(self.target, source, rows=rows)
        paths_raw = encode(result)
        report = dict(source, paths=result)
        raw = files.object_bytes(report, rows=rows, paths=paths_raw)
        return report, raw, digest(paths_raw)


def original(study, page, page_sha, *, payload=None):
    initial, rule = study.select(page["scope"])
    # The page must carry the newly derived selection, including every
    # coverage field. select() checks it byte for byte before we reuse it.
    prices = scope_exchange.reproduce_prices(study, page)
    regenerated = scope_exchange.render_bytes(payload or encode(page), initial, digest(encode(initial)), prices=prices)
    if digest(regenerated) != page_sha:
        raise ValueError("original question page differs from the regenerated review")
    return initial, rule, regenerated


def bind(page, page_sha, scope):
    """Reproduce the actual starting page, then the possibly different selection returned by its reader."""
    return _bind(page, page_sha, scope, scope_exchange.checked_page(page))


def _bind(page, page_sha, scope, checked):
    if page["answers"] is not None:
        raise ValueError("start from a proposal page without implementation answers")
    sha, pin, payload = checked
    parent, history, inputs = page["scope"], page["history"], page["inputs"]
    study = paths.Scope(history, sha, inputs, pin, parent["intent"], parent["branch"])
    target, rule, _ = original(study, page, page_sha, payload=payload)
    if scope["selected"] != "rule":
        raise ValueError("select the estimate rule before reviewing its implementation")
    if encode(scope) != encode(parent):
        target, rule = study.select(scope, implementing=True)
    return rule, Comparison(study, target, impact.fit(history, sha, scope, rule), payload, page_sha)


def _peer(plan, shared):
    page, scope = plan["page"], plan["scope"]
    payload = page if type(page) is bytes else encode(page)
    if plan["pageSha256"] != shared.page_sha or payload != shared.payload:
        raise ValueError("signed reviews start from different pages")
    if encode(scope) == encode(shared.target["scope"]["proposal"]):
        return shared
    # A new selection must reproduce on this graph before it can ask
    # about any implementation. It gets a separate call inventory.
    study = shared.study
    target, rule = study.select(scope, implementing=True)
    apply = impact.fit(study.history, study.sha, scope, rule)
    return Comparison(study, target, apply, shared.payload, shared.page_sha)


def prepare(plan):
    return _prepare(plan, None)


def start(frames, page_sha, scope, *, shared=None):
    if shared is None:
        plan, checked = scope_exchange.registration(frames)
    else:
        (_, plan), _ = frames.registration()
        checked = None
    if page_sha is not None and plan["pageSha256"] != page_sha:
        raise ValueError("question review starts from another page")
    if scope is not None and encode(scope) != encode(plan["scope"]):
        raise ValueError("question review uses another selection")
    return plan, *_prepare(plan, checked, shared)


def _prepare(plan, checked, shared=None):
    if not isinstance(plan, dict) or set(plan) != {"page", "pageSha256", "scope", "candidates"}:
        raise ValueError("unexpected question review registration")
    candidates = plan["candidates"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= witness.MAX_ATTEMPTS:
        raise ValueError(f"register between one and {witness.MAX_ATTEMPTS} candidates")
    if shared is None:
        checked = checked or scope_exchange.checked_page(plan["page"])
        _, compare = _bind(plan["page"], plan["pageSha256"], plan["scope"], checked)
    else:
        compare = _peer(plan, shared)
    evidence = dict(pageSha256=plan["pageSha256"], scopeSha256=digest(encode(plan["scope"])))
    return [(candidate, compare) for candidate in candidates], evidence


def outcome(report, *, pin=None):
    choice = report["choices"]["rule"]
    questions = choice["summary"]["questions"]
    diff = choice["scope"]
    result = dict(intendedQuestions=len(diff["intended"]), missedQuestions=len(diff["missed"]),
                  outsideQuestions=len(diff["unexpected"]), blockedQuestions=questions["blocked"],
                  unknownQuestions=questions["unknown"], pathsSha256=pin or digest(encode(report)))
    if check := choice.get("protection"):
        result.update(protectedPassesLost=len(check["exposed"]), missedWindows=len(check["missed"]))
    return result
