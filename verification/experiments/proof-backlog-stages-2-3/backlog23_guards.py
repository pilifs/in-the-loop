"""Independent domain membership and concrete boundary examples for the registered Study entries."""

INT_MIN = -(1 << 31)
INT_MAX = -INT_MIN - 1
LONG_MIN = -(1 << 63)
LONG_MAX = -LONG_MIN - 1


def member(card, spec, args):
    if len(args) != len(spec["slots"]):
        return False
    for slot, v in zip(spec["slots"], args):
        minimum = {"int": INT_MIN, "long": LONG_MIN}[slot["type"]]
        if type(v) is not int or not minimum <= v < -minimum:
            return False
    if "point" in spec:
        return list(args) == spec["point"]
    key, n = spec["id"], args[0]
    if card == "S01":
        return True
    if card == "S02":
        return n in (0,1)
    if card == "S03":
        return 0 <= args[1] <= n <= 7 and args[2] >= 0
    if card == "S04":
        m, at = args[1:3]
        return 0 <= n <= 5 and 0 <= m <= 7 and 0 <= at < max(m,n,1)
    if card == "S05":
        return 1 <= n <= 7 and (key == "whole" or 0 <= args[1] < args[2] <= n)
    if card == "S06":
        p, m, off, k = args[1:5]
        return 0 <= p <= n <= 5 and 0 <= off <= m <= 4 and 0 <= k <= m-off
    if card == "S07":
        return 0 <= args[1] <= n <= 6 and args[-1] >= 0 and (key != "marked" or 0 <= args[2] <= 6)
    if card == "S08":
        return 0 <= n < 84
    if card == "S09":
        return 0 <= n <= 6
    if card == "S10":
        return 0 <= n <= 7 and args[1] in (1,2) and 0 <= args[2] <= 7
    if card == "S11":
        kind, dest, src, off, pos, k = args[:6]
        overload, purpose = key.split("-")
        return (kind == ("array","relative","absolute","agrona").index(overload) and
                1 <= dest <= 6 and 1 <= src <= 6 and 0 <= off <= src and 0 <= pos <= dest and
                1 <= k <= 6 and (k > src-off) == (purpose == "reject"))
    if card == "S12":
        return -1000 <= args[1] <= 1000
    raise ValueError(card)


# These are point observations of the predicate, not proofs or replacements for the original callers.
# Each tuple gives the primitive inputs, the expected parent outcome and the fix outcome.
def boundaries(card, spec):
    key = spec["id"]
    if "point" in spec:
        return []
    both = (True,True)
    changed = (False,True)
    neither = (False,False)
    if card == "S01":
        low,high = (INT_MIN,INT_MAX) if key == "highByte" else (LONG_MIN,LONG_MAX)
        return [([low], *changed), ([high], *both), ([0], *both)]
    if card == "S02":
        return [([0,0,INT_MAX], *changed), ([1,INT_MIN,INT_MIN], *changed), ([1,127,127], *both)]
    if card == "S03":
        units = [97,98,99,0,0xd800,0xdfff,0xdc00]
        return [([0,0,0,*units], *both), ([3,2,LONG_MAX,*units], *changed), ([7,7,0,*units], *both)]
    if card == "S04":
        cells = [99,0,1,2,3,4,77,77,77,77,77,77,77]
        return [([0,0,0,*cells], *both), ([5,2,4,*cells], *both),
                ([4,7,6,*cells], "java.lang.ArrayIndexOutOfBoundsException", True)]
    if card == "S05":
        if key == "whole":
            return [([1,INT_MIN,1,2,3,4,5,6,7], *both), ([3,INT_MIN,1,2,3,4,5,6,7], *changed)]
        return [([7,1,6,INT_MIN,9,1,2,3,4,5,8], *changed), ([7,6,7,INT_MAX,9,1,2,3,4,5,8], *both)]
    if card == "S06":
        cells = [1,2,3,4,5,7,8,9,10,6]
        return [([0,0,0,0,0,*cells], *both), ([5,0,3,0,3,*cells], *changed), ([5,5,4,0,4,*cells], *both)]
    if card == "S07":
        if key == "marked":
            return [([5,0,2,4], *neither), ([6,6,6,0], *both)]
        return [([0,0,0], *both), ([3,0,3 if key == "capped" else 5], *changed)]
    if card == "S08":
        return [([13 if key.startswith("max") else 10], *changed), ([0], *both), ([83], *both)]
    if card == "S09":
        a,b = (2143289345,-4194302) if key == "floats" else (9221120237041090561,-2251799813685246)
        cells = [a,0,b,0,a,b]
        return [([6,INT_MAX,*cells], *changed), ([6,INT_MIN,*cells], *both), ([0,INT_MAX,*cells], *both)]
    if card == "S10":
        return [([5,1,4,97,98,99,0xd83d,0xde00,0,0], *(neither if key == "both" else changed)),
                ([7,2,7,46,46,97,98,99,46,46], *both)]
    if card == "S11":
        kind = ("array","relative","absolute","agrona").index(key.split("-")[0])
        cells = [1,2,3,4,0,0,31,32,33,0,0,0]
        if key.endswith("valid"):
            return [([kind,4,3,0,3,3,*cells], *both)]
        return [([kind,4,3,1,3,3,*cells], *changed), ([kind,4,3,1,0,3,*cells], *both)]
    if card == "S12":
        expect = both if key == "parse" else changed
        return [([LONG_MIN,-999], *expect), ([LONG_MAX,999], *expect), ([0,-999], *both),
                ([LONG_MIN,-1000], *both), ([LONG_MAX,1000], *both)]
    raise ValueError(card)
