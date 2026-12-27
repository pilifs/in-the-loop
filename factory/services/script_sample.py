"""Restartable, private script comparisons. Only disposable sources have an adapter."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re

from factory.base.refs import encoded, full_sha, key
from factory.landing import landing_record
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
                (__file__, dark.__file__, render.__file__, script_windows.__file__,
                 landing_record.__file__)]
        return key([FORM, "fixture", self.producer, self.repository, full_sha(self.candidate), self.cut, dark.edition(), code])


def _packet(producer, packet, pin):
    """Select the decoder from the independent source, never a label supplied with the bytes."""
    if producer == "q193":
        dark.verify_pin(packet, pin)
        return packet, None
    from factory.services.script_observations import MAX_OBSERVATIONS

    require(len(encoded(packet)) <= BUDGET and key(packet) == pin, "wrong-evidence-pin")
    require(set(packet) == {"form", "interval", "observations", "gaps"}
            and type(packet["form"]) is int and packet["form"] == 1, "unsupported-evidence")
    require(packet["gaps"] == [], "producer-incomplete")
    interval = packet["interval"]
    dark.verify_pin(interval, key(interval))  # The external digest covered the entire envelope.
    rows = packet["observations"]
    require(type(rows) is list and len(rows) == len(interval["attempts"]), "observation-count")
    require(len(rows) <= dark.LIMIT and sum(len(encoded(row)) for row in rows) <= MAX_OBSERVATIONS,
            "observation-bound")
    return interval, rows


def _observed(window, interval, observations):
    """Require one companion per actual lease. Do not infer a missing lease from a final try count."""
    for attempt, row in zip(interval["attempts"], observations, strict=True):
        state = attempt["state"]
        require(state in ("waiting", "done", "inapplicable"), "unresolved-producer-attempt")
        expected = dict(request=attempt["request"], ordinal=attempt["ordinal"], state=state,
                        producer=window.end["edition"], settlement="retry" if state == "waiting" else "done")
        if state == "inapplicable":
            # Window has independently checked marker absence, admission and settlement.
            tree, _, _ = dark._commit(window.git, attempt["input"])
            expected.update(input=attempt["input"], tree=tree)
        elif state == "done":
            event = attempt["event"]
            require(event in window.published and event in window.ledger, "unlinked-observation")
            fact = window.ledger[event]
            submission = fact["cause"]
            receipt = window.accepted[submission]
            expected.update(input=fact["input"], tree=attempt["seal"]["tree"], submission=submission,
                            descriptor=receipt["descriptor"], event=event, seal=attempt["seal"])
        require(encoded(row) == encoded(expected), "observation-differs")


def _empty(selection):
    return dict(binding=selection.binding(), end=None, latest=None, windows=0, verified=0,
                after=selection.cut == BEGIN, open={}, unackedMatches=[], deliveries={}, lines={}, seen={},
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
    matched = set(state["unackedMatches"])
    for at, commit, published, tree, files in window.reads:
        state["scans"] += 1
        try:
            group, private = render._project(window.git, commit, tree, window.end["edition"])
            admitted = render._admitted(window.git, published)
            if _pair(state, tree, group, private, admitted, files):
                matched.add(at)
            else:
                window.gap(at, "files-differ")
            window.counts["sameCode"] += 1
        except Gap as exc:
            window.gap(at, str(exc))
            window.counts["incomparable"] += 1
    # Only a settled retry with a verified pair demonstrates recovery. The bytes may have
    # been checked earlier, when the publication was durable but the acknowledgment was lost.
    window.counts["recovered"] = len(matched & window.retried)
    state["unackedMatches"] = sorted(matched & {row["at"] for row in state["open"].values()})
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


def _progress(groups, complete):
    """Apply the same two minima to each population. A gap blocks the result at any size."""
    matched = [entry for entry in groups if entry["matched"]]
    distinct = len(matched)
    prospective = sum(row["after"] for row in matched)
    arithmetic = distinct >= 100 and prospective >= 30
    return dict(distinct=distinct, beforeCut=distinct - prospective, afterCut=prospective,
                meetsCounts=arithmetic, passes=complete and arithmetic)


def _report(state):
    gaps = sorted(state["gaps"])
    blockers = []
    if gaps:
        blockers.append("evidence-gap")
    if state["open"]:
        blockers.append("unsettled")
    if not state["after"]:
        blockers.append("candidate-cut-unseen")
    complete = not blockers
    synthetic = _progress(state["groups"].values(), complete)
    # No cleared source exists. Neither a payload nor a caller-supplied switch selects one.
    real = _progress((), False)
    groups = len(state["groups"])
    counts = dict(state["totals"], matched=synthetic["distinct"], differing=groups - synthetic["distinct"],
                  repeatedInputs=state["totals"]["sameCode"] - groups)
    coverage = {k:counts[k] for k in ("changed", "unchanged", "lateInputs", "retries", "recovered")}
    return dict(source="fixture", windows=state["windows"], verifiedThrough=state["verified"],
                records=state["end"]["records"], scans=state["scans"], distinctTrees=len(state["trees"]),
                observations=counts, earliest=gaps[0] if gaps else None, gaps=len(gaps), complete=complete,
                synthetic=synthetic, coverage=coverage, historicalOutputs=0, realInputs=real["distinct"],
                prospectiveInputs=real["afterCut"], historicalInputs=real["beforeCut"],
                remaining=dict(real=100 - real["distinct"], prospective=30 - real["afterCut"]),
                blockers=blockers + ["no-cleared-source", "real-coverage-missing", "approval-required"],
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

    def append(self, fixture, packet, pin):
        """The producer supplies an independent digest of the entire packet."""
        try:
            interval, observations = _packet(self.selection.producer, packet, pin)
            return self._advance(fixture, interval, pin, observations)
        except Gap:
            raise
        except (KeyError, TypeError, AttributeError, IndexError, ValueError, OverflowError, OSError, RuntimeError, SystemExit):
            raise Gap("interval-unreadable") from None

    def _advance(self, fixture, interval, pin, observations):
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
        if observations is not None:
            _observed(window, interval, observations)
        _compare(state, window)
        state["after"] |= pin == self.selection.cut
        state.update(end=end, latest=pin)
        require(state["binding"] == self.selection.binding(), "code-changed")
        self._install(state)
        return True

    def report(self, latest):
        """Require the independently selected last packet, including after a restart."""
        state = self._state()
        require(state["windows"] > 0 and state["latest"] == latest, "selection-incomplete")
        return dict(_report(state), producer=self.selection.producer)

    def work(self):
        state = self._state()
        return dict(resumedAt=self.start, windowsRead=state["windows"] - self.start,
                    renderScans=state["scans"] - self.scans, checkpointBytes=len(self._raw))
