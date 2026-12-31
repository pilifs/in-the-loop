"""One trusted index-only render in a fresh interpreter. The pin is data."""

import os
from pathlib import Path
import resource
import sys

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import example_build as build  # noqa: E402


def scaffold(data):
    """Keep even mixed line endings and the absence of a final newline."""
    text = data.decode()
    examples, tags = build.router_regions(text)
    if examples[0] > tags[0]:
        raise ValueError("examples must precede tags")
    return (text[:examples[0]] + "<!-- examples:begin --><!-- examples:end -->"
            + text[examples[1]:tags[0]] + "<!-- tags:begin --><!-- tags:end -->"
            + text[tags[1]:]).encode()


def render(root):
    if root == TOOLS.parents[1] or any((root / p).exists() for p in
                                       (".git", ".jj", "examples/index.json", "examples/gap-inventory.md")):
        raise ValueError("expected a fresh data directory")
    # Resolve lazy imports before limiting the renderer to the input tree.
    import jsonschema  # noqa: F401
    from targets import (public_comparison, recorded_comparison, sidecar, workflow,  # noqa: F401
                         workflow_discovery, workflow_handoff, workflow_ingest)

    build.REPO = root
    build.EXAMPLES = examples = root / "examples"
    sidecar.SCHEMA = examples / "schema/target.schema.json"
    workflow.CLAIM_SCHEMA = examples / "schema/target-claim.schema.json"
    outputs = {examples / name for name in ("README.md", "index.json", "gap-inventory.md")}

    def local(event, args):
        if event == "open" and not isinstance(args[0], int):
            path = Path(os.fsdecode(args[0])).resolve()
            if not path.is_relative_to(root) or (args[2] & (os.O_WRONLY | os.O_RDWR) and path not in outputs):
                raise RuntimeError("index renderer tried to access a file outside its inputs or outputs")
        if event in ("subprocess.Popen", "os.system", "os.exec", "socket.connect", "socket.getaddrinfo"):
            raise RuntimeError("index renderer requires an external operation")

    sys.addaudithook(local)
    if build.main(["--index-only"]) != 0:
        raise RuntimeError("index renderer refused the selection")


if __name__ == "__main__":
    if sys.argv[1:] != ["--private-tree"] or not sys.flags.isolated:
        sys.exit("Run catalog.py from the trusted checkout.")
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
    render(Path.cwd())
