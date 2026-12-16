"""The local runner's reservation and physical memory gates, before the shared ledger."""
import math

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


def checked(record, assignment):
    """Project only numeric inputs. Check relationships to the receipt during replay."""
    def size(n):
        if type(n) is not int or n < 0:
            raise ValueError("invalid capacity byte count")
        return n

    def request(row):
        cpus = row["cpus"]
        if type(cpus) not in (int, float) or not math.isfinite(cpus) or cpus < 0:
            raise ValueError("invalid CPU reservation")
        return dict(cpus=cpus, memoryBytes=size(row["memoryBytes"]))

    active = [dict(sequence=size(r["sequence"]), **request(r)) for r in record["active"]]
    probes = [dict(availableBytes=None if r["availableBytes"] is None else size(r["availableBytes"]),
                   **request(r)) for r in record["probes"]]
    if (record["schema"] != SCHEMA or [r["sequence"] for r in active] != assignment["active"]
            or len(probes) != 1 + int(assignment["early"])):
        raise ValueError("capacity observation disagrees with assignment")
    return dict(schema=SCHEMA, active=active, floorBytes=size(record["floorBytes"]), probes=probes)
