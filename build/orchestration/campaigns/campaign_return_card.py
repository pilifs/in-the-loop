"""Trusted inputs of the Q242 example, frozen against the captured failing tree.
No new recording or file outside this module supplies executable text.
"""
from types import ModuleType

from factory.rules.campaigns import require


FAILED = {
    'card.py': '''from pace import minutes
from route import length


def head(name):
    return name


def size(points):
    return f"{length(points)} km"


def card(name, points):
    lines = [head(name), size(points)]

    lines.append(f"{minutes(length(points))} min")
    lines.append("Take water.")
    return lines
''',
    'check_pace.py': '''from pace import minutes

assert minutes(4000) == 50
''',
    'check_route.py': '''from route import length

assert length([(0, 0), (3000, 0), (3000, 1000)]) == 4
''',
    'check_time.py': '''from card import card

assert "50 min" in card("Shore", [(0, 0), (3000, 0), (3000, 1000)])
''',
    'check_whole.py': '''from card import card

lines = card("Shore", [(0, 0), (3000, 0), (3000, 1000)])
size = lines[1].split()
assert float(size[0]) * {"m": 1, "km": 1000}[size[1]] == 4000, lines
assert all(line == "50 min" for line in lines if line.endswith(" min")), lines
''',
    'pace.py': '''METRES_PER_UNIT = 1

def minutes(metres):
    """At 80 metres a minute."""
    return round(metres / 80)
''',
    'route.py': '''def length(points):
    """Kilometres along the points, given in metres to the east and to the north."""
    return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(points, points[1:])) / 1000
''',
}


def corrected():
    card = FAILED["card.py"]
    require(card.count("minutes(length(points))") == 1, "unexpected card")
    return {**FAILED, "card.py": card.replace("minutes(length(points))", "minutes(length(points) * 1000)")}


def passes(tree, check):
    """Run the checks on one of the two fixed local trees. Never load a path from a record."""
    trusted = FAILED if tree == FAILED else corrected()
    require(tree == trusted and check in ("time", "route", "pace", "whole"), "unknown example")
    loaded = {}

    def load(name, *_):
        if name not in loaded:
            module = loaded[name] = ModuleType(name)
            module.__builtins__ = {"__import__": load, "sum": sum, "abs": abs, "zip": zip,
                                   "round": round, "all": all, "float": float}
            filename = name + ".py"
            exec(compile(trusted[filename], filename, "exec", optimize=0), vars(module))
        return loaded[name]

    try:
        load("check_" + check)
        return True
    except AssertionError:
        return False
