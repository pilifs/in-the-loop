"""The plugins that one repository exposes, read as data.

A root catalog, `.itl/plugins.toml`, lists every provider that may be used here. Each provider describes itself in a
component manifest and each interface in a contract. This module reads those three kinds of file and answers which
provider is selected, with which settings and why. Reading imports, starts, probes and downloads nothing, so whether a
dependency is installed stays unknown, and whether an operation is allowed stays with the host. An application that
calls a provider brings its own map from ID to code. No text of the checkout ever names code to import.

    from itl_plugins import load
    catalog = load(root)
    catalog.resolve("harness.codex", interface="harness-plan/v1")     # an exact ID, or PluginError
    catalog.explain(interface="loop-review/v1", project="java")       # a binding, with any problems in the answer
    chosen = catalog.attach({"docs.words": Implementation(load_words)}, interface="word-review/v1", project="docs")
    chosen.operations["count"](draft, limit=chosen.settings["limit"])
    replay(root, saved_report, implementations)                       # the same choice, whatever the catalog says now

Standard library only, Python 3.11 or newer.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Callable

CATALOG = ".itl/plugins.toml"
PROJECTS = ".itl/project.toml"
LIMIT = 1024 * 1024
LEVELS = ("repository", "project", "workflow", "invocation")  # over the contract's own defaults, later ones win
TYPES = {"integer": int, "boolean": bool, "string": str}
ON_MISSING = ("unavailable", "reduced")
EXPLANATION = "itl-plugin-explanation/v1"

NAME = re.compile(r"[a-z][a-z0-9-]*")
SETTING = re.compile(r"[a-z][a-z0-9_]*")
INTERFACE = re.compile(r"([a-z][a-z0-9-]*)/v[1-9][0-9]*")
PROVIDER = re.compile(r"[a-z][a-z0-9-]*(?:\.[a-z][a-z0-9-]*)+")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
BOUNDS = re.compile(r"(?:==|>=|<=|<|>)[0-9]+(?:\.[0-9]+)*(?:,(?:==|>=|<=|<|>)[0-9]+(?:\.[0-9]+)*)*")
SYMBOL = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")
EFFECT = re.compile(r"(?:read|write|run|network)-[a-z0-9-]+")


class PluginError(ValueError):
    """A declaration or a request that cannot be used. The text says where and what to do."""


class Cycle(PluginError):
    """Providers that need each other. Never excused by an optional dependency."""


def require(condition, message):
    if not condition:
        raise PluginError(message)


def read(root, name):
    """The bytes of a regular file below ROOT. Walks one folder at a time and follows no symlinks."""
    parts = name.split("/") if isinstance(name, str) else [""]
    require(not any(p in ("", ".", "..") or "\\" in p or "\0" in p for p in parts),
            f"{name!r} is not a relative path inside the repository")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        child = os.open(parts[-1], flags, dir_fd=fd)
        os.close(fd)
        fd = child
        require(stat.S_ISREG(os.fstat(fd).st_mode), f"{name} is not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(LIMIT + 1)
    finally:
        os.close(fd)
    require(len(raw) <= LIMIT, f"{name} is larger than {LIMIT} bytes")
    return raw


def parse(raw, name, schema):
    import tomllib
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as exc:  # a repeated table or key ends here too
        raise PluginError(f"{name} · {exc}") from None
    require(data.get("schema") == schema, f'{name} · expected schema = "{schema}"')
    return data


def document(root, name, schema):
    try:
        raw = read(root, name)
    except OSError as exc:
        reason = "symlinks are not followed" if exc.errno == errno.ELOOP else exc.strerror
        raise PluginError(f"{name} · {reason}") from None
    return dict(path=name, sha256=sha256(raw).hexdigest()), parse(raw, name, schema)


def table(value, where, allowed=None, required=()):
    require(isinstance(value, dict), f"{where} · expected a table")
    if allowed is not None:
        unknown = sorted(set(value) - set(allowed))
        require(not unknown, f"{where} · unknown key {', '.join(unknown)}")
    missing = [key for key in required if key not in value]
    require(not missing, f"{where} · missing {', '.join(missing)}")
    return value


def text(value, where, pattern=None, sample=""):
    require(isinstance(value, str) and value.strip() and value.isprintable(), f"{where} · expected text")
    require(pattern is None or pattern.fullmatch(value), f"{where} · {value!r} is not {sample}")
    return value


def texts(value, where, pattern=None, sample=""):
    require(isinstance(value, list), f"{where} · expected a list")
    for item in value:
        text(item, where, pattern, sample)
    require(len(set(value)) == len(value), f"{where} · repeats an entry")
    return tuple(value)


def interface_id(value, where):
    return text(value, where, INTERFACE, "an interface such as loop-review/v1")


def provider_id(value, where):
    return text(value, where, PROVIDER, "a provider ID such as harness.codex")


@dataclass(frozen=True)
class Contract:
    """What an interface asks of every provider, and the settings that may be changed."""
    id: str
    summary: str
    operations: tuple
    settings: dict
    source: dict
    host: bool = False

    @classmethod
    def read(cls, root, name, path, host):
        source, data = document(root, path, "itl-interface/v1")
        table(data, path, ("schema", "id", "summary", "operations", "settings"), ("id", "summary", "operations"))
        require(data["id"] == name, f"{path} · says {data['id']!r}, the catalog lists {name}")
        settings = table(data.get("settings", {}), f"{path} · settings")
        for key, rule in settings.items():
            where = f"{path} · settings.{key}"
            require(SETTING.fullmatch(key), f"{where} · expected a lowercase name")
            table(rule, where, ("type", "summary", "default", "minimum", "maximum", "choices", "levels"),
                  ("type", "summary"))
            text(rule["summary"], f"{where}.summary")
            require(isinstance(rule["type"], str) and rule["type"] in TYPES,
                    f"{where} · type is one of {', '.join(TYPES)}")
            for bound in ("minimum", "maximum"):
                require(bound not in rule or rule["type"] == "integer" and type(rule[bound]) is int,
                        f"{where} · {bound} is an integer for an integer setting")
            if "minimum" in rule and "maximum" in rule:
                require(rule["minimum"] <= rule["maximum"],
                        f"{where} · minimum {rule['minimum']} is above maximum {rule['maximum']}")
            if "choices" in rule:
                require(rule["type"] == "string", f"{where} · choices belong to a string setting")
                require(texts(rule["choices"], f"{where}.choices"), f"{where} · choices is empty")
            levels = texts(rule.get("levels", list(LEVELS)), f"{where}.levels")
            require(set(levels) <= set(LEVELS), f"{where} · levels are {', '.join(LEVELS)}")
            if "default" in rule:
                reason = cls.misfit(rule, rule["default"])
                require(reason is None, f"{where} · default {reason}")
        return cls(name, text(data["summary"], f"{path} · summary"),
                   texts(data["operations"], f"{path} · operations", NAME, "an operation name"), settings, source, host)

    @staticmethod
    def misfit(rule, value):
        # bool is an int to Python and would pass for one.
        if type(value) is not TYPES[rule["type"]]:
            return f"is not of type {rule['type']}"
        if "minimum" in rule and value < rule["minimum"]:
            return f"is below the minimum {rule['minimum']}"
        if "maximum" in rule and value > rule["maximum"]:
            return f"is above the maximum {rule['maximum']}"
        if "choices" in rule and value not in rule["choices"]:
            return f"is not one of {', '.join(rule['choices'])}"
        return None

    def refusal(self, name, value, level):
        """Why LEVEL may not give the setting NAME this VALUE, or None."""
        if name not in self.settings:
            return f"{self.id} has no setting {name}" + (
                f" · it has {', '.join(sorted(self.settings))}" if self.settings else "")
        rule = self.settings[name]
        if level not in rule.get("levels", LEVELS):
            return f"{name} cannot be set by the {level}"
        reason = self.misfit(rule, value)
        return reason and f"{name} {reason}"


@dataclass(frozen=True)
class Component:
    """What one provider says about itself. Entry points are names for a reader, never something to import here."""
    id: str
    version: str
    owner: str
    provides: tuple
    requires: tuple
    optional: tuple
    public: tuple
    effects: tuple
    limits: tuple
    external: tuple
    source: dict

    @classmethod
    def read(cls, root, name, path):
        source, data = document(root, path, "itl-component/v1")
        keys = ("id", "version", "owner", "provides", "public")
        table(data, path, ("schema", *keys, "requires", "optional", "effects", "limits", "external"), keys)
        require(data["id"] == name, f"{path} · says {data['id']!r}, the catalog lists {name}")
        interfaces = {key: texts(data.get(key, []), f"{path} · {key}", INTERFACE, "an interface such as loop-review/v1")
                      for key in ("provides", "requires")}
        optional = data.get("optional", [])
        require(isinstance(optional, list), f"{path} · expected [[optional]] tables")
        for item in optional:
            where = f"{path} · optional"
            table(item, where, ("interface", "for"), ("interface", "for"))
            interface_id(item["interface"], where)
            require(texts(item["for"], f"{where}.for"), f"{where} · name an operation in for")
        wanted = [*interfaces["requires"], *(item["interface"] for item in optional)]
        require(len(set(wanted)) == len(wanted), f"{path} · needs one interface twice")
        external = data.get("external", [])
        require(isinstance(external, list), f"{path} · expected [[external]] tables")
        for item in external:
            where = f"{path} · external"
            table(item, where, ("name", "version", "for", "optional", "on_missing"),
                  ("name", "for", "optional", "on_missing"))
            where += f" {text(item['name'], where)}"
            if "version" in item:
                text(item["version"], where, BOUNDS, "a version bound such as >=3.11")
            require(texts(item["for"], f"{where}.for"), f"{where} · name an operation in for")
            require(type(item["optional"]) is bool, f"{where} · optional is true or false")
            require(isinstance(item["on_missing"], str) and item["on_missing"] in ON_MISSING,
                    f"{where} · on_missing is one of {', '.join(ON_MISSING)}")
            require(item["optional"] or item["on_missing"] == "unavailable",
                    f"{where} · without a required dependency the operation is unavailable")
        return cls(name, text(data["version"], f"{path} · version", VERSION, "a version such as 1.0.0"),
                   text(data["owner"], f"{path} · owner"), interfaces["provides"], interfaces["requires"], tuple(optional),
                   texts(data["public"], f"{path} · public", SYMBOL, "a dotted entry point"),
                   texts(data.get("effects", []), f"{path} · effects", EFFECT,
                         "an effect starting with read-, write-, run- or network-"),
                   texts(data.get("limits", []), f"{path} · limits"), tuple(external), source)


@dataclass(frozen=True)
class Implementation:
    """How an application reaches one provider. LOAD returns its operations by name and runs only once it is selected.
    FILES are the paths in the repository that identify the code. The answer pins their bytes."""
    load: Callable[[], dict]
    files: tuple = ()


@dataclass(frozen=True)
class Selection:
    """A provider that was selected and loaded. Keep `report` to replay the same choice later."""
    report: dict
    operations: dict
    gaps: tuple = ()  # after a replay: what differs from the recorded files

    @property
    def settings(self):
        return {name: row["value"] for name, row in self.report["settings"].items()}


def _load(report, implementations):
    """The operations that the interface names, and no others."""
    chosen = report["id"]
    require(chosen in implementations, f"this application has no implementation of {chosen}"
            f" · it has {', '.join(sorted(implementations)) or 'none'}")
    given = implementations[chosen].load()
    missing = [name for name in report["operations"] if not callable(given.get(name))]
    require(not missing, f"the implementation of {chosen} lacks {', '.join(missing)}")
    return {name: given[name] for name in report["operations"]}


def _pins(root, files):
    require(not isinstance(files, str), "cannot identify the implementation · expected a sequence of file paths")
    rows = []
    for name in files:
        try:
            rows.append(dict(path=name, sha256=sha256(read(root, name)).hexdigest()))
        except OSError as exc:
            reason = "symlinks are not followed" if exc.errno == errno.ELOOP else exc.strerror
            raise PluginError(f"cannot identify the implementation · {name} · {reason}") from None
    return rows


def replay(root, report, implementations):
    """Repeat a recorded selection with its recorded settings. The catalog of today has no say and is not read.

    `gaps` names each recorded file whose bytes are different or gone. The caller decides if that still counts."""
    require(isinstance(report, dict) and report.get("schema") == EXPLANATION, f"expected a saved {EXPLANATION} answer")
    require(report.get("problems") == [], "a selection with problems was never used and cannot be replayed")
    code = report.get("code")
    require(code is None or isinstance(code, list), "the saved answer is incomplete")
    sources = [report.get("manifest"), report.get("contract"), *(code or ())]
    settings = report.get("settings")
    require(isinstance(report.get("id"), str) and isinstance(report.get("operations"), list)
            and all(isinstance(name, str) for name in report["operations"])
            and isinstance(settings, dict) and all(isinstance(row, dict) and "value" in row for row in settings.values())
            and all(isinstance(row, dict) and isinstance(row.get("path"), str) and isinstance(row.get("sha256"), str)
                    for row in sources), "the saved answer is incomplete")
    gaps = []
    for row in sources:
        try:
            if sha256(read(root, row["path"])).hexdigest() != row["sha256"]:
                gaps.append(f"{row['path']} has changed since this selection was recorded")
        except (OSError, PluginError):
            gaps.append(f"{row['path']} can no longer be read")
    if not report.get("code"):
        gaps.append("the recorded selection does not identify the implementation")
    return Selection(report, _load(report, implementations), tuple(gaps))


@dataclass
class Catalog:
    """One root catalog with what its manifests and contracts say. `problems` holds what could not be read."""
    root: Path
    source: dict | None = None
    usable: bool = True
    interfaces: dict = field(default_factory=dict)   # interface → Contract, or None if it could not be read
    providers: dict = field(default_factory=dict)    # provider → Component, or None if it could not be read
    manifests: dict = field(default_factory=dict)    # provider → the path that the catalog names
    bindings: dict = field(default_factory=dict)
    defaults: dict = field(default_factory=dict)
    projects: dict = field(default_factory=dict)
    workflows: dict = field(default_factory=dict)
    registered: tuple = ()                           # the projects that .itl/project.toml names
    problems: list = field(default_factory=list)
    broken: dict = field(default_factory=dict)       # interface or provider → why it could not be read

    # Selection

    def _bound(self, interface, project):
        """The provider bound to INTERFACE and by what. A project's own binding is never passed over."""
        if project is not None and interface in self.projects.get(project, {}).get("bindings", {}):
            return self.projects[project]["bindings"][interface], "project binding"
        if interface in self.bindings:
            return self.bindings[interface], "repository binding"
        return None, None

    def _contract(self, interface, needed_by=""):
        if interface not in self.interfaces:
            stem = interface.partition("/")[0] + "/"
            others = sorted(name for name in self.interfaces if name.startswith(stem))
            raise PluginError(f"{needed_by}{interface} is not declared in {CATALOG}"
                              + (f" · it declares {', '.join(others)}" if others else ""))
        if self.interfaces[interface] is None:
            raise PluginError(self.broken[interface])
        return self.interfaces[interface]

    def _component(self, name, where=""):
        require(name in self.manifests, f"{where}{name} is not listed under [providers] in {CATALOG}")
        if self.providers[name] is None:
            raise PluginError(self.broken[name])
        return self.providers[name]

    def _supplier(self, component, interface, project, trail):
        contract = self._contract(interface, f"{component.id} requires {interface} · ")
        if contract.host:
            return dict(interface=interface, supplied_by="host")
        chosen, how = self._bound(interface, project)
        require(chosen, f"{component.id} requires {interface}, which is not bound · bind a provider in {CATALOG}")
        if chosen in trail:
            raise Cycle("providers need each other · " + " → ".join([*trail[trail.index(chosen):], chosen]))
        other = self._component(chosen, f"{component.id} requires {interface} · ")
        require(interface in other.provides, f"{how} · {chosen} does not provide {interface}")
        return dict(interface=interface, supplied_by=chosen, version=other.version,
                    requires=self._requires(other, project, [*trail, chosen]))

    def _requires(self, component, project, trail):
        rows = [self._supplier(component, name, project, trail) for name in component.requires]
        for item in component.optional:
            row = dict(interface=item["interface"], supplied_by=None)
            try:
                row = self._supplier(component, item["interface"], project, trail)
            except Cycle:
                raise
            except PluginError as exc:
                row["missing"] = str(exc)
            rows.append(dict(row, optional=True, **{"for": list(item["for"])}))
        return rows

    # Settings

    def _layers(self, interface, project, workflow, invocation):
        yield "repository", f"{CATALOG} defaults", self.defaults.get(interface, {}).items()
        if project is not None:
            yield ("project", f"{CATALOG} projects.{project}",
                   self.projects.get(project, {}).get("defaults", {}).get(interface, {}).items())
        if workflow is not None:
            yield ("workflow", f"{CATALOG} workflows.{workflow}",
                   self.workflows[workflow].get("defaults", {}).get(interface, {}).items())
        yield "invocation", "this request", invocation

    def _settings(self, contract, project, workflow, invocation):
        rows = {name: dict(value=rule["default"], source="interface", where=contract.source["path"], replaced=[])
                for name, rule in contract.settings.items() if "default" in rule}
        rejected = []
        for level, where, values in self._layers(contract.id, project, workflow, invocation):
            seen = set()
            for name, value in values:
                reason = f"{name} is given twice" if name in seen else contract.refusal(name, value, level)
                seen.add(name)
                if reason:
                    shown = value if type(value) in TYPES.values() else str(value)  # a date or inf has no JSON form
                    rejected.append(dict(setting=name, value=shown, source=level, where=where, reason=reason))
                    continue
                before = rows.get(name)
                rows[name] = dict(value=value, source=level, where=where, replaced=[
                    *before["replaced"], dict(value=before["value"], source=before["source"])] if before else [])
        missing = sorted(set(contract.settings) - set(rows))
        return dict(sorted(rows.items())), rejected, missing

    # Answers

    def explain(self, provider=None, *, interface=None, project=None, workflow=None, settings=()):
        """The selected provider, its effective settings and where each came from. `problems` is empty if it can be used.

        SETTINGS are this request's own overrides, a mapping or pairs. They cannot change which provider is selected."""
        answers = dict(registered="unknown", capable="unknown", available="unknown", authorized="unknown")
        report = dict(schema=EXPLANATION, id=provider, interface=interface, project=project,
                      workflow=workflow, answers=answers, problems=[])
        try:
            self._explain(report, answers, provider, interface, project, workflow,
                          list(settings.items() if isinstance(settings, dict) else settings))
        except PluginError as exc:
            report["problems"].append(str(exc))
        return report

    def _explain(self, report, answers, provider, interface, project, workflow, invocation):
        require(self.usable, "; ".join(self.problems))
        report["catalog"] = self.source
        require(provider or interface, "name a provider or an interface")
        require(project is None or project in self.registered,
                f"no project {project} in {PROJECTS}" + (f" · it has {', '.join(self.registered)}" if self.registered else ""))
        require(workflow is None or workflow in self.workflows, f"no workflow {workflow} in {CATALOG}")
        how = "exact ID"
        if provider is None:
            self._contract(interface)
            provider, how = self._bound(interface, project)
            require(provider, f"{interface} is not bound" + (f" for {project}" if project else "")
                    + f" · add a binding to {CATALOG} or name a provider")
            report["id"] = provider
        report["selected_by"] = how
        answers["registered"] = "yes" if provider in self.manifests else "no"
        component = self._component(provider, "" if how == "exact ID" else f"{how} · ")
        report.update(version=component.version, owner=component.owner, manifest=component.source,
                      provides=list(component.provides))
        if interface is None:
            require(len(component.provides) == 1, f"{provider} provides {', '.join(component.provides) or 'nothing'}"
                    " · choose one with an interface")
            interface = report["interface"] = component.provides[0]
        answers["capable"] = "yes" if interface in component.provides else "no"
        contract = self._contract(interface)
        require(not contract.host, f"{interface} is supplied by the host · no provider can be selected for it")
        require(interface in component.provides, f"{provider} does not provide {interface}"
                f" · it provides {', '.join(component.provides) or 'nothing'}")
        report.update(contract=contract.source, operations=list(contract.operations), public=list(component.public),
                      effects=list(component.effects), limits=list(component.limits),
                      external=[dict(name=item["name"], version=item.get("version"), optional=item["optional"],
                                     on_missing=item["on_missing"], found="unknown", **{"for": item["for"]})
                                for item in component.external])
        rows, rejected, missing = self._settings(contract, project, workflow, invocation)
        report.update(settings=rows, rejected=rejected, missing_settings=missing)
        report["problems"] += [f"{row['where']} · {row['reason']}" for row in rejected]
        report["problems"] += [f"{interface} needs a value for {name}" for name in missing]
        report["requires"] = self._requires(component, project, [provider])

    def resolve(self, provider=None, **request):
        """The same answer as `explain`, for a caller that goes on only if there is no problem."""
        report = self.explain(provider, **request)
        require(not report["problems"], "\n".join(report["problems"]))
        return report

    def attach(self, implementations, provider=None, **request):
        """Select a provider and load it from the application's own map of ID to Implementation.

        The answer in `report` also pins the implementation's files. Permission to call it is the application's matter."""
        report = self.resolve(provider, **request)
        chosen = implementations.get(report["id"])
        code = _pins(self.root, chosen.files) if chosen else []
        operations = _load(report, implementations)
        return Selection(dict(report, code=code), operations)

    def listing(self):
        return dict(schema="itl-plugin-list/v1", catalog=self.source, providers=[
            dict(id=name, manifest=self.manifests[name], status="broken") if item is None else
            dict(id=name, manifest=self.manifests[name], status="ok", version=item.version, owner=item.owner,
                 provides=list(item.provides)) for name, item in sorted(self.providers.items())],
            interfaces=sorted(self.interfaces), bindings=[
                *(dict(interface=key, project=None, provider=value) for key, value in sorted(self.bindings.items())),
                *(dict(interface=key, project=name, provider=value) for name, config in sorted(self.projects.items())
                  for key, value in sorted(config.get("bindings", {}).items()))],
            problems=list(self.problems))

    def check(self):
        """Resolve every binding, every provider that is only used by name and every declared override."""
        problems, checked = list(self.problems), 0
        requests = [(None, key, None) for key in sorted(self.bindings)]
        requests += [(None, key, name) for name, config in sorted(self.projects.items())
                     for key in sorted(config.get("bindings", {}))]
        bound = {(self._bound(key, project)[0], key) for _, key, project in requests}
        requests += [(name, key, None) for name, item in sorted(self.providers.items()) if item
                     for key in item.provides if (name, key) not in bound]
        for provider, interface, project in requests:
            checked += 1
            report = self.explain(provider, interface=interface, project=project)
            label = " · ".join(filter(None, [provider or interface, project]))
            problems += [p if p in problems else f"{label} · {p}" for p in report["problems"]]
        tables = [("repository", "defaults", self.defaults)]
        for level, configs in (("project", self.projects), ("workflow", self.workflows)):
            tables += [(level, f"{level}s.{name}.defaults", config.get("defaults", {}))
                       for name, config in sorted(configs.items())]
        for level, where, defaults in tables:
            for interface, values in sorted(defaults.items()):
                try:
                    contract = self._contract(interface)
                except PluginError as exc:
                    problems.append(str(exc) if str(exc) in problems else f"{where} · {exc}")
                    continue
                problems += [f"{where} · {reason}" for name, value in values.items()
                             if (reason := contract.refusal(name, value, level))]
        return dict(schema="itl-plugin-check/v1", catalog=self.source, providers=len(self.manifests), selections=checked,
                    problems=list(dict.fromkeys(problems)))


def load(root):
    """Read the catalog at ROOT and what it lists. A repository without one exposes no plugins."""
    catalog = Catalog(Path(root))
    try:
        raw = read(root, CATALOG)
    except FileNotFoundError:
        return catalog
    except (OSError, PluginError) as exc:
        catalog.usable = False
        catalog.problems.append(f"{CATALOG} · {getattr(exc, 'strerror', None) or exc}")
        return catalog
    catalog.source = dict(path=CATALOG, sha256=sha256(raw).hexdigest())
    try:
        _fill(catalog, parse(raw, CATALOG, "itl-plugins/v1"))
    except PluginError as exc:
        catalog.usable = False
        catalog.problems.append(str(exc))
    return catalog


def _bindings(value, where):
    for key, name in table(value, where).items():
        interface_id(key, where)
        provider_id(name, f'{where}."{key}"')
    return value


def _defaults(value, where):
    for key, values in table(value, where).items():
        interface_id(key, where)
        table(values, f'{where}."{key}"')
    return value


def _fill(catalog, data):
    """Check the catalog's own shape first. What a listed file gets wrong stays with that file."""
    table(data, CATALOG, ("schema", "interfaces", "providers", "bindings", "defaults", "projects", "workflows"))
    interfaces = table(data.get("interfaces", {}), f"{CATALOG} · interfaces")
    for name, entry in interfaces.items():
        where = f'{CATALOG} · interfaces."{interface_id(name, CATALOG)}"'
        table(entry, where, ("contract", "host"), ("contract",))
        require(type(entry.get("host", False)) is bool, f"{where} · host is true or false")
    providers = table(data.get("providers", {}), f"{CATALOG} · providers")
    for name, entry in providers.items():
        table(entry, f'{CATALOG} · providers."{provider_id(name, CATALOG)}"', ("manifest",), ("manifest",))
    catalog.bindings = _bindings(data.get("bindings", {}), f"{CATALOG} · bindings")
    catalog.defaults = _defaults(data.get("defaults", {}), f"{CATALOG} · defaults")
    for kind, allowed in (("projects", ("bindings", "defaults")), ("workflows", ("defaults",))):
        configs = table(data.get(kind, {}), f"{CATALOG} · {kind}")
        for name, config in configs.items():
            where = f"{CATALOG} · {kind}.{text(name, f'{CATALOG} · {kind}', NAME, 'a lowercase name')}"
            table(config, where, allowed)
            _bindings(config.get("bindings", {}), f"{where}.bindings")
            _defaults(config.get("defaults", {}), f"{where}.defaults")
        setattr(catalog, kind, configs)

    def attempt(store, name, reader, *rest):
        try:
            store[name] = reader(catalog.root, name, *rest)
        except PluginError as exc:
            store[name], catalog.broken[name] = None, str(exc)
            catalog.problems.append(str(exc))

    for name, entry in interfaces.items():
        attempt(catalog.interfaces, name, Contract.read, entry["contract"], entry.get("host", False))
    for name, entry in providers.items():
        catalog.manifests[name] = entry["manifest"]
        attempt(catalog.providers, name, Component.read, entry["manifest"])
    for component in filter(None, catalog.providers.values()):
        _agrees(catalog, component)
    try:
        listed = parse(read(catalog.root, PROJECTS), PROJECTS, "itl-project/v1").get("projects", {})
        catalog.registered = tuple(table(listed, f"{PROJECTS} · projects"))
    except FileNotFoundError:
        pass
    except (OSError, PluginError) as exc:
        catalog.problems.append(f"{PROJECTS} · {exc.strerror}" if isinstance(exc, OSError) else str(exc))
    for name in catalog.projects:
        if name not in catalog.registered:
            catalog.problems.append(f"{CATALOG} · projects.{name} is not a project in {PROJECTS}")


def _agrees(catalog, component):
    """Compare a manifest with the contracts it names. Its operations exist only there."""
    operations, path = set(), component.source["path"]
    unread = False
    for name in component.provides:
        if name not in catalog.interfaces:
            catalog.problems.append(f"{path} · provides {name}, which {CATALOG} does not declare")
            unread = True
        elif contract := catalog.interfaces[name]:
            operations |= set(contract.operations)
        else:
            unread = True
    if unread:
        return
    for item in (*component.external, *component.optional):
        for operation in item["for"]:
            if operation not in operations:
                catalog.problems.append(f"{path} · {item.get('name') or item['interface']} is for {operation}, "
                                        "which no provided interface has")


# Command line

def parser():
    top = argparse.ArgumentParser(prog="itl plugins", description="Read which plugins this repository exposes. "
                                  "No provider is imported or started, and listing one grants no permission to run it.")
    commands = top.add_subparsers(dest="command", required=True)
    for name, about in (("list", "Show the listed providers and what is bound to them"),
                        ("check", "Validate the catalog, every manifest, contract, binding and override")):
        commands.add_parser(name, help=about, description=about).add_argument("--json", action="store_true")
    about = "Show which provider is selected, its effective settings and where each value came from"
    explain = commands.add_parser("explain", help=about, description=about)
    explain.add_argument("id", nargs="?", metavar="ID", help="an exact provider ID, or leave it out and use a binding")
    explain.add_argument("--interface", metavar="NAME/vN", help="needed without an ID, or if it provides several")
    explain.add_argument("--project", help="use this project's binding and defaults")
    explain.add_argument("--workflow", help="use the defaults of this named workflow")
    explain.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="try a setting for one request")
    explain.add_argument("--json", action="store_true")
    return top


def assignment(raw):
    """NAME=VALUE from a command line. A whole number, true and false are what they look like, the rest is text."""
    name, equals, value = raw.partition("=")
    require(equals and name, f"--set {raw} · expected NAME=VALUE")
    if value in ("true", "false"):
        return name, value == "true"
    return name, int(value) if re.fullmatch(r"-?[0-9]{1,18}", value) else value


def show_requires(rows, depth=1):
    for row in rows:
        suffix = " · optional" if row.get("optional") else ""
        suffix += f" · {row['missing']}" if "missing" in row else ""
        yield "  " * depth + f"{row['interface']} from {row['supplied_by'] or 'nothing'}{suffix}"
        yield from show_requires(row.get("requires", []), depth + 1)


def show(report):
    """Lines for a person. The JSON answer has the digests and the full history of each value."""
    if report["schema"] == "itl-plugin-list/v1":
        if report["catalog"] is None and not report["problems"]:
            yield f"No plugins are exposed here. There is no {CATALOG}."
        for row in report["providers"]:
            yield (f"{row['id']}  {row['version']}  {', '.join(row['provides'])}" if row["status"] == "ok"
                   else f"{row['id']}  could not be read")
        for row in report["bindings"]:
            yield f"{row['interface']} for {row['project'] or 'the repository'} is {row['provider']}"
    elif report["schema"] == "itl-plugin-check/v1":
        yield f"Providers {report['providers']} · selections resolved {report['selections']} · problems {len(report['problems'])}"
    else:
        yield f"{report['id'] or report['interface']}" + (f"  {report['version']}" if "version" in report else "")
        if "operations" in report:
            yield f"Interface   {report['interface']} · {', '.join(report['operations']) or 'no operations'}"
        if "selected_by" in report:
            yield f"Selected    by {report['selected_by']}"
        if "manifest" in report:
            yield f"Manifest    {report['manifest']['path']}"
        for name, row in report.get("settings", {}).items():
            over = "".join(f", over {old['value']} from {old['source']}" for old in reversed(row["replaced"]))
            yield f"Setting     {name} = {row['value']} from {row['source']}{over}"
        if report.get("requires"):
            yield "Requires"
            yield from show_requires(report["requires"])
        for item in report.get("external", []):
            yield (f"External    {item['name']} {item['version'] or 'any version'} for {', '.join(item['for'])}"
                   f" · {'optional' if item['optional'] else 'required'} · not checked")
        for effect in report.get("effects", []):
            yield f"Effect      {effect}"
        for limit in report.get("limits", []):
            yield f"Limit       {limit}"
        yield "Answers     " + " · ".join(f"{key} {value}" for key, value in report["answers"].items())
    yield from (f"Problem     {problem}" for problem in report["problems"])


def run(root, argv):
    args = parser().parse_args(argv)
    catalog = load(root)
    if args.command == "list":
        report = catalog.listing()
    elif args.command == "check":
        report = catalog.check()
    else:
        report = catalog.explain(args.id, interface=args.interface, project=args.project, workflow=args.workflow,
                                 settings=[assignment(raw) for raw in args.set])
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        for line in show(report):  # a declaration's text never reaches the terminal as control characters
            print("".join(c if c.isprintable() else "?" for c in line))
    return int(bool(report["problems"]))


def main(root, journal, modules, argv, *, binary=None):
    """The entry point that the installed `itl` calls. It hands over the checkout's root, and `plugins` as argv[0]."""
    try:
        return run(root, argv[1:])
    except (OSError, ValueError) as exc:
        print("itl:", exc, file=sys.stderr)
        return 2
