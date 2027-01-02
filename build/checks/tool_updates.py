"""Read-only release proposals for tools with a pinned readiness operation."""
import re

from build.checks import toolchains as tools


def direction(current, target):
    """Compare stable three-part releases numerically. Never guess suffix ordering."""
    def release(version):
        if not isinstance(version, str) or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
            raise ValueError("expected a stable release such as 1.2.3")
        return tuple(map(int, version.split(".")))

    before, after = release(current), release(target)
    if after == before:
        return "unchanged"
    return "upgrade" if after > before else "rollback"


def artifact_url(name, version, url):
    if name == "nextest":
        return url or tools.nextest_url(version)
    # Only a published Linux GNU wheel for the requested release can supply this executable.
    if not url or not re.fullmatch(
            rf"https://files\.pythonhosted\.org/packages/[a-zA-Z0-9/]+/ruff-{re.escape(version)}-py3-none-"
            r"manylinux[0-9_]+_x86_64(?:\.manylinux[0-9_]+_x86_64)*\.whl", url):
        raise ValueError("pass --url with the matching PyPI manylinux x86-64 Ruff wheel")
    return url


def preview(root, name, *, version=None, sha256=None, url=None, rollback=None):
    """Derive the target from the current recipe. Only release inputs may change."""
    import readiness

    doc = tools.read(root)
    if name not in doc["tools"]:
        raise ValueError(f"unknown tool {name}")
    current = doc["tools"][name]
    if name not in tools.MANAGED:
        raise ValueError(f"{name} uses {current['installer']} outside Factory. Review its package and pin manually")
    old = current[tools.PLATFORM]
    recipe = tools.pinned_request(root, dict(tool=name, version=current["exact"], platform=tools.PLATFORM, **old))
    action = "upgrade" if rollback is None else "rollback"
    if rollback is not None:
        saved = tools.request(root, rollback)
        if saved.get("view") != recipe["view"] or saved["describes"].get("project") != recipe["describes"].get("project"):
            raise ValueError(f"previous request is for a different tool than {name}")
        inputs = saved.get("pinned")
        if not isinstance(inputs, list) or len(inputs) != 1:
            raise ValueError("expected one pinned release in the previous request")
        version = saved["describes"].get("version")
        url, sha256 = inputs[0].get("url"), inputs[0].get("sha256")
    if direction(current["exact"], version) != action:
        raise ValueError("expected a newer release" if action == "upgrade" else "expected an earlier release")
    if not tools.compatible(current, version):
        raise ValueError("release outside the current compatibility range")
    if not isinstance(sha256, str) or not re.fullmatch("[0-9a-f]{64}", sha256):
        raise ValueError("expected a lowercase SHA-256 digest")
    if sha256 == old["sha256"]:
        raise ValueError("a different release needs its own artifact digest")
    url = artifact_url(name, version, url)
    operation = dict(recipe, describes=dict(recipe["describes"], version=version),
                     pinned=[dict(recipe["pinned"][0], url=url, sha256=sha256)])
    key = readiness.key(operation)
    candidate = dict(current, exact=version)
    candidate[tools.PLATFORM] = dict(readiness=key, url=url, sha256=sha256)
    tools.validate_pin(name, candidate)
    if rollback is not None and key != rollback:
        raise ValueError("previous request does not match this tool, platform and readiness recipe")
    path = tools.request_file(root, key)
    reuse = path.exists()
    if reuse:
        operation = tools.request(root, key)
    elif rollback is not None:
        raise ValueError("previous readiness request no longer available")
    return dict(schema="factory-tool-change/v1", action=action, tool=name, platform=tools.PLATFORM,
                groups=[g for g, names in doc["groups"].items() if name in names],
                current=current, proposed=candidate, operation=operation, request="reuse" if reuse else "submit",
                requestPath=str(path.relative_to(root.resolve())), previousPath=str(tools.relative_path(name, current)),
                proposedPath=str(tools.relative_path(name, candidate)))
