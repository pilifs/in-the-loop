import json

# Each result encodes the returned identity, selected heap cells or caught exception.
EXPECTED = (11, 1, 2, 12, 201, 1, 31, 41, 41, 52, 151, 102, 110, 151)


def driver_args():
    return [str(code) for code in range(len(EXPECTED))]


def problems(lines):
    pending = set(range(len(EXPECTED)))
    errors = []
    for line in lines:
        row = json.loads(line)
        code = row["input"]
        if type(code) is not int or code not in pending or type(row["result"]) is not int:
            raise ValueError("invalid or repeated reference-array observation")
        pending.remove(code)
        if row["result"] != EXPECTED[code]:
            errors.append([code, f"expected {EXPECTED[code]}, observed {row['result']}"])
    if pending:
        raise ValueError(f"missing reference-array selectors {sorted(pending)}")
    return errors
