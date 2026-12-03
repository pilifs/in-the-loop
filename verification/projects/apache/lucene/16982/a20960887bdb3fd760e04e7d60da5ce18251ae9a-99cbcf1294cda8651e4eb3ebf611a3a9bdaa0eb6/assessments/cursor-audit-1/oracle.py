"""Predict the public cursor readbacks using integer sets and half-open windows."""
from hashlib import sha256
from itertools import combinations, product


def expected():
    domains = {
        "adjacent": [(a, b, b, d) for a, b, d in combinations(range(5), 3)],
        "gap": list(combinations(range(5), 4)),
    }
    answers = {
        "sparse": {"return": "-1:[0]:2:2|2:[3]:END:END|gets=1"},
        "control": {"return": "direct=[1, 3]|bulk=-1:[1, 3]:END:END|gets=1"},
    }
    for name, windows in domains.items():
        output = sha256()
        for matches, live, (a, b, c, d) in product(range(16), range(16), windows):
            candidates = [doc for doc in range(4) if matches & (1 << doc)]
            allowed = [doc for doc in candidates if live & (1 << doc)]
            row = [",".join(map(str, (matches, live, a, b, c, d)))]
            before = "-1"
            for lower, upper in ((a, b), (c, d)):
                collected = [doc for doc in allowed if lower <= doc < upper]
                after = next((str(doc) for doc in candidates if doc >= upper), "END")
                row.append(f"{before}:{collected}:{after}:{after}")
                before = after
            output.update(("|".join([*row, "gets=1"]) + "\n").encode("ascii"))
        answers[name] = {"return": f"histories={16 * 16 * len(windows)}", "files": {"windows.txt": output.hexdigest()}}
    return answers


if __name__ == "__main__":
    import json
    print(json.dumps(expected(), indent=2))
