"""Compare a private inventory result with the admitted blobs. No lookup by title, time or tree tip."""
from __future__ import annotations

import json
from pathlib import Path
import re
from time import perf_counter_ns

from factory import ROOT
from factory.base.places import scratch
from factory.base.refs import key
from factory.services import script_dark as evidence
from factory.services.script_dark import Gap, HANDLER, PATHS, digest, require


def _project(git, commit, tree, edition):
    """The only argument from the publication is its madeFrom revision. Never pass expected bytes."""
    import script_inventory
    try:
        result = script_inventory.inventory_at(git.root, commit)
        require(result.commit == commit and result.tree == tree, "wrong-private-input")
        require(result.classifier_sha256 == edition["classifier"] == result.renderer_sha256
                and evidence.edition() == edition, "private-edition")
        require(re.fullmatch("[a-f0-9]{64}",result.input_sha256), "private-input-unidentified")
        files = result.outputs
        require(set(files) == set(PATHS) and all(type(raw) is bytes for raw in files.values())
                and result.digests == {k:digest(v) for k,v in files.items()}, "private-output")
        group = key([result.input_sha256, result.classifier_sha256, result.renderer_sha256])
        return group, dict(files)
    except Gap:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OSError, RuntimeError, SystemExit):
        raise Gap("private-render-unavailable") from None


def _compare(projected, admitted, receipt):
    """Check both byte streams and independently require both to match the receipt."""
    return (set(projected) == set(admitted) == set(receipt) == set(PATHS)
            and all(projected[p] == admitted[p] and digest(admitted[p]) == receipt[p] == digest(projected[p])
                    for p in PATHS))


def _caller(view, commit):
    """A fresh view of an unrequested change is a separate same-code control."""
    import writer_projections

    git = view.git
    require(view.lines.get(commit,0) > 0 and commit not in view.requested
            and all(b != commit and c != commit for _,b,c,_,_ in view.outputs), "not-caller-only")
    tree, parents, _ = evidence._commit(git,commit)
    require(len(parents) == 1 and set(git.changes(parents[0],commit)).isdisjoint(PATHS),
            "caller-output-changed")
    _, private = _project(git,commit,tree,view.end["edition"])
    try:
        with scratch("inventory-reference-") as root:
            legacy = writer_projections.script_outputs(git,commit,Path(root))
    except (OSError, ValueError, RuntimeError, SystemExit):
        raise Gap("caller-reference") from None
    require(legacy is not None and private == legacy, "caller-reference")
    require(private != _admitted(git,commit), "caller-no-change")


def _admitted(git, revision):
    try:
        return evidence._blobs(git,revision)
    except Gap:
        raise
    except (OSError, ValueError, RuntimeError, KeyError):
        raise Gap("output-unavailable") from None


def compare(fixture, series, *, timings=None):
    """Consume only joined PagePublished events. Timing is outside the deterministic result."""
    view = evidence.inspect(fixture,series)
    counts, trees, classes = view.counts, {}, {}
    for at, commit, published, tree, files in view.outputs:
        started = perf_counter_ns()
        try:
            group, projected = _project(view.git,commit,tree,view.end["edition"])
            require(trees.setdefault(tree,group) == group, "input-inconsistent")
            # Read C only after the renderer has returned its complete pair at B.
            admitted = _admitted(view.git,published)
            matched = _compare(projected,admitted,files)
            counts["sameCode"] += 1
            if group in classes:
                counts["repeatedInputs"] += 1
            classes[group] = classes.get(group,True) and matched
            if not matched:
                view.gap(at,"files-differ")
        except Gap as problem:
            counts["incomparable"] += 1
            view.gap(at,str(problem))
        finally:
            if timings is not None:
                timings.append((perf_counter_ns()-started)/1_000_000)
    counts["matched"] = sum(classes.values())
    counts["differing"] = len(classes)-counts["matched"]
    for commit in dict.fromkeys(view.events["controls"]):
        try:
            _caller(view,commit)
            counts["callerOnly"] += 1
        except Gap as problem:
            view.gap(view.lines.get(commit,0),str(problem))
    return view.report()


def frozen_sample():
    """Two explicitly selected checked-in landing replays. Only the decision is observable."""
    from replays.landings import component

    result = dict(source="saved-replays", positive=0, negative=0, decisionsMatched=0,
                  attempts=None, historicalOutputs=0, realInputs=0, prospectiveInputs=0, authorized=False)
    samples = []
    for name in ("d46d369365", "338e163576"):
        path = ROOT/"replays/landings"/(name+".json")
        require(not path.is_symlink() and path.stat().st_size <= 8192,"unexpected-replay")
        raw = path.read_bytes()
        case = json.loads(raw)
        actual = component.answer(case["input"])
        result["positive" if HANDLER in actual["projections"] else "negative"] += 1
        result["decisionsMatched"] += actual == case["answer"]
        samples.append(digest(raw))
    require(key(samples) == "9f071b17fc6b07cd857076dba1610238fc808c5b140730327b6774c6610e55e4", "replay-changed")
    return dict(result, sample=key(samples))
