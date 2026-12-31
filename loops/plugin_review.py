"""Review a project's runs with the adapter that the plugin catalog binds to it.

    python3 loops/plugin_review.py --project java list --json
    python3 loops/plugin_review.py --project pelican --set page_size=4 list
    python3 loops/plugin_review.py --project java --selection > saved.json     # what was selected, and why
    python3 loops/plugin_review.py --replay saved.json list                    # the same selection, whatever is bound now

What follows the options goes to the same reader as in a loop's own runs/review.py, which stays the usual way to ask.
This file is the application: it brings the code for each provider ID, reads the arguments and writes any output.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [folder for folder in (str(HERE), str(ROOT)) if folder not in sys.path]
from engine.python import itl_plugins  # noqa: E402
import run_review  # noqa: E402

INTERFACE = "loop-review/v1"


@dataclass(frozen=True)
class Adapter:
    """What this application knows about one provider. `featured` are two IDs for the help text and the HTML page."""
    loop: str
    module: str
    helpers: tuple
    featured: tuple

    def load(self):
        folder = str(HERE / self.loop / "runs")
        if folder not in sys.path:
            sys.path.insert(0, folder)
        module = importlib.import_module(self.module)
        return dict(catalog=module.catalog, compare=module.compare)

    def implementation(self):
        names = (self.module, *self.helpers)
        return itl_plugins.Implementation(self.load, ("loops/run_review.py", *(f"loops/{self.loop}/runs/{name}.py" for name in names)))


ADAPTERS = {
    "java.run-review": Adapter("java-formal-verification", "java_runs", ("sweeps", "phase_history"),
                               ("proof-backlog-sweep-2", "proof-backlog-sweep-3")),
    "pelican.run-review": Adapter("pelican-swarm-benchmark", "pelican_runs", (), ("cover-only", "cover-and-title")),
}


def select(args, root=ROOT):
    implementations = {name: adapter.implementation() for name, adapter in ADAPTERS.items()}
    if args.replay:
        itl_plugins.require(not (args.project or args.workflow or args.set), "a replay takes no other choice of its own")
        selection = itl_plugins.replay(root, run_review.strict_json(args.replay.read_bytes()), implementations)
        itl_plugins.require(selection.report.get("interface") == INTERFACE, f"the saved selection is not for {INTERFACE}")
        page_size = selection.settings.get("page_size")
        itl_plugins.require(type(page_size) is int and 1 <= page_size <= 1000,
                            "the saved selection has an invalid page_size setting")
        return selection
    return itl_plugins.load(root).attach(implementations, interface=INTERFACE, project=args.project, workflow=args.workflow,
                                         settings=[itl_plugins.assignment(raw) for raw in args.set])


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description="Review runs with the adapter that .itl/plugins.toml binds to a project.",
                                     epilog="Then list, show, compare or browse, as in a loop's own runs/review.py.")
    parser.add_argument("--project", help="java or pelican, or another project with a binding")
    parser.add_argument("--workflow", help="use the defaults of this workflow in the catalog")
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="try a setting, such as page_size=4")
    parser.add_argument("--selection", action="store_true", help="print the selection as JSON instead of a review")
    parser.add_argument("--replay", type=Path, metavar="FILE", help="use a saved selection")
    parser.add_argument("review", nargs=argparse.REMAINDER, metavar="REVIEW", help="list, show ID, compare LEFT RIGHT or browse FILE")
    args = parser.parse_args(argv)
    try:
        selection = select(args, root)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for gap in selection.gaps:
        print(f"Gap · {gap}", file=sys.stderr)
    if args.selection:
        print(json.dumps(selection.report, indent=2, allow_nan=False))
        return
    adapter = ADAPTERS[selection.report["id"]]
    run_review.main(root, adapter.loop, selection.operations["catalog"], selection.operations["compare"], adapter.featured,
                    args.review, page_size=selection.settings["page_size"])


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
