"""The memory limit for the Python scripts that agents start themselves."""
import time

from .. import ROOT
from ..run import LATER, PERSON, Answer, Refused, command

SWITCH = "python3 -m factory.services.python_limit"


@command("memory-limit", group=True)
def memory_limit():
    """Which agents' own Python scripts really get their memory limit.

    For each agent it is switched on for: whether its last script got the limit, how many ran without and why,
    what was stopped at the limit, and what runs now."""
    from engine.python import itl_work
    from ..services import python_limit
    switch, now = python_limit.Switch(), time.time_ns()
    try:
        work = itl_work.Work(ROOT)
        seen = python_limit.look(switch, now, lambda name: python_limit.identity(work, name))
    except itl_work.WorkError:
        raise Refused("the journal of factory pairs can't be read, so nobody can say whose conversation is which", LATER) from None
    return Answer(python_limit.report(seen, now), seen)


@command("memory-limit on", PERSON, person=f"{SWITCH} on NAME")
def switch_on(name):
    """Give each Python script that this agent starts from now on 16 GiB at most."""


@command("memory-limit off", PERSON, person=f"{SWITCH} off NAME")
def switch_off(name):
    """Take it back for new scripts. With the last agent, its files go too."""
