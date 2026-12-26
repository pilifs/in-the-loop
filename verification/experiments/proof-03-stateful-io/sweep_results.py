"""What the counts from Sweep establish about a registered question or a single replay."""


def complete(found, expected):
    """A failed invocation or an incomplete sweep gives no behavioral answer."""
    if not isinstance(found, dict) or "problem" in found or found.get("answer") == "none":
        return False
    total, no, threw = found.get("points"), found.get("false"), found.get("threw")
    if any(type(n) is not int or n < 0 for n in (total, no, threw)) or total != expected or no + threw > total:
        return False
    # Sweep includes the exception class of each of the first five failures, hence always of a single replay.
    unavailable = (" -> throws java.lang.NoClassDefFoundError", " -> throws java.lang.NoSuchMethodError",
                   " -> throws java.lang.NoSuchFieldError", " -> throws java.lang.ExceptionInInitializerError")
    return not any(line.endswith(unavailable) for line in found.get("first", []))


def repeats(replay, opposite):
    """An inverted control needs the predicate to return true. A missing result cannot demonstrate that."""
    if not complete(replay, 1):
        return False
    broken = replay["false"] + replay["threw"]
    return broken == 0 if opposite else broken == 1
