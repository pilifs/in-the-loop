"""The complete set of settings a Pairs message may ask an interactive client to change."""
import re

from factory.rules.pair_dispatch import require


def settings(client, values):
    require(client in ("claude", "codex", "agy"), "Unsupported settings client.")
    require(isinstance(values, dict) and values and values.keys() <= {"autocompact", "effort"},
            "Choose autocompact or effort.")
    result = {}
    if "autocompact" in values:
        require(client == "claude",
                f"{client} needs a relaunch to change autocompact. No settings were submitted.")
        window = values["autocompact"]
        if window != "auto":
            match = isinstance(window, str) and re.fullmatch(r"([1-9][0-9]{0,15})([kKmM]?)", window)
            require(match, "Use auto, a token count, or a size such as 500k or 1M.")
            size = int(match[1]) * {"": 1, "k": 1000, "m": 1000000}[match[2].lower()]
            if not match[2] and 100 <= size <= 1000:
                size *= 1000
            require(size >= 100000, "Use an autocompact window of at least 100k tokens.")
            require(size <= 999999999, "Use an autocompact window under 1B tokens.")
            window = str(size)
        result["autocompact"] = window
    if "effort" in values:
        levels = ("low", "medium", "high", "xhigh", "max")
        levels += {"claude": ("auto",), "codex": ("ultra",), "agy": ()}[client]
        require(values["effort"] in levels, f"Choose {client} effort from " + ", ".join(levels))
        result["effort"] = values["effort"]
    return result


def command(client, change):
    """Only an enumerated operation and its checked value can reach tmux."""
    if change is None:
        return "/compact"
    name, value = change
    value = settings(client, {name: value})[name]
    if client == "codex":
        return "/model --reasoning=" + value
    return "/" + name + " " + value
