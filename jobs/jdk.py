"""Release identity shared by the pin, task planner, build and project gates."""
import re


def normalize_jdk_release(version):
    version = str(version or "").strip().removesuffix("-LTS")
    old = re.fullmatch(r"(?:1\.8\.0_|8u)(\d+)(?:-b(\d+))?", version)
    if old:
        return "1.8.0_" + old[1] + ("-b" + old[2].zfill(2) if old[2] else "")
    return version


def parse_jdk_release(version):
    first = re.match(r"(?:1\.)?(\d+)(?:[.+_-]|$)", normalize_jdk_release(version))
    return int(first[1]) if first else None


def matches_release(actual, wanted, match="exact"):
    actual, wanted = normalize_jdk_release(actual), normalize_jdk_release(wanted)
    if not actual or not wanted:
        return False
    if match == "compatible":
        return str(parse_jdk_release(actual)) == wanted
    if re.fullmatch(r"1\.8\.0_\d+", wanted):
        return actual.split("-b")[0] == wanted
    return actual == wanted
