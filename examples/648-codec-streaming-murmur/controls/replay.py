def driver_args():
    return ["--histories"]


def problems(lines):
    return [] if lines == ["histories 990 failures 0"] else [[0, "released caller or independent vectors disagreed"]]
