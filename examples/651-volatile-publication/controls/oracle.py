import json


def driver_args():
    return ["0", "1", "2", "3"]


def problems(lines):
    expected = {0: -1, 1: 42, 2: 1, 3: 10}
    seen = {}
    for line in lines:
        row = json.loads(line)
        selector, result = row["selector"], row["result"]
        if type(selector) is not int or type(result) is not int or selector in seen or selector not in expected:
            raise ValueError("invalid or repeated serial observation")
        seen[selector] = result
    return [[n, f"expected {value}, observed {seen.get(n)}"] for n, value in expected.items() if value != seen.get(n)]
