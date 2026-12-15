"""Use the exact pinned repository mirror as transport for the numbered regression jobs."""
from pathlib import Path
import os
import sys

from stage2 import HERE, ROOT, main, read, require
from targets import runtime_upstream


def select(case):
    spec = read(ROOT/"verification/readiness"/(os.environ["ITL_READINESS_KEY"]+".json"))
    setup = spec["describes"]
    require(setup["case"] == case.lower() and setup["batch"] == "backlog-23-numbered", "wrong source")
    mirror = next(Path(p).expanduser() for p in spec["reads"] if isinstance(p,str) and p.endswith(".git"))
    expected = setup["project"].removesuffix(".git")
    def original(url):
        require(url.removesuffix(".git") == expected, "unregistered repository")
        return mirror.as_uri()
    # The ordinary checkout code checks the commit, parent, file inventory and mutation independently.
    # The hook only supplies the Git transport, and the readiness operation binds its exact revisions.
    runtime_upstream.REMOTE = original
    print(case, expected, "via the setup mirror", mirror.name, setup["revisions"], flush=True)
    if case == "G01" and sys.argv[2:] == ["--prepared-central"]:
        # Only the transport changes. Maven still gets a fresh repository per pinned build,
        # the target's settings and arguments, and every checksum checked.
        require(setup["task"] == "core-build" and spec["repositories"] == [runtime_upstream.runtime_maven.CENTRAL],
                "unexpected Maven source")
        door = os.environ["ITL_READINESS_DOOR"]
        require(door.startswith("http://127.0.0.1:") and os.environ["ITL_READINESS_PHASE"] == "offline",
                "closed Maven mirror required")
        runtime_upstream.runtime_maven.CENTRAL = door


if __name__=="__main__":
    select(sys.argv[1])
    main(sys.argv[1])
