"""Qualify an ordered deployment against a non-initializing JVM lookup and the native resolver."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import unquote, urlsplit

from targets import class_binding, entry_discovery, runtime_jar, runtime_jdk, upgrade_replay
from targets.change_inventory import digest


def request(entry):
    if "#" not in entry:
        return {"class": entry}
    owner, name, descriptor = runtime_jar.parse_target(entry)
    if not descriptor:
        raise ValueError(f"an exact descriptor is required for {entry}")
    return {"class": owner, "method": name, "descriptor": descriptor}


def observe(jdk, compiled, files, queries):
    cp = os.pathsep.join(map(str, [compiled, *files]))
    lines = ["\t".join(q.get(k, "") for k in ("class", "method", "descriptor")) for q in queries]
    env = {"PATH": str(jdk / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8", "TZ": "UTC"}
    result = subprocess.run([jdk / "bin/java", "-Xmx128m", "-XX:-UsePerfData", "-cp", cp,
                             "UpgradeClassLookup", "--entries"], cwd=compiled, env=env, text=True,
                            input="\n".join(lines) + "\n", capture_output=True, check=True, timeout=60)
    observations = []
    for line in result.stdout.splitlines():
        if not line.startswith("ENTRY\t"):
            continue
        _, owner, name, desc, status, origin, member, sha, defining, implementation, kind, initiating = line.split("\t")
        observations.append({"owner": owner, "method": name, "descriptor": desc, "status": status,
                             "codeSource": origin, "physicalEntry": member, "sha256": sha,
                             "definingLoader": defining, "declaringClass": implementation, "invocation": kind,
                             "initiatingLoader": initiating})
    if [(o["owner"], o["method"], o["descriptor"]) for o in observations] != [
            (q["class"], q.get("method", ""), q.get("descriptor", "")) for q in queries]:
        raise ValueError("the original JVM did not answer every requested selector in order")
    return observations


def qualify(checker, graphs, entries, *, measurements=None, resolve_inherited=True):
    """One JVM per named launch and one checker batch per JDK (separate observed MR bindings as needed)."""
    records, groups, inherited = {}, {}, {}
    if measurements is None:
        measurements = {}
    measurements.update(jvmProbes=0, checkerBatches=0)
    with tempfile.TemporaryDirectory(prefix="entry-bind-") as tmp:
        root = Path(tmp)
        for side, (files, launch, jdk) in graphs.items():
            selectors = sorted(set(entries[side]))
            records[side] = {}
            if not selectors:
                continue
            for entry in selectors:
                records[side][entry] = {
                    "schema": "java-entry-binding/v1", "revision": launch.get("commit"), "side": side,
                    "profile": launch["kind"], "graph": launch["key"], "entry": entry, "status": "open"}
            unresolved = launch.get("manifestClassPath", {}).get("unresolved", [])
            if unresolved:
                for record in records[side].values():
                    record["firstOpenDependency"] = unresolved[0]
                continue
            compiled = root / digest(str(jdk))[:16]
            if not compiled.exists():
                compiled.mkdir()
                subprocess.run([jdk / "bin/javac", "-proc:none", "-d", compiled, upgrade_replay.LOOKUP],
                               cwd=compiled, check=True, capture_output=True, timeout=30)
            queries = [request(e) for e in selectors]
            measurements["jvmProbes"] += 1
            observations = observe(jdk, compiled, files, queries)
            for entry, seen in zip(selectors, observations, strict=True):
                records[side][entry]["jvm"] = seen
            groups.setdefault(jdk, {})[side] = {"classpath": list(map(str, files)), "classes": queries, "qualifyStock": True}
        for jdk, batch in groups.items():
            feature = int(runtime_jdk.identity(jdk)["feature"])
            env = {**os.environ, "JAVA_HOME": str(jdk), "JVMCONTRACT_JAR_RELEASE": str(feature)}
            env.pop("JVMCONTRACT_CLASS_OBSERVATIONS", None)
            measurements["checkerBatches"] += 1
            answers, release = class_binding.ask(checker, env, root, batch)
            if release is not None and release != feature:
                raise ValueError("checker selected a different JDK release")
            for side, response in answers.items():
                files, launch, _ = graphs[side]
                pairs = list(records[side].items())
                # Folded multi-release manifests may require the observed class digest. Each side owns its own file.
                if any("refused" in b and b["refused"]["code"] == "ambiguous-manifest"
                       for b in response["bindings"]):
                    observed = {r["jvm"]["owner"]: r["jvm"]["sha256"] for _, r in pairs if r["jvm"]["status"] == "bound"}
                    pin = root / ("observations-" + digest(side)[:12] + ".json")
                    pin.write_text(json.dumps({"feature": feature, "classes": observed}))
                    measurements["checkerBatches"] += 1
                    retry, _ = class_binding.ask(checker, {**env, "JVMCONTRACT_CLASS_OBSERVATIONS": str(pin)},
                                                 root, {side: batch[side]})
                    response = retry[side]
                for (entry, record), selected in zip(pairs, response["bindings"], strict=True):
                    seen = record["jvm"]
                    record["checker"] = selected
                    record["stockClassPath"] = response.get("stockQualification", {"status": "unmeasured"})
                    if "method" in selected and selected["method"].get("access") is not None:
                        record["declarationFlags"] = entry_discovery.access(selected["method"]["access"])
                    owner = seen["owner"]
                    if seen["status"] != "bound":
                        problem = f"{side}: JVM public lookup of {entry}: {seen['status']}"
                    else:
                        source = Path(unquote(urlsplit(seen["codeSource"]).path))
                        problem = class_binding.disagreement(owner, selected, source, seen["sha256"])
                        if not problem and selected["entry"] != seen["physicalEntry"]:
                            problem = f"{side}: JVM selected {seen['physicalEntry']}, checker selected {selected['entry']}"
                        if not problem and seen["method"] and not selected["method"]["declared"]:
                            if resolve_inherited and seen["declaringClass"] not in ("-", owner):
                                declaration = seen["declaringClass"] + "#" + seen["method"] + seen["descriptor"]
                                inherited.setdefault(side, {})[entry] = declaration
                            problem = f"{side}: {entry} resolves to {seen['declaringClass']}; checker requires a declared method"
                        if not problem:
                            index = selected["index"]
                            if index >= len(files) or files[index] != source:
                                problem = f"{side}: observed code source is outside the ordered launch"
                            else:
                                record.update(status="bound", providerIndex=index, provider=str(files[index]),
                                              artifactSha256=launch["classpath"][index]["sha256"],
                                              physicalEntry=seen["physicalEntry"], classSha256=seen["sha256"])
                    if problem:
                        record["firstOpenDependency"] = problem
    if inherited:
        counts = {}
        declarations = qualify(checker, {s:graphs[s] for s in inherited},
                               {s:names.values() for s,names in inherited.items()},
                               measurements=counts, resolve_inherited=False)
        for k,v in counts.items():
            measurements[k] += v
        for side, symbolic in inherited.items():
            for entry, member in symbolic.items():
                record = records[side][entry]
                defining = declarations[side][member]
                if defining["status"] != "bound":
                    record["firstOpenDependency"] = {"resolvedEntry":member, "declaration":defining["firstOpenDependency"]}
                    continue
                symbolic_owner = {"jvm": record["jvm"], "checker": record["checker"]}
                record.update(defining, entry=entry, resolvedEntry=member, symbolicOwner=symbolic_owner)
                record.pop("firstOpenDependency", None)
    return records


def qualify_interfaces(checker, graphs, records, via_by_entry, views):
    """A package-private receiver can be invoked through an accessible interface. Keep both bindings."""
    needed = {s:{via for entry,via in via_by_entry.items() if
                 records.get(s,{}).get(entry,{}).get("jvm",{}).get("status") == "java.lang.IllegalAccessException"}
              for s in views}
    if not any(needed.values()):
        return {}
    counts = {}
    interfaces = qualify(checker,{s:graphs[s] for s in views},needed,measurements=counts)
    for side,view in views.items():
        for entry, via in via_by_entry.items():
            iface = interfaces[side].get(via)
            item = records[side].get(entry)
            if not iface or iface["status"] != "bound" or not item or item["status"] == "bound":
                continue
            owner, name, desc = runtime_jar.parse_target(entry)
            member = (runtime_jar.internal(owner),name,desc)
            if member[0] not in view.winners or via not in entry_discovery.interface_routes(view,member):
                continue
            jvm, selected = item.get("jvm",{}),item.get("checker",{})
            if jvm.get("status")!="java.lang.IllegalAccessException" or not selected.get("method",{}).get("declared"):
                continue
            provider = Path(unquote(urlsplit(jvm["codeSource"]).path))
            if (selected.get("entry") != jvm.get("physicalEntry") or
                class_binding.disagreement(owner,selected,provider,jvm.get("sha256")) or
                provider != graphs[side][0][selected["index"]]):
                continue
            item.update(status="bound",invocationVia=iface,provider=str(provider),providerIndex=selected["index"],
                        artifactSha256=graphs[side][1]["classpath"][selected["index"]]["sha256"],
                        physicalEntry=jvm["physicalEntry"],classSha256=jvm["sha256"])
            item.pop("firstOpenDependency",None)
    return counts
