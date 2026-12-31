"""Factory's direct external tool checks. The engine's provider selection stays passive."""
import operator
import re

import toolchains


COMPARISONS = {"==": operator.eq, ">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}


def matches(bound, version):
    """Evaluate the catalog's conjunction of numeric bounds. Suffix ordering is unspecified."""
    if not bound:
        return True
    if not version or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version):
        return None

    def numeric(value):
        parts = list(map(int, value.split(".")))
        while parts and not parts[-1]:
            parts.pop()
        return parts

    actual = numeric(version)
    for clause in bound.split(","):
        symbol, number = re.fullmatch(r"(==|>=|<=|>|<)([0-9.]+)", clause).groups()
        if not COMPARISONS[symbol](actual, numeric(number)):
            return False
    return True


def assess(bound, pin, observation):
    """Keep a plugin's compatibility result separate from the repository baseline."""
    if pin is None:
        return dict(state="unpinned", pinMatches=None, localMatches=None)
    target = matches(bound, pin.get("exact"))
    local = None
    state = "pin-only"
    if observation is not None:
        state = observation["state"]
        if state not in ("missing", "unavailable"):
            local = matches(bound, observation.get("version"))
            if local is False:
                state = "incompatible"
            elif local is None:
                state = "unknown-version"
    if target is not True:
        state = "pin-conflict" if target is False else "unknown-pin-version"
    return dict(state=state, pinMatches=target, localMatches=local)


def selections(catalog, provider, interface, project, operation):
    if not catalog.source or not catalog.usable:
        raise ValueError("\n".join(catalog.problems) or "no .itl/plugins.toml catalog")
    if provider is not None or interface is not None:
        choice = catalog.resolve(provider, interface=interface, project=project)
        # A declaration may cover another interface of this provider, but never an unknown operation.
        known = {op for key in choice["provides"] if catalog.interfaces.get(key)
                 for op in catalog.interfaces[key].operations}
        for item in choice["external"]:
            for op in item["for"]:
                if op not in known:
                    raise ValueError(f"{choice['id']} declares {item['name']} for unknown operation {op}")
        if operation is not None and operation not in choice["operations"]:
            raise ValueError(f"{choice['interface']} has no operation {operation}")
        return [(choice["id"], choice["interface"], choice["selected_by"])]
    if project is not None or operation is not None:
        raise ValueError("name a provider or --interface to select a project or operation")
    problems = catalog.check()["problems"]
    if problems:
        raise ValueError("\n".join(problems))
    if not catalog.providers:
        raise ValueError("no providers in .itl/plugins.toml")
    return [(name, key, "inventory") for name, item in sorted(catalog.providers.items()) for key in item.provides]


def check(root, provider=None, *, interface=None, project=None, operation=None, pins_only=False):
    """Use catalog declarations as data. Only known toolchain probes can inspect this machine."""
    from engine.python import itl_plugins

    catalog = itl_plugins.load(root)
    selected = selections(catalog, provider, interface, project, operation)
    doc, source = toolchains.snapshot(root)
    tools, rows = {}, []
    ok = True
    for name, key, how in selected:
        component = catalog.providers[name]
        contract = catalog.interfaces[key]
        operations = [operation] if operation else list(contract.operations)
        requirements = []
        for item in component.external:
            applies = [op for op in operations if op in item["for"]]
            if not applies:
                continue
            tool = item["name"]
            pin = doc["tools"].get(tool)
            if pin and tool not in tools:
                observation = None
                if not pins_only:
                    row = toolchains.probe(tool, pin)
                    observation = {k: v for k, v in row.items() if k not in ("tool", "requirement")}
                tools[tool] = dict(pin=pin, observation=observation)
            observed = tools[tool]["observation"] if pin else None
            result = assess(item.get("version"), pin, observed)
            if result["state"] not in ("ok", "pin-only") and item["on_missing"] == "unavailable":
                ok = False
            requirements.append({**item, "for": applies, **result})
        rows.append(dict(id=name, version=component.version, manifest=component.source, interface=key,
                         contract=contract.source, selectedBy=how, operations=operations, external=requirements))
    return dict(schema="factory-plugin-tools/v1", pinsOnly=pins_only, project=project, catalog=catalog.source,
                toolchains=source, providers=rows, tools=tools, ok=ok)
