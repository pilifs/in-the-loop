"""Check the output paths of the two registered proof campaigns without running a job."""
import shlex

AR = "verification/experiments/proof-01-arithmetic"
IO = "verification/experiments/proof-03-stateful-io"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def relabel_table(command, previous, label):
    """Only the positional label changes. A part can have exactly the same spelling."""
    prefix, marker, arguments = command.partition(AR + "/measure.py ")
    require(marker, "missing arithmetic measurement command")
    case, current, rest = arguments.split(" ", 2)
    require(current in (previous, previous + "-steps"), "wrong arithmetic label")
    return prefix + marker + case + " " + label + current[len(previous):] + " " + rest


def check_outputs(part, job, label):
    """Derive the actual destinations from the expanded arguments and compare all three identities."""
    row = job["batch"]["row"]
    promised = job.get("outputs", [])
    if part == "programs":
        require(not promised, "unexpected program test outputs")
        return
    wanted = [f"{IO if part == 'io' else AR}/runs/{label}/{row}"]
    if part == "tables":
        wanted.append(f"{AR}/runs/{label}-steps/{row}")
    written = []
    for step in job["steps"]:
        args = shlex.split(step["run"])
        if part == "random":
            require("lib/tools/random_arithmetic.py" in args and args.count("--out") == 1, "wrong random command")
            written.append(args[args.index("--out") + 1])
        elif part == "io":
            require(args.count("--case") == 1 and "--out" not in args, "wrong stateful command")
            run = args[args.index(IO + "/measure.py") + 1]
            written.append(f"{IO}/runs/{run}/{args[args.index('--case') + 1]}")
        else:
            require(args.count("--part") == 1 and "--runs" not in args, "wrong arithmetic command")
            index = args.index(AR + "/measure.py")
            case, run = args[index + 1:index + 3]
            written.append(f"{AR}/runs/{run}/{case}-{args[args.index('--part') + 1]}")
    require(written == wanted and sorted(promised) == sorted(wanted),
            f"{part}: command, row and declared outputs disagree")
