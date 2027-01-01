"""The local runner's reservation and physical memory gates, before the shared ledger."""

SCHEMA = "itl-runner-capacity/v1"


def exceeded(cpus, memory, cpu_limit, memory_limit):
    """Return all conflicts in the order the runner reports them."""
    gates = []
    if cpus > cpu_limit + 1e-9:
        gates.append("cpus")
    if memory > memory_limit:
        gates.append("memoryBytes")
    return gates


def below_floor(available, floor, memory):
    return available is not None and available - floor < memory


def observation(running, floor, probes):
    """Preserve summation order. An early setup made two distinct memory observations."""
    active = [dict(sequence=e["assignment"]["sequence"], cpus=e["cpus"], memoryBytes=e["memory"])
              for e in running.values()]
    return dict(schema=SCHEMA, active=active, floorBytes=floor, probes=probes)
