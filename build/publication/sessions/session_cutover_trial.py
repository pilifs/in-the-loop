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


def complete(root):
    from factory.session_cutover_inventory import migrate, providers, readers
    from factory.session_cutover_owner import transfer
    from factory.session_cutover_release import serve
    from factory.session_cutover_retirement import retire

    outcomes, witness = {}, {}
    for case in ("providers", "import", "before", "after", "readers", "retirement"):
        with isolated() as folder:
            if case in ("before", "after"):
                outcomes[case] = transfer(folder, case, witness=witness)
            elif case == "import":
                outcomes[case] = migrate(folder)
            elif case == "retirement":
                outcomes[case] = retire(folder)
            else:
                outcomes[case] = (providers if case == "providers" else readers)()
    # Also exercise Q105's mixed legacy/event-only range on its separate, empty Git stand-in.
    from factory.session_release_fixture import exercise
    with isolated():
        result = exercise()
        need(result["recovery"] == "recovered" and not result["pending"], "incomplete mixed delivery")
        outcomes["mixed"] = result
    outcomes["release"] = serve(root, outcomes, witness["after"])
    outcomes["decisions"] = {stage: dict(fixture="go", production="stop", reason=reason) for stage, reason in (
        ("capture", "no approved live evidence or recorder retirement"),
        ("transfer", "no independent hosted durability and fence evidence"),
        ("readers", "unresolved historical and compatibility gaps"),
        ("commits", "no live recovery and binding comparison"),
        ("release", "no approved serving or denial transition"))}
    outcomes["decisions"]["retirement"] = dict(fixture="report only", production="stop",
                                                reason="retention and approval pending")
    return outcomes


def main():
    import experiment
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("import", "before", "after", "release", "readers", "providers", "retirement", "full"))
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
        elif case in ("release", "full"):
            result = complete(root)
            if case == "release":
                result = result["release"]
        elif case == "providers":
            from factory.session_cutover_inventory import providers
            result = providers()
        elif case == "retirement":
            from factory.session_cutover_retirement import retire
            result = retire(root)
        elif case == "readers":
            from factory.session_cutover_inventory import readers
            result = readers()
        print(json.dumps(dict(case=case, seconds=round(time.monotonic() - start, 3), result=result,
                              production="stop", liveEvidence="pending", emptyStores=True), sort_keys=True))


if __name__ == "__main__":
    main()
