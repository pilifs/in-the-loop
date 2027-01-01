"""Review a project's runs with the adapter that the plugin catalog binds to it.

    python3 projects/plugin_review.py --project java list --json
    python3 projects/plugin_review.py --project pelican --set page_size=4 list
    python3 projects/plugin_review.py --project java --selection > saved.json     # what was selected, and why
    python3 projects/plugin_review.py --project java --record compare A B > saved.json    # the choice, the request and its inputs
    python3 projects/plugin_review.py --inspect saved.json                        # what differs by now, without loading an adapter
    python3 projects/plugin_review.py --replay saved.json                         # the same answer, or the reasons why not
    python3 projects/plugin_review.py --compare saved.json --set page_size=4      # today's choice on the recorded inputs

What follows the options goes to the same reader as in a loop's own runs/review.py, which stays the usual way to ask.
A replay and a comparison take their request from the saved call.
This file is the application: it brings the code for each provider ID, reads the arguments and writes any output.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
from dataclasses import dataclass
from functools import partial
import importlib
from io import StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [folder for folder in (str(HERE), str(ROOT)) if folder not in sys.path]
from engine.python import itl_plugins  # noqa: E402
import run_review  # noqa: E402

# Standalone adapters use flat imports. Keep the package spelling identical.
if __name__ == "projects.plugin_review":
    sys.modules["plugin_review"] = sys.modules[__name__]
elif __name__ == "plugin_review" and Path(__file__).parent.name == "projects":
    sys.modules["projects.plugin_review"] = sys.modules[__name__]


INTERFACE = "loop-review/v1"
__all__ = ["ADAPTERS", "INTERFACE", "MOVED", "OWN", "Adapter", "answer", "compare", "implementations", "main", "replay", "saved_call"]
# This application, which every request goes through. The engine counts at its place before the move and after it.
OWN = {"loops/plugin_review.py", "projects/plugin_review.py", "projects/__init__.py",
       "engine/python/itl_plugins.py", "core/engine/python/itl_plugins.py"}
PELICAN = "pelican-swarm-benchmark"
PELICAN_RUNS = f"projects/{PELICAN}/runs"
# Only the code and declaration changed location. The recorded inputs have not moved.
MOVED = {f"loops/{PELICAN}/runs/{name}": f"{PELICAN_RUNS}/{name}" for name in ("component.toml", "pelican_runs.py")}

MOVED.update({f"loops/{name}": f"projects/{name}" for name in (
    "run_review.py", "run_html.py", "review_cases.py", "loop-review.toml", "review-types.toml", "queue-history.toml",
)})


@dataclass(frozen=True)
class Adapter:
    """What this application knows about one provider. `featured` are two IDs for the help text and the HTML page."""
    loop: str
    module: str
    helpers: tuple
    featured: tuple
    queue: str | None = None  # the module whose `history` this application supplies as the adapter's optional input
    directory: str | None = None

    @property
    def source(self):
        return self.directory or f"loops/{self.loop}/runs"

    def load(self):
        folder = str(ROOT / self.source)
        if folder not in sys.path:
            sys.path.insert(0, folder)
        module = importlib.import_module(self.module)
        if self.directory:
            actual = getattr(module, "__file__", None)
            itl_plugins.require(actual and Path(actual).resolve() == ROOT / self.source / (self.module + ".py"),
                                f"loaded {self.module} outside its declared location")
        found = dict(catalog=module.catalog, compare=module.compare)
        if self.queue:
            history = importlib.import_module(self.queue).history
            found = {name: partial(operation, queue=history) for name, operation in found.items()}
        return found

    def implementation(self):
        names = (self.module, *self.helpers, *filter(None, [self.queue]))
        return itl_plugins.Implementation(self.load, ("projects/run_review.py", *(f"{self.source}/{name}.py" for name in names)))


ADAPTERS = {
    "java.run-review": Adapter("java-formal-verification", "java_runs", ("sweeps",),
                               ("proof-backlog-sweep-2", "proof-backlog-sweep-3"), queue="queue_reader"),
    "pelican.run-review": Adapter(PELICAN, "pelican_runs", (), ("cover-only", "cover-and-title"), directory=PELICAN_RUNS),
}


def implementations():
    return {name: adapter.implementation() for name, adapter in ADAPTERS.items()}


def answer(root, selection, review):
    """The text of a review, with everything that its adapter looked at."""
    adapter = ADAPTERS[selection.report["id"]]
    with run_review.observed() as seen, redirect_stdout(StringIO()) as out:
        run_review.main(root, adapter.loop, selection.operations["catalog"], selection.operations["compare"], adapter.featured,
                        review, page_size=selection.settings["page_size"])
    return out.getvalue(), seen


def saved_call(path):
    """A saved answer, whose request may only read. The file could come from anywhere."""
    saved = run_review.strict_json(path.read_bytes())
    if isinstance(saved, dict) and saved.get("schema") == itl_plugins.CALL:
        review = saved.get("request")
        itl_plugins.require(isinstance(review, list) and review and all(isinstance(word, str) for word in review)
                            and review[0] in ("list", "show", "compare"), "the saved request is not list, show or compare")
    return saved


def replay(root, path):
    saved = saved_call(path)
    selection = itl_plugins.replay(root, saved, implementations(), interface=INTERFACE, moved=MOVED,
                                   identify=lambda name: run_review.identity(root, name))
    text, seen = answer(root, selection, saved["request"])
    itl_plugins.require(seen == saved["inputs"] and itl_plugins.fingerprint(text) == saved["result"],
                        "the same code and inputs gave another answer · something that was not recorded has a part in it"
                        " · --compare shows the answer of today")
    print(text, end="")
    return 0


def compare(root, path, choice):
    saved = saved_call(path)
    before = saved.get("selection") if isinstance(saved, dict) else None
    if isinstance(before, dict):
        choice = dict(choice, **{key: choice[key] or before.get(key) for key in ("project", "workflow")})
    selection, changed = itl_plugins.compare(itl_plugins.load(root), saved, implementations(), moved=MOVED, **choice,
                                             identify=lambda name: run_review.identity(root, name))
    text, _ = answer(root, selection, saved["request"])
    for row in changed:
        print(f"Changed · {row['kind']} {row['name']} · {row['recorded']} → {row['current']}", file=sys.stderr)
    same = itl_plugins.fingerprint(text) == saved["result"]
    print(f"Answer · {'the same as' if same else 'different from'} the recorded one", file=sys.stderr)
    print(text, end="")
    return 0


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description="Review runs with the adapter that .itl/plugins.toml binds to a project.",
                                     epilog="Then list, show, compare or browse, as in a loop's own runs/review.py.")
    parser.add_argument("--project", help="java or pelican, or another project with a binding")
    parser.add_argument("--workflow", help="use the defaults of this workflow in the catalog")
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="try a setting, such as page_size=4")
    kinds = parser.add_mutually_exclusive_group()
    kinds.add_argument("--selection", action="store_true", help="print the selection as JSON instead of a review")
    kinds.add_argument("--record", action="store_true", help="print the call as JSON instead of the review, to repeat it later")
    kinds.add_argument("--inspect", type=Path, metavar="FILE", help="say as JSON what keeps a saved call from being repeated")
    kinds.add_argument("--replay", type=Path, metavar="FILE", help="repeat a saved call exactly, or refuse")
    kinds.add_argument("--compare", type=Path, metavar="FILE", help="answer a saved call with the choice of today")
    parser.add_argument("review", nargs=argparse.REMAINDER, metavar="REVIEW", help="list, show ID, compare LEFT RIGHT or browse FILE")
    args = parser.parse_args(argv)
    try:
        choice = dict(project=args.project, workflow=args.workflow, settings=[itl_plugins.assignment(raw) for raw in args.set])
        itl_plugins.require(not (args.review and (args.inspect or args.replay or args.compare)),
                            "a saved call brings its own request")
        itl_plugins.require(not (any(choice.values()) and (args.inspect or args.replay)), "a replay takes no other choice of its own")
        if args.inspect:
            found = itl_plugins.inspect(root, saved_call(args.inspect), implementations(), interface=INTERFACE, moved=MOVED,
                                        identify=lambda name: run_review.identity(root, name))
            print(json.dumps(found, indent=2, allow_nan=False))
            return int(not found["exact"])
        if args.replay:
            return replay(root, args.replay)
        if args.compare:
            return compare(root, args.compare, choice)
        selection = itl_plugins.load(root).attach(implementations(), interface=INTERFACE, **choice)
        if args.selection:
            print(json.dumps(selection.report, indent=2, allow_nan=False))
            return 0
        if args.record:
            itl_plugins.require(args.review[:1] != ["browse"], "browse writes a file and cannot be recorded")
            text, seen = answer(root, selection, args.review)
            print(json.dumps(itl_plugins.record(root, selection, args.review, inputs=seen, result=text,
                                                code=set(itl_plugins.loaded(root)) - OWN), indent=2, allow_nan=False))
            return 0
    except itl_plugins.Gaps as exc:
        for row in exc.gaps:
            print(f"Gap · {row['reason']}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    adapter = ADAPTERS[selection.report["id"]]
    run_review.main(root, adapter.loop, selection.operations["catalog"], selection.operations["compare"], adapter.featured,
                    args.review, page_size=selection.settings["page_size"])
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(main())
