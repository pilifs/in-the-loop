"""Bounded Q106 rehearsal. Only generated cases and new local stores, no input or destination arguments."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import time
from unittest.mock import patch

from factory.base.places import scratch
from factory.services import session_journal
from factory.services.session_cutover import need


@contextmanager
def isolated():
    programs = [shutil.which(p) for p in ("itl", "jj", "node")]
    need(all(programs), "fixture tools unavailable")
    with scratch("cutover-") as folder:
        root = Path(folder)
        env = session_journal._environment(root)
        env.update(ITL=programs[0], ITL_UNDER_TEST="1", ITL_WORK_HOME=str(root / "work"),
                   ITL_LANDING_RELAY="off", GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0",
                   PATH=os.pathsep.join([env["PATH"], *(str(Path(p).parent) for p in programs)]))
        with patch.dict(os.environ, env, clear=True):
            import artifacts
            need(artifacts.home() == root / "archive" and artifacts.cache_home() == root / "list-cache"
                 and os.environ["ITL_ORIGINALS_STORE"] == "dir:" + str(root / "store"), "wrong fixture root")
            for access in ("ordinary", "restricted"):
                need(not list(artifacts.store_for(access).list("")), "expected empty store")
            yield root


def main():
    import experiment
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("import", "before", "after", "release", "readers"))
    case = parser.parse_args().case
    experiment.require()
    os.umask(0o077)
    with isolated() as root:
        start = time.monotonic()
        if case in ("before", "after"):
            from factory.session_cutover_owner import transfer
            result = transfer(root, case)
        elif case == "import":
            from factory.session_cutover_inventory import migrate
            result = migrate(root)
        elif case == "release":
            from factory.session_cutover_release import serve
            result = serve(root)
        elif case == "readers":
            from factory.session_cutover_inventory import readers
            result = readers()
        print(json.dumps(dict(case=case, seconds=round(time.monotonic() - start, 3), result=result,
                              production="stop", liveEvidence="pending", emptyStores=True), sort_keys=True))


if __name__ == "__main__":
    main()
