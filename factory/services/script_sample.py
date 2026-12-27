"""Restartable, private script comparisons. Only disposable sources have an adapter."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re

from factory.base.refs import encoded, full_sha, key
from factory.services import script_dark as dark, script_dark_render as render, script_windows
from factory.services.script_dark import BUDGET, Gap, digest, require

BEGIN = key(["before the first disposable observation"])
FORM = 1


@dataclass(frozen=True)
class Selection:
    """Keep these three pins outside the observations. The cut is the last pre-freeze packet."""

    repository: str
    candidate: str
    cut: str
    producer: str = "q193"

    def binding(self):
        require(self.repository and isinstance(self.cut, str) and re.fullmatch("[0-9a-f]{64}", self.cut),
                "unverified-boundary")
        require(self.producer in ("q193", "q211"), "unsupported-producer")
        code = [digest(Path(p).read_bytes()) for p in
                (__file__, dark.__file__, render.__file__, script_windows.__file__)]
        return key([FORM, "fixture", self.producer, self.repository, full_sha(self.candidate), self.cut, dark.edition(), code])


def _empty(selection):
    return dict(binding=selection.binding(), end=None, latest=None, windows=0, verified=0,
                after=selection.cut == BEGIN, open={}, deliveries={}, lines={}, seen={},
                totals={}, groups={}, trees={}, gaps=[], scans=0)


def _pair(state, tree, group, projected, admitted, files):
    """Compare both bytes every time. Even a later good pair cannot cure a differing repeat."""
    require(state["trees"].setdefault(tree, group) == group, "input-inconsistent")
    groups = state["groups"]
    matched = render._compare(projected, admitted, files)
    if group in groups:
        entry = groups[group]
        matched = matched and entry["pair"] == key(files)
        entry["matched"] &= matched
    else:
        groups[group] = dict(after=state["after"], matched=matched, pair=key(files))
    return matched


def _compare(state, window):
    for at, commit, published, tree, files in window.reads:
        state["scans"] += 1
        try:
            group, private = render._project(window.git, commit, tree, window.end["edition"])
            admitted = render._admitted(window.git, published)
            if not _pair(state, tree, group, private, admitted, files):
                window.gap(at, "files-differ")
            window.counts["sameCode"] += 1
        except Gap as exc:
            window.gap(at, str(exc))
            window.counts["incomparable"] += 1
    totals = state["totals"]
    for name, delta in window.counts.items():
        if name in ("pending", "unacknowledged"):
            totals[name] = delta
        elif delta is None or totals.get(name, 0) is None:
            totals[name] = None
        else:
            totals[name] = totals.get(name, 0) + delta
    state["gaps"].extend([at, why] for at, why in sorted(set(window.gaps)))
    if not state["gaps"] and not state["open"]:
        state["verified"] = state["windows"]


def _report(state):
    matched = [entry for entry in state["groups"].values() if entry["matched"]]
    distinct = len(matched)
    prospective = sum(row["after"] for row in matched)
    groups = len(state["groups"])
    counts = dict(state["totals"], matched=distinct, differing=groups - distinct,
                  repeatedInputs=state["totals"]["sameCode"] - groups)
    gaps = sorted(state["gaps"])
    blockers = []
    if gaps:
        blockers.append("evidence-gap")
    if state["open"]:
        blockers.append("unsettled")
    if not state["after"]:
        blockers.append("candidate-cut-unseen")
    complete = not blockers
    coverage = {k:counts[k] for k in ("changed", "unchanged", "lateInputs", "retries", "recovered")}
    arithmetic = distinct >= 100 and prospective >= 30
    return dict(source="fixture", windows=state["windows"], verifiedThrough=state["verified"],
                records=state["end"]["records"], scans=state["scans"], observations=counts,
                earliest=gaps[0] if gaps else None, gaps=len(gaps), complete=complete,
                synthetic=dict(distinct=distinct, beforeCut=distinct - prospective, afterCut=prospective,
                               meetsCounts=arithmetic, passes=complete and arithmetic and all(coverage.values())),
                coverage=coverage, historicalOutputs=0, realInputs=0, prospectiveInputs=0,
                blockers=blockers + ["no-cleared-source", "need-100-real", "need-30-prospective",
                                     "real-coverage-missing", "approval-required"],
                authorized=False)


class Sample:
    """Advance only after checking a full, bounded successor. Never open a writer or journal."""

    def __init__(self, selection):
        self.selection = selection
        self._install(_empty(selection))
        self.start = self.scans = 0

    def _install(self, state):
        raw = encoded(state).encode()
        require(len(raw) <= BUDGET, "checkpoint-full")
        self._raw, self._pin = raw, digest(raw)

    @classmethod
    def reopen(cls, selection, raw, checkpoint_pin):
        # The latest expected digest is independent of both the checkpoint and the input.
        require(type(raw) is bytes and 0 < len(raw) <= BUDGET and digest(raw) == checkpoint_pin,
                "checkpoint-unavailable")
        try:
            state = json.loads(raw)
            sample = cls(selection)
            require(state["binding"] == sample._state()["binding"] and state["windows"] > 0
                    and encoded(state).encode() == raw, "checkpoint-stale")
            sample._install(state)
            sample.start, sample.scans = state["windows"], state["scans"]
            return sample
        except Gap:
            raise
        except (KeyError, TypeError, ValueError, RecursionError):
            raise Gap("checkpoint-invalid") from None

    def _state(self):
        require(digest(self._raw) == self._pin, "checkpoint-changed")
        state = json.loads(self._raw)
        require(state["binding"] == self.selection.binding(), "checkpoint-stale")
        return state

    def checkpoint(self):
        self._state()
        return self._raw, self._pin

    def append(self, fixture, interval, pin):
        """The Q193 fixture producer supplies a separate expected interval digest."""
        try:
            require(self.selection.producer == "q193", "wrong-source")
            dark.verify_pin(interval, pin)
            return self._advance(fixture, interval, pin)
        except Gap:
            raise
        except (KeyError, TypeError, AttributeError, IndexError, ValueError, OverflowError, OSError, RuntimeError, SystemExit):
            raise Gap("interval-unreadable") from None

    def _advance(self, fixture, interval, pin):
        state = self._state()
        end = interval["end"]
        require(fixture.lab.isolated() and fixture.git.root == fixture.lab.root
                and self.selection.repository == fixture.lab.repository == end["repository"],
                "wrong-repository")
        require(end["edition"] == dark.edition(), "code-changed")
        if state["latest"] == pin:
            return False
        dark.successor(interval, state["end"])
        state["windows"] += 1
        window = script_windows.Window(fixture.git, interval, state).verify(interval)
        _compare(state, window)
        state["after"] |= pin == self.selection.cut
        state.update(end=end, latest=pin)
        self._install(state)
        return True

    def report(self, latest):
        """Require the independently selected last packet, including after a restart."""
        state = self._state()
        require(state["windows"] > 0 and state["latest"] == latest, "selection-incomplete")
        return _report(state)

    def work(self):
        state = self._state()
        return dict(resumedAt=self.start, windowsRead=state["windows"] - self.start,
                    renderScans=state["scans"] - self.scans, checkpointBytes=len(self._raw))
