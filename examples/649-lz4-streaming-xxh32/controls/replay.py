def driver_args():
    return ["--partitions"]


def problems(lines):
    if len(lines) != 2 or not lines[0].startswith("selection net.jpountz.xxhash.StreamingXXHash32JavaSafe "):
        return [[0, "safe factory did not select its released Java implementation"]]
    return [] if lines[1] == "histories 262144 failures 0" else [[1, lines[1]]]
