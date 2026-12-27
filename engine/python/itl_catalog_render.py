"""Human-readable question reports and follow-up commands. No inventory or private file reads."""
from itertools import islice
import json
import os
from pathlib import Path
import shlex
import sys

from itl_inference import encode, upstream_path
from itl_questions import case_records, route_detail
from itl_support import agreement_evidence, impact_summary, threshold_bounds


def replay_options(name, *, received, pinned, inventory, named=False):
    """Keep follow-up commands on the original evidence without printing private paths."""
    if received:
        return "--file ANSWER --pin SHA256 --inventory FILE"
    return (("--answer " if named else "") + name + (" --pin SHA256" if pinned else "")
            + (" --inventory FILE" if inventory else ""))


def answer_target(args):
    return replay_options(args.name, received=args.file, pinned=args.pin, inventory=args.inventory, named=True)


def saved_target(answer, *, named=False):
    return replay_options(answer["name"], received=answer["received"], pinned=answer["verified"]["pinned"],
                          inventory=answer["supplied_inventory"], named=named)


def lookup_hint(args, key="ID"):
    return "itl questions where " + shlex.quote(key) + " " + answer_target(args)


def describe(row):
    if not row:
        return "outside roster"
    label = row["state"]
    if "value" in row:
        label += " " + str(row["value"])
    if row.get("reason"):
        label += " · " + row["reason"]
    gaps = [f"{k} {v}" for k, v in row.get("gaps", {}).items() if row.get("reason") != f"{k} · {v}"]
    if gaps:
        label += " · " + ", ".join(gaps)
    return label


def show_impact(baseline, focus, *, saved=False):
    impact = baseline["impact"]
    summary = baseline["summary"] if saved else impact_summary(impact, include_leaders=not focus)
    trials = impact["trials"]
    restricted = bool(baseline["view"]["without"])
    print("Further single hypothetical withdrawals" if restricted else "Single hypothetical withdrawals",
          len(trials), "· case and record pairs", impact["memberships"])
    print("Records costing at least one answer", summary["with_loss"], "· producing at least one gain", summary["with_gain"])
    print("Across those pairs", impact["counts"])
    for change, top in (baseline if saved else summary).get("leaders", {}).items():
        ids = top["records"]
        if ids:
            label = "Most losses" if change == "lost" else "Most gains"
            ties = f" · {len(ids)} records tied" if len(ids) > 1 else ""
            print(label, "from one record", str(top["maximum"]) + ties,
                  "·", json.dumps(ids[:8], ensure_ascii=False) + (" …" if len(ids) > 8 else ""))
            if saved:
                print("  Inspect with itl questions impact", saved_target(baseline["answer"]),
                      "--id=" + shlex.quote(ids[0]))
    examples = {}
    for trial in trials:
        for case in trial["cases"]:
            if focus and case["case"] != focus:
                continue
            # Show one example per transition, or the first five trials of a chosen case.
            key = trial["without"] if focus else case["change"]
            examples.setdefault(key, (trial["without"], case))
            if len(examples) == 5:
                break
        if len(examples) == 5:
            break
    for item, case in examples.values():
        print("  Without", item, "·", case["case"], "·", case["change"], "·", describe(case))
        print("   ", baseline["citations"][item]["source"])
    if summary["with_gain"]:
        print("A gain can mean a conflict was hidden.")
    if saved:
        print("Add --id ID to see a single record and its cases. Use --json for every trial.")
        print("Use --by-origin to test whole sources or --case ID to focus on one case.")
        if not restricted and "breakdown" not in baseline:
            print("Group single withdrawals by case with --group-by FIELD or by citation label with --by-link RELATION.")
        print("With two saved answers use itl questions compare LEFT RIGHT --withdraw-each or --id ID.")
    else:
        print("Save with --save NAME, then inspect one trial with itl questions impact NAME --id ID.")
        print("To compare two questions, save each with --save NAME, then run itl questions compare LEFT RIGHT.")


def show_impact_groups(table, focused):
    fields = table["fields"].copy()
    if table["by_link"]:
        fields.append(table["by_link"] + " labels")
    print("Single withdrawals by", ", ".join(fields), "· one pair per case and usable record")
    if table["by_link"]:
        print("Labels follow direct link order · [] means no matching link. A record can have different roles across cases.")
    if table["gaps"]:
        print("Missing group values appear as null · cases", len(table["gaps"]))
    if table["untested"]:
        print("Cases without a usable record to test", len(table["untested"]))
    for group in table["groups"][:20]:
        counts = group["counts"]
        changes = ("lost", "retained", "gained", "unsupported", "revised")
        totals = [f"{change} {counts.get(change, 0)}" for change in changes if change == "lost" or change in counts]
        print(" ", group_label(fields, group["key"]), "· records", group["records"], "· pairs", sum(counts.values()),
              "·", " · ".join(totals))
        if "lost_threshold" in group and counts.get("lost"):
            lost = group["lost_threshold"]
            print("    Lost answers that met the minimum", lost["met"], "· below it", lost["below"])
        if focused:
            for change, pairs in group["pairs"].items():
                print("   ", change, "·", ", ".join(item for _, item in pairs))
        else:
            for change in ("lost", "gained"):
                if change in counts:
                    key, item = group["pairs"][change][0]
                    print("   ", change, "·", key, "· try --id=" + shlex.quote(item), "without grouping")
    if len(table["groups"]) > 20:
        print("Showing 20 groups · see --json for every pair in breakdown.groups")


def show_origin_impact(report):
    table = report["origin_impact"]
    summary, trials = table["summary"], table["trials"]
    print("Hypothetical loss of one whole origin at a time · origins", len(trials),
          "· case and origin pairs", summary["memberships"])
    if summary["unidentified"]:
        print("Usable records without a named origin stay visible ·", summary["unidentified"])
    if not trials:
        print("No remaining named origins in these requirements. Omit --by-origin to test individual records.")
        if not report.get("withheld_count") and not report.get("view", {}).get("without"):
            print("Looking for roles? Check case links with itl questions fields",
                  saved_target(report["answer"], named=True))
            print("Try --by-link RELATION instead of --by-origin to group single withdrawals by those labels.")
        return
    if "case" in report:
        for trial in trials:
            hit, = trial["cases"]
            print("  Without origin", trial["origin"], "·", hit["change"], "·", describe(hit["after"]))
            print("    Withheld in this case ·", ", ".join(hit["withdrawn"]))
            if "alone" in hit:
                print("    Same change alone ·", ", ".join(hit["alone"]) or "none")
    else:
        def rank(trial):
            return -trial["counts"].get("lost", 0), -trial["counts"].get("gained", 0)

        print("  Lost  Gained  Only together (lost / gained)  Records  Origin")
        for t in sorted(trials, key=rank)[:20]:
            counts, together = t["counts"], t["only_together"]
            print(f'  {counts.get("lost", 0):4}  {counts.get("gained", 0):6}'
                  f'  {together.get("lost", 0):19} / {together.get("gained", 0):6}  {t["records"]:7}  {t["origin"]}')
        if len(trials) > 20:
            print("Showing 20 origins by losses. Use --json for all origins and cases.")
        print("Records include attributed gaps and other groups. Only together means no single record"
              " from that origin caused the same loss or gain for that case.")
        for field, title in (("lost", "Most losses"), ("gained", "Most gains")):
            top = summary[field]
            if top["maximum"]:
                names = ", ".join(top["origins"][:8])
                print(title, top["maximum"], "·", names + (" …" if len(top["origins"]) > 8 else ""))
                leaders = set(top["origins"])
                hits = (r for t in trials if t["origin"] in leaders for r in t["cases"] if r["change"] == field)
                hit = min(hits, key=lambda r: (bool(r["alone"]), len(r["withdrawn"])))
                key = hit["case"]
                print("  Try --case=" + shlex.quote(key), "·", report["cases"][key]["source"])
        print("Add --case ID for the cited inputs and each result. Omit --by-origin to test records separately.")
    if summary["gained"]["maximum"]:
        print("A gain can mean a conflict was hidden.")


def show_saved_impact(report):
    answer = report["answer"]
    show(answer["verified"])
    show_question("Saved", answer["definition"], {})
    print(report["total"], "planned cases ·", report["counts"], "· baseline view", report["view_sha256"])
    if report.get("withheld_count"):
        print("Still withheld", report["withheld_count"], "records", *report["withheld_origins"])
    if report.get("view", {}).get("without"):
        print("Still withheld in every trial ·", withdrawal_label(report["view"]))
    if "case" in report:
        key = report["case"]
        print(key, "· saved reading · trials for this case only")
        show_reading(answer, report["cases"][key], None)
        show_citations(report, report["cases"][key])
    if "origin_impact" in report:
        show_origin_impact(report)
        return
    if "impact" in report:
        if "breakdown" in report:
            show_impact_groups(report["breakdown"], "case" in report)
        if "case" in report:
            print("Single hypothetical withdrawals", report["summary"]["records"], report["impact"]["counts"])
            for trial in report["impact"]["trials"]:
                hit, = trial["cases"]
                print("  Without", trial["without"], "·", hit["change"], "·", describe(hit))
            if report["summary"]["with_gain"]:
                print("A gain can mean a conflict was hidden.")
            print("Add --by-origin to test losing each named origin as a whole.")
        else:
            show_impact(report, None, saved=True)
        return
    print(report["record"], "· matching cases", len(report["matches"]))
    if not report["matches"]:
        print("This record has no requirement in the saved group. No withdrawal tested.")
    for hit in report["matches"]:
        print(hit["case"], "· saved reading")
        case = report["cases"][hit["case"]]
        show_reading(answer, case, None)
        show_citations(report, case)
        if "without" in hit:
            print("  Without", report["record"], "·", hit["change"], "·", describe(hit["without"]))
            if hit["change"] == "gained":
                print("  Withholding this record hides a disagreement.")
        else:
            print("  No further withdrawal ·", hit.get("gap", "case record"))


def show_joint(impact):
    if "by_view" in impact:
        table = impact["by_view"]
        print("Different starting views · each record tested separately · no joint loss counts")
        for side in ("left", "right"):
            counts = table[side]
            print(" ", side, "· records tested", counts["records"], "· costing an answer", counts["with_loss"],
                  "· producing a gain", counts["with_gain"])
        print("Matched record and case pairs", table["paired"], "· same transition", table["unchanged"],
              "· changed transition", len(table["changed"]), "· unpaired", len(table["unpaired"]))
        for section in ("changed", "unpaired"):
            for row in table[section][:8]:
                print(" ", row["record"], "·", row["case"], "·", row["left"] or "untested", "→", row["right"] or "untested")
        print("Unsupported means no answer before or after. Untested means no trial for this pair.")
        print("Use --id ID for one record or --json for all differences. A gain can hide a conflict.")
        return
    if "unavailable" in impact:
        print("Cannot align withdrawals ·", impact["unavailable"])
        return
    trials = impact["trials"]
    print(len(trials), "single withdrawals · cases losing an answer · showing", min(20, len(trials)))
    print("  Left  Right  Lost ≥1 answer  Lost last answer  Gained ≥1  |  Withheld ID")
    for trial in sorted(trials, key=lambda t: (-len(t["lost_all"]), -len(t["lost_either"]),
                                               -len(t["gained_either"])))[:20]:
        print(f'  {len(trial["lost_left"]):4}  {len(trial["lost_right"]):5}  {len(trial["lost_either"]):14}'
              f'  {len(trial["lost_all"]):16}  {len(trial["gained_either"]):9}  | ', trial["without"])
    print("A case loses its last answer when it had at least one and now has none.")
    print("Questions can ask different things. Use --id ID to inspect one record or --json for all case IDs.")


def withdrawal_label(view):
    ids = view["without"]
    if "without_origin" in view:
        return f'origin {", ".join(view["without_origin"])} · {len(ids)} evidence records'
    if len(ids) > 8:
        return f'{len(ids)} evidence records · {", ".join(ids[:3])} …'
    return ", ".join(ids)


def origin_label(item):
    name = item.get("origin")
    return name if isinstance(name, str) and name.strip() else None


def show_origin_hint(row, target):
    if "view" in row and any(origin_label(item) for item in row["citations"].values()):
        print("Test whole sources under this rule with itl questions impact", target, "--by-origin")


def show_bounds(test):
    if test is None:
        return
    low, high = test["lower"], test["upper"]
    span = str(low) if low == high else f"{low} to {high}"
    status = {True: "met", False: "below", None: "unresolved"}[test["met"]]
    print("  Possible count of", json.dumps(test["choice"], ensure_ascii=False), span,
          "· minimum", test["minimum"], "·", status)


def show_agreement(evidence):
    if not evidence:
        return
    print("  Named origins with visible values", evidence["origins"], "· minimum", evidence["minimum"])
    for origin, pair in evidence["within"].items():
        print("  Conflict within", json.dumps(origin, ensure_ascii=False), "·", *pair)
    if evidence["between"]:
        print("  Conflict between origins ·", *evidence["between"])
    if evidence["unidentified"]:
        print("  Conflict involving an unidentified origin ·", *evidence["unidentified"])


def show_uncertainty(delta):
    labels = {"within": "within an origin", "between": "between origins",
              "unidentified": "involving an unidentified origin"}

    def kinds(names):
        return " and ".join(labels[k] for k in names) or "none"

    for state, group in delta.get("uncertainty", {}).items():
        print("Still", state, group["both"], "· counts below can overlap")
        for field, title in (("reason_changed", "Reason changed"), ("gaps_changed", "Gap IDs or reasons changed")):
            ids = group[field]
            hint = " · try --case=" + shlex.quote(ids[0]) if ids else ""
            print(" ", title, str(len(ids)) + hint)
        for change in group.get("conflicts", []):
            ids = change["ids"]
            print("  Conflicts", kinds(change["before"]), "→", kinds(change["after"]),
                  "·", len(ids), "· try --case=" + shlex.quote(ids[0]))


def show_thresholds(summary, label="", focus=None):
    if "unavailable" in summary:
        print("Threshold comparison unavailable ·", summary["unavailable"])
        return
    left, right = summary["minimum"]
    changed = len(summary["met_only_left"]) + len(summary["met_only_right"])
    print("Thresholds" + label, "· count", json.dumps(summary["choice"], ensure_ascii=False),
          "· left minimum", left, "· right minimum", right)
    if summary["groups"][0] != summary["groups"][1]:
        print("  Evidence groups", " → ".join(map(json.dumps, summary["groups"])))
    print("  Different test result", changed, "of", summary["determined"], "determined under both")
    for key, title in (("met_only_left", "Met only the left minimum"),
                       ("met_only_right", "Met only the right minimum"),
                       ("same_result_new_label", "Same test result, different label"),
                       ("same_label_new_result", "Same label, different test result"),
                       ("determined_only_left", "Determined only on the left"),
                       ("determined_only_right", "Determined only on the right")):
        ids = summary[key]
        if ids:
            hint = " · try --case=" + shlex.quote(ids[0]) if focus is None else (
                " · includes this case" if focus in ids else "")
            print(" ", title, str(len(ids)) + hint)


def show_support(row, focus):
    print(len(row["roster"]), "planned cases ·", row["counts"])
    print("Group", json.dumps(row["group"]), "· rule", json.dumps(row["rule"]))
    if row["rule"]["type"] == "threshold":
        counts = dict.fromkeys(row["rule"]["outcomes"], 0)
        examples = {v: [] for v in counts}
        for key in row["roster"]:
            value = row["cases"][key].get("value")
            if value in counts:
                counts[value] += 1
                if not focus and len(examples[value]) < 6:
                    examples[value].append(key)
        for value, count in counts.items():
            sample = " · " + json.dumps(examples[value]) if examples[value] else ""
            print(" ", json.dumps(value), "·", str(count) + sample + (" …" if not focus and count > 6 else ""))
    print(row["assumptions"])
    hidden = set(row["view"]["without"])
    affected = []
    if hidden:
        affected = [k for k in row["roster"] if not hidden.isdisjoint(row["cases"][k]["inputs"])]
        print("Hypothetical withdrawal", withdrawal_label(row["view"]), "· cases using those IDs", len(affected))
        print("Save with --save NAME, then try itl questions recovery NAME to check against the intact records.")
        print("Add --restore-each to test the return of each withheld record separately.")
        if row["rule"]["type"] == "agreement":
            print("Withholding a conflicting reading can make a case look settled.")
    origins = dict.fromkeys(name for item in row["citations"].values() if (name := origin_label(item)))
    if origins:
        print("Visible origins ·", ", ".join(islice(origins, 8)) + (" …" if len(origins) > 8 else ""),
              "· try --without-origin NAME")
    gaps = [k for k in row["roster"] if any(i not in hidden for i in row["cases"][k]["gaps"])]
    if gaps:
        first = gaps[0]
        item = next(i for i in row["cases"][first]["inputs"] if i not in hidden and i in row["cases"][first]["gaps"])
        print("Cases with gaps apart from withdrawals", len(gaps), "·", first, "·", item,
              "·", row["cases"][first]["gaps"][item])
    examples = row["example_order"] or row["roster"][:1]
    keys = [focus] if focus else list(dict.fromkeys(affected + examples))[:5]
    for key in keys:
        case = row["cases"].get(key)
        print(key, "·", describe(case))
        if case:
            if row["rule"]["type"] == "threshold":
                show_bounds(threshold_bounds(row, key))
            elif row["rule"]["type"] == "agreement":
                show_agreement(agreement_evidence(row, key))
            print("  Case record", case["source"])
            visible = case["visible"]
            if not focus and len(visible) > 8:
                print("  Showing 8 of", len(visible), "visible inputs · use --case for all")
                visible = visible[:8]
            for item in visible:
                citation = row["citations"][item]
                name = origin_label(citation)
                if not name and row["rule"]["type"] == "agreement":
                    name = "unidentified"
                print(" ", item, citation["value"], "·", citation["source"] + (" · origin " + name if name else ""))
            for item in case["gaps"]:
                if item in row.get("gap_sources", {}):
                    print(" ", item, "·", row["gap_sources"][item])
    if "impact" in row:
        show_impact(row, focus)
    elif hidden:
        print("Try one further loss at a time with --withdraw-each or itl questions impact NAME after saving.")
    print("Use --case ID for one case or --json for the roster, evidence and gaps.")
    print("To try another rule, save with --save NAME. Start another draft with questions fields --support GROUP.")
    print("Run itl questions challenge NAME --with FILE or --draft SCOPE/NAME TRIAL to keep the same view.")
    print("Original sources unchecked · interpretation unassessed")


def show_context(record, fields, journal):
    for k in fields:
        if k not in record["context"]:
            print("   ", k, "·", record["context_gaps"][k])
            continue
        value = record["context"][k]
        if journal and k in ("pick", "alternative") and isinstance(value, dict) and "decision" in value:
            print("   ", "Recorded" if k == "pick" else "Hypothetical", value.get("order"),
                  "·", "winner " + value["winner"] if "winner" in value else value["decision"])
            if k == "pick":
                print("     Candidates in list order before", value.get("before"))
                for c in value.get("candidates", []):
                    finished = c["finished"]
                    status = "pending" if finished is None else f'group {finished} · {json.dumps(c["outcome"])}'
                    print("     ", c["invocation"], "·", status + (" · gap" if c["gap"] else ""))
        else:
            print("   ", k, json.dumps(value, ensure_ascii=False))


def trace_options(row):
    if row["binding"] == "journal":
        return "--local --at " + row["source_id"]
    return "--project " + row["project"] + " --input " + row.get("input", "default")


def route_summary(routes):
    source, via = routes["source"], routes["via"]
    print("Recorded dependencies from", source, "·", routes["nodes"][source]["source"])
    root = routes["nodes"][source]
    if root["mode"] in ("gap", "opaque"):
        print("Source boundary", root["mode"], root.get("gaps", {}), "· links can name unavailable evidence")
    if via:
        print("Through or bypassing", via)
    if routes["exclude_labels"]:
        print("Ignoring labels at every step", routes["exclude_labels"])
    print(len(routes["targets"]), "distinct target records")
    for state, count in sorted(routes["counts"].items()):
        matches = (key for key, value in routes["targets"].items() if value == state)
        print(" ", count, state.replace("_", " "), "·", ", ".join(islice(matches, 8)) + (" …" if count > 8 else ""))
    print("Gap and opaque targets are blocked. A missing path means no visible route under these rules.")
    print("Context and citations alone do not count. Delivery and influence remain unknown.")
    print("Save each reading with --save NAME, then run itl questions compare LEFT RIGHT --case ID.")


def show_routes(detail):
    if detail["omitted"]:
        print("  Additional target records omitted from preview", detail["omitted"])
    for row in detail["records"]:
        print(" ", row["id"], "·", row["state"].replace("_", " "))
        if row["state"] == "blocked":
            print("   ", row["gaps"] or "opaque target")
        for label, path in row["paths"].items():
            if not path:
                continue
            print("   ", label, "·", " → ".join([path[0]["link"][1], *(h.get("id", "…") for h in path)]))
            for hop in path:
                if "omitted" in hop:
                    print("     ", hop["omitted"], "intermediate steps omitted · use --json for the full path data")
                    continue
                print("     ", hop["id"], f'link[{hop["position"]}]', *hop["link"], "·",
                      hop["capture"] or hop["mode"], "·", hop["source"])


def route_comparison(delta):
    if "unavailable" in delta:
        print(delta["unavailable"])
        return
    for title, query in zip(("Left", "Right"), delta["queries"]):
        print(title, "routes from", query["source"], "· via", query["via"] or "(any path)",
              "· ignoring", query["exclude_labels"])
    print("Targets added", len(delta["added"]), "· removed", len(delta["removed"]),
          "· route class changed", len(delta["reclassified"]),
          "· different shortest witness in same class", len(delta["witness_changed"]))
    if delta["cases"]:
        print("Inspect with --case", ", ".join(delta["cases"][:8]) + (" …" if len(delta["cases"]) > 8 else ""))


def group_label(fields, key):
    if key is None:
        return "Unassigned"
    return " · ".join(f"{f}={json.dumps(v, ensure_ascii=False)}" for f, v in zip(fields, key))


def group_counts(counts):
    if counts is None:
        return "absent"
    known = counts["expected"] + counts["unexpected"]
    label = f'{counts["unexpected"]}/{known} unexpected' if known else "none resolved"
    return f'{label}, {counts["unresolved"]} unresolved'


def show_groups(table, focus=None, cases=None):
    fields, groups = table["fields"], table["groups"]
    print("Grouped by", ", ".join(fields), "· denominators include resolved cases only")
    if focus:
        shown = [group for group in groups if focus in group["ids"]]
    else:
        # Surface groups with review flags and gaps before the routine ones.
        shown = sorted(groups, key=lambda g: (g["key"] is not None, not g["counts"]["unexpected"],
                                              not g["counts"]["unresolved"]))[:12]
    for group in shown:
        print(" ", group_label(fields, group["key"]), "·", group_counts(group["counts"]))
        values = group["distribution"]
        if values:
            print("   ", ", ".join(f'{b["count"]} × {json.dumps(b["value"], ensure_ascii=False)}'
                                   + (" (expected)" if b["expected"] else " (unexpected)")
                                   for b in values[:5]) + (" …" if len(values) > 5 else ""))
        if cases and not focus:
            # For field comparisons, show a way into each outcome even
            # when the group contains both matches and differences.
            examples = {}
            for key in group["ids"]:
                examples.setdefault(cases[key].get("value"), key)
                if len(examples) == len(values) + bool(group["counts"]["unresolved"]):
                    break
            labels = {True: "match", False: "different", None: "unresolved"}
            print("    Try --case", " · ".join(f"{shlex.quote(key)} ({labels[value]})"
                                              for value, key in examples.items()))
        if group["key"] is None:
            key = focus or group["ids"][0]
            print("   ", key, "·", table["unassigned"][key])
    if not focus and len(groups) > len(shown):
        print("Showing", len(shown), "of", len(groups), "groups · add --json for all groups in results[].breakdown.")


def show_group_changes(table):
    if "unavailable" in table:
        print("Cannot align groups ·", table["unavailable"])
        for side, summary in zip(("Left", "Right"), table.get("summaries", [])):
            if summary:
                print(side)
                show_groups(summary)
        return
    print("Grouped by", ", ".join(table["fields"][0]), "·", len(table["moved"]), "cases moved between groups")
    changes = [g for g in table["groups"] if g["entered"] or g["exited"] or g["reclassified"]]
    changes.sort(key=lambda g: not any(c and c["unexpected"] for c in (g["before"], g["after"])))
    for group in changes[:12]:
        print(" ", group_label(table["fields"][0], group["key"]), "·",
              group_counts(group["before"]), "→", group_counts(group["after"]))
        for field in ("entered", "exited", "reclassified"):
            ids = group[field]
            if ids:
                print("   ", len(ids), field, "·", ", ".join(ids[:2]) + (" …" if len(ids) > 2 else ""))
    if len(changes) > 12:
        print("Showing 12 of", len(changes), "changed groups.")
    if not changes:
        print("  No changes in group membership or classification.")


def measure_label(selection):
    field = selection["measure"]
    if "same_as" in selection:
        return f'{field} matches {selection["same_as"]} on the same record'
    if "repeats" in selection:
        return "agreement across repeats of " + field
    if "matches" not in selection:
        return field
    rule = selection["matches"]
    return f'{field} matches {rule["field"]} via {rule["relation"]} / {rule["label"]}'


def show_match(record, linked):
    if "values" in record:
        for key, value in record["values"].items():
            print("   ", key, "·", json.dumps(value, ensure_ascii=False))
        return
    if "observed" not in record:
        return
    observed = record["observed"]
    print("    Observed", "unavailable" if observed is None else json.dumps(observed, ensure_ascii=False))
    for link in record["links"][:5]:
        key = link["id"]
        print("    Link", link["position"], "·", key, end="")
        if key == record.get("compared_to"):
            item = linked[key]
            print(" ·", item["field"], item.get("gap", json.dumps(item.get("value"), ensure_ascii=False)),
                  "·", item["source"])
        else:
            print(" · no comparison")
    if len(record["links"]) > 5:
        print("    Showing 5 of", len(record["links"]), "matching links")


def show_repeats(detail):
    pairs = detail["pairs"]
    print("  Unordered pairs ·", pairs["same"], "agree ·", pairs["changed"], "disagree ·",
          pairs["unresolved"], "unresolved")
    if detail.get("first_change"):
        print("  First disagreement ·", " / ".join(detail["first_change"]))


def sample_records(reading, focus):
    records = reading["records"]
    if "repeats" not in reading:
        if focus or len(records) <= 5:
            return records
        print("  Showing 5 of", len(records), "records · use --case for all")
        return records[:5]
    detail = reading["repeats"]
    show_repeats(detail)
    if focus or len(records) <= 5:
        return records
    # A disagreement or the only missing value might come after thousands of identical runs.
    keys = set(detail["first_change"] or ())
    gap = next((r for r in records if "gap" in r), None)
    if gap:
        keys.add(gap["id"])
    keys.update(r["id"] for r in records[:2])
    print("  Showing", len(keys), "of", len(records), "records · use --case for all")
    return [r for r in records if r["id"] in keys]


def show_field_gaps(row):
    # One count per case. Two unavailable fields can describe different omissions.
    reasons = {}
    for key in row["unresolved_ids"]:
        case = row["cases"][key]
        records = case["records"]
        reason = tuple(records[0]["gaps"].items()) if len(records) == 1 else case["reason"]
        reasons.setdefault(reason, [0, key])[0] += 1
    print("Unresolved cases by reason")
    for count, key in sorted(reasons.values(), key=lambda item: -item[0])[:8]:
        print(" ", count, "·", row["cases"][key]["reason"], "· try --case", shlex.quote(key))
    if len(reasons) > 8:
        print("  Showing 8 of", len(reasons), "reasons · use --json for every case")


def suggest_examples(report, row):
    cases = row["unexpected_ids"][:1] + row["unresolved_ids"][:1]
    if not cases or any(not key.isprintable() or len(key) > 160 for key in cases):
        return
    args = ["itl", "questions", "diff", report["question"], report["draft"]]
    if report["question"].startswith("global/"):
        args.extend(["--project", row["project"]])
    args.extend(["--input", row["input"]])
    print("Review a separate fixture check alongside the draft. Choose public cases and verify their values.")
    print(" ", shlex.join(args + ["--check=" + key for key in cases]))


def show_frequency(row, focus, *, replayed=False, target=None):
    selection = row["selection"]
    print(len(row["roster"]), row["population"], "cases ·", measure_label(selection),
          "where", selection["where"] or "(all)")
    if selection["by"] != "observation":
        print("Case fields in order", json.dumps(selection["by"]))
    else:
        print("Cases use record IDs. If IDs differ across inputs, draft with --by for each shared case field.")
    if "matches" in selection:
        print("True means equal recorded values. Link positions start at 0. Equality does not establish influence.")
        if (selection["matches"]["field"] != selection["measure"] and row["linked"]
                and all("gap" in item for item in row["linked"].values())):
            print("No linked value available. If both fields are on this record, try --same-as FIELD in a new draft.")
    if "same_as" in selection:
        print("True means the fields agree. False means they differ. The expectation only sets which result to flag.")
    print(row["assumptions"])
    counts = row["counts"]
    known = counts["expected"] + counts["unexpected"]
    print(counts["unexpected"], "unexpected among", known, "resolved ·", counts["unresolved"], "unresolved")
    for bucket in row["distribution"][:12]:
        print(" ", bucket["count"], json.dumps(bucket["value"], ensure_ascii=False),
              "·", "expected" if bucket["expected"] else "unexpected")
    if len(row["distribution"]) > 12:
        print("Showing 12 of", len(row["distribution"]), "distinct outcomes including expectations.")
    print("Outside roster", len(row["outside"]), "cases · excluded observations", len(row["excluded"]),
          "· unknown membership", len(row["unknown"]))
    if "repeats" in row:
        totals = row["repeats"]
        print("Across the roster ·", totals["singletons"], "cases with only one record ·",
              totals["measured"], "values ·", totals["gaps"], "gaps")
        show_repeats(totals)
    else:
        duplicates = sum(len(row["cases"][k]["records"]) > 1 for k in row["unresolved_ids"])
        if duplicates:
            print(duplicates, "cases with multiple records. Check for another --by key or --where filter.")
            if selection["by"] != "observation" and "same_as" not in selection and "matches" not in selection:
                print("To test agreement across all records per case, draft with --repeats.")
    if not focus and row["unresolved_ids"] and "same_as" in selection:
        show_field_gaps(row)
    if "breakdown" in row:
        compare = "matches" in selection or "same_as" in selection
        show_groups(row["breakdown"], focus, row["cases"] if compare else None)
    if row["context"]:
        print("Use --group-by FIELD once or repeat to combine fields · choose from", ", ".join(row["context"]))
    samples = row["unexpected_ids"][:1] + row["example_order"] + row["unresolved_ids"][:1] + row["roster"][:1]
    if "repeats" in row:
        gap = next((k for k in row["unresolved_ids"] if row["cases"][k]["repeats"]["gaps"]
                    and len(row["cases"][k]["records"]) > 1), None)
        if gap:
            samples.insert(1, gap)
    cases = [focus] if focus else list(dict.fromkeys(samples))[:5]
    for case in cases:
        reading = row["cases"].get(case)
        print(case, "·", frequency_label(reading))
        if reading:
            for record in sample_records(reading, focus):
                print(" ", record["id"], "·", record["source"])
                if len(reading["records"]) > 1 or "repeats" in reading:
                    print("   ", record.get("gap", json.dumps(record["value"], ensure_ascii=False)))
                show_match(record, row.get("linked"))
                if row["context"]:
                    show_context(record, row["context"], row["binding"] == "journal")
    if not focus and selection["by"] != "observation" and len(selection["by"]) > 1:
        key = next((case for case in cases if case in row["cases"]), row["roster"][0])
        print("Use --case=" + shlex.quote(key) + " for one case or --json for all memberships.")
    else:
        print("Use --case ID for one case or --json for all memberships.")
    if not replayed:
        print("With global/trace installed, run itl ask global/trace", target or trace_options(row), "--id ID")
    print("Unexpected means outside the declared expectations. Source truth and interpretation unchecked.")


def frequency_label(row):
    if row and "value" in row:
        return row["state"] + " " + json.dumps(row["value"], ensure_ascii=False)
    return describe(row)


def show_frequency_comparison(delta):
    for label, counts, totals in zip(("Left", "Right"), delta["counts"], delta.get("repeats", (None, None))):
        print(label, "· unexpected", counts["unexpected"], "of", counts["expected"] + counts["unexpected"],
              "resolved · unresolved", counts["unresolved"])
        if totals:
            show_repeats(totals)
    print("Roster added", len(delta["added"]), "· removed", len(delta["removed"]),
          "· newly resolved", len(delta["gained"]), "· newly unresolved", len(delta["lost"]))
    print("Expected in both answers", delta["both_expected"])
    label = "case results" if "repeats" in delta or "same_as" in delta["same"] else "raw values"
    print("Among cases resolved in both ·", label, "differ", len(delta["changed"]),
          "· became unexpected", len(delta["flagged"]), "· became expected", len(delta["cleared"]))
    if "breakdown" in delta:
        show_group_changes(delta["breakdown"])
    if not all(delta["same"].get(k, True) for k in ("measure", "matches", "repeats", "same_as")):
        print("Different measures · a difference in raw values alone does not mean the decision changed.")
    if "linked" in delta:
        print("Linked readings added, removed or changed", len(delta["linked"]))
    if delta["scope"]:
        print("Outside the counts · changed groups", ", ".join(delta["scope"]))
    cited = set(delta["citation_only"])
    if cited:
        print("Case readings with only a citation change", len(cited), "· counted separately from upstream inputs")
    priority = dict.fromkeys(delta["flagged"] + delta["cleared"] + delta["gained"] + delta["lost"]
                             + delta["changed"] + delta["added"] + delta["removed"]
                             + [k for k in delta["details"] if k not in cited])
    for key in list(priority)[:10]:
        pair = delta["details"][key]
        print(key, "·", frequency_label(pair["before"]), "→", frequency_label(pair["after"]))
        for side in ("before", "after"):
            if pair[side]:
                records = pair[side]["records"]
                shown = records[:5]
                suffix = f" … ({len(records)} records)" if len(shown) < len(records) else ""
                print(" ", side, "·", ", ".join(r["id"] for r in shown) + suffix or "no record")
                if "repeats" in pair[side]:
                    show_repeats(pair[side]["repeats"])
    print("Use --json for all changes. Source truth and interpretation unchecked.")


def show_eligibility(counts):
    print("Cases ·", counts["eligible"], "eligible ·", counts["excluded"], "excluded ·",
          counts["unknown"], "eligibility unknown")


def show_conditions(spec):
    if "when" in spec:
        print("  Case conditions by arm", json.dumps(spec["when"], ensure_ascii=False))


def show_slots(arms, slots, sources=None, eligibility=None):
    if eligibility:
        print("  Case eligibility ·", eligibility)
    for arm in arms:
        records = slots[arm]
        if not records:
            print(" ", arm, "· missing")
        elif len(records) > 1:
            print(" ", arm, "· duplicate readings")
        for item in records:
            value = item["gap"] if "gap" in item else json.dumps(item["value"], ensure_ascii=False)
            print(" ", arm, item["id"], "·", value)
            if "context" in item:
                print("    For eligibility", json.dumps(item["context"], ensure_ascii=False))
                if item["context_gaps"]:
                    print("    Missing", json.dumps(item["context_gaps"], ensure_ascii=False))
            if sources:
                print("   ", sources[item["id"]])


def show_reading(answer, row, sources, linked=None, eligibility=None):
    spec = answer["definition"]
    if row is None:
        print("  outside roster")
    elif spec["operation"] == "patterns":
        show_slots(spec["question"]["arms"], row, sources, eligibility)
    elif spec["operation"] == "frequency":
        print(" ", frequency_label(row))
        if "repeats" in row:
            show_repeats(row["repeats"])
        for item in row["records"]:
            print(" ", item["id"], "·", item["source"], "·", item.get("gap", item["value"]))
            show_match(item, linked)
            if spec.get("context"):
                show_context(item, spec["context"], "journal_head" in answer)
    else:
        print(" ", describe(row), "·", row["source"])
        print("  Visible", ", ".join(row["visible"]) or "none")


def show_cited(answer, row):
    show_reading(answer, row, answer.get("sources"), answer.get("linked"), answer.get("eligibility"))
    show_bounds(answer.get("threshold"))
    show_agreement(answer.get("agreement"))
    if row and "citations" in answer:
        show_citations(answer, row)
    if "paths" in answer:
        show_routes(answer["paths"])


def show_citations(answer, row):
    for key in row["visible"]:
        item = answer["citations"][key]
        name = origin_label(item)
        print("   ", key, "·", json.dumps(item["value"], ensure_ascii=False), "·",
              item["source"] + (" · origin " + name if name else ""))
    for key in row["gaps"]:
        if key in answer["gap_sources"]:
            print("   ", key, "·", answer["gap_sources"][key])


def show_case(report, case, *, tips=True):
    print(case["id"])
    for side, answer in zip(("before", "after"), report["answers"]):
        row = case[side]
        group = " · group " + json.dumps(answer["definition"]["group"]) if "threshold" in answer or "agreement" in answer else ""
        print(" ", side, "·", answer["question"], "· input", answer["input"] + group)
        if "linked" in answer or "same_as" in answer["definition"].get("question", {}):
            print(" ", measure_label(answer["definition"]["question"]))
        show_cited(answer, row)
    if "upstream" in case:
        show_upstream(case["upstream"], tips=tips)


def show_scan(scan):
    changed = scan["changed"]
    starts = scan.get("target_changes", {})
    direct = sum(hit["distance"] == 0 for hit in changed.values())
    print("Cases with the same starting IDs in order · changed inputs", len(changed),
          "· at a starting record", direct, "· only further upstream", len(changed) - direct)
    print("  Citations alone", len(scan["citation_only"]), "· unchanged", len(scan["unchanged"]),
          "· no visible starting records in either view", len(scan["no_targets"]))
    for case, hit in islice(changed.items(), 6):
        print(" ", case, "· nearest changed record", hit["record"], "· links back", hit["distance"])
    changes = {k: v["changed"] for k, v in starts.items() if "changed" in v}
    if starts:
        print("Cases with edits to the starting list", len(starts), "· counts can overlap")
        for field, label in (("added", "Added starting records"), ("removed", "Removed starting records"),
                             ("reordered", "Shared starting IDs reordered")):
            cases = [k for k, v in starts.items() if v[field]]
            hint = " · try --case=" + shlex.quote(cases[0]) if cases else ""
            print(" ", label, "· case count", str(len(cases)) + hint)
        shared = sum(v["shared"] > 0 for v in starts.values())
        citations = sum(v.get("citation_only", False) for v in starts.values())
        print("  Cases retaining at least one starting ID", shared, "· changes on those paths", len(changes),
              "· citations alone", citations, "· no shared starting IDs", len(starts) - shared)
        for case, hit in islice(changes.items(), 6):
            print(" ", case, "· nearest changed record", hit["record"], "· links back", hit["distance"])
        print("  Use --case to check paths from added and removed records too.")
    if changed or starts:
        key = next(iter(changed)) if changed else next(iter(changes or starts))
        print("For sources and all changes in one case, keep --upstream and add --case=" + shlex.quote(key))
    if "stops" in scan:
        print("Cases reaching recorded stops · counts can overlap, including unchanged cases")
        for side, groups in scan["stops"].items():
            for kind, cases in groups.items():
                hint = ""
                if cases and len(cases[0]) <= 80 and cases[0].isprintable():
                    hint = " · try --case=" + shlex.quote(cases[0])
                print(" ", side, kind, len(cases), end=hint + "\n")
        print("Check the producer's source list and links for omitted inputs. Keep --upstream and add --case ID for paths.")
    print("Use --json for every case ID. Omit --upstream for full readings. Dependencies alone cannot establish influence.")


def show_upstream(delta, *, tips=True):
    print("Recorded dependencies · paths run from input to reading")
    if "target_changes" in delta:
        diff = delta["target_changes"]
        print("  Shared starting IDs", diff["shared"], "· retained order", not diff["reordered"])
        for field, label in (("added", "Added starting records"), ("removed", "Removed starting records")):
            ids = diff[field]
            if ids:
                print(" ", label, len(ids), "·", ", ".join(ids[:6]) + (" …" if len(ids) > 6 else ""))
    sides = ("before", "after")
    for name in sides:
        side = delta[name]
        print(" ", name, "· starting records", len(side["targets"]), "· total reached", len(side["nodes"]))
        for key, stop in islice(side["stops"].items(), 6):
            print("   Stop at", key, "·", stop)

    def witness(name, key):
        side = delta[name]
        chain = [key] + [hop["id"] for hop in upstream_path(side, key)]
        if len(chain) > 12:
            chain = chain[:6] + ["…"] + chain[-6:]
        print("   ", name, "source for", key, "·", side["nodes"][key]["source"])
        if len(chain) > 1:
            print("      ", " → ".join(chain))

    print("Shared IDs with changed records", len(delta["changed"]), "· citation alone", len(delta["citation_only"]))
    selected = delta.get("values", {}).get("record")
    changes = delta["changed"]
    if selected is not None:
        changes = {selected: changes[selected], **changes}
    for key, edits in islice(changes.items(), 8):
        print("  Changed record", key)
        for field in ("kind", "mode", "facts", "gaps"):
            if field in edits:
                print("    Changed", field, "·", ", ".join(edits[field]))
        if "links" in edits:
            print("    Changed link interval · positions start at 0")
        for i, name in enumerate(sides):
            witness(name, key)
            if key == selected:
                for field, values in delta["values"][name].items():
                    if field in edits:
                        print("      ", field, json.dumps(values, allow_nan=False))
            if "links" in edits:
                links = edits["links"][i]
                for item in links[:6]:
                    print("      link", item["position"], "·", json.dumps(item["link"], ensure_ascii=False))
                if len(links) > 6:
                    print("      …", len(links)-6, "more in this interval")
    for group, name, other, label in (("entered", "after", "earlier", "Newly reached"),
                                      ("left", "before", "later", "No longer reached")):
        print(label, len(delta[group]))
        reason = {"elsewhere": f"present elsewhere in the {other} inventory",
                  "absent": f"absent from the {other} inventory", "withheld": f"withheld in the {other} view"}
        for key, state in islice(delta[group].items(), 8):
            print(" ", key, "·", reason[state])
            witness(name, key)
    if not tips:
        return
    if selected is None:
        example = next((k for k, e in changes.items() if "facts" in e or "gaps" in e), None)
        if example is not None:
            print("To see changed facts and gaps for one record, add --values-for=" + shlex.quote(example)
                  + " (may show private data).")
    print("Use --json for all IDs, paths and link intervals. Dependencies alone cannot establish influence.")


def show_question(label, spec, arguments, *, default_measure=None):
    if spec["operation"] == "support":
        setting = spec["group"] + " " + json.dumps(spec["rule"], ensure_ascii=False)
    else:
        setting = arguments.get("measure", measure_label(spec["question"]))
        if "expected" in spec:
            setting += " · expected " + json.dumps(spec["expected"], ensure_ascii=False)
    if default_measure is not None:
        print(label, "measure ·", setting, "· overrides", default_measure)
    else:
        print(label, "question ·", setting, "·", spec["title"])
    if spec.get("question", {}).get("where"):
        print("  Filter", json.dumps(spec["question"]["where"], ensure_ascii=False))
    show_conditions(spec)
    if "assumptions" in spec:
        print(" ", spec["assumptions"])
    if spec["operation"] == "frequency" and ("group_by" in arguments or "group_by" in spec):
        print("  Grouped by", ", ".join(arguments.get("group_by", spec.get("group_by"))))


def show_verified_case(report, *, heading=True, choice_tip=True):
    (key, reading), = report["readings"].items()
    settings = report["settings"]
    if heading:
        unit = "case" if report["size"] == 1 else "cases"
        print(key, "·", report["size"], report["population"], unit, "· input", report["input"])
        show_question("Saved", settings, {}, default_measure=reading.get("default", {}).get("measure"))
        if report.get("withheld_count"):
            unit = "record" if report["withheld_count"] == 1 else "records"
            print("Hypothetical withdrawal ·", report["withheld_count"], unit, "across the inventory")
        if report.get("sweep"):
            print("Starting view before the additional single withdrawals.")
    else:
        print(key)
    answer = dict(reading, definition=settings)
    if "journal_head" in report:
        answer["journal_head"] = report["journal_head"]
    show_cited(answer, reading["case"])

    def comparisons(cell):
        for pair in cell.get("pairs", ()):
            print(" ", pair["left"], "vs", pair["right"], "·", pair["state"])

    comparisons(reading)
    if choice_tip and _choice_slot_gap(settings, reading, reading["case"]):
        print(_CHOICE_HINT)
    if "default" in reading:
        default = reading["default"]
        print("Default measure of the saved question ·", default["measure"], "· same inventory")
        show_reading(answer, default["case"], default.get("sources"), eligibility=default.get("eligibility"))
        comparisons(default)


def roster_label(reading):
    if reading is None:
        return "outside roster"
    if "eligibility" in reading:
        return "eligibility " + reading["eligibility"]
    if "pairs" in reading:
        parts = [" / ".join(state for _, _, state in reading["pairs"])]
        for arm, problem in reading["problems"].items():
            reason = " " + json.dumps(problem["reason"]) if "reason" in problem else ""
            parts.append(json.dumps(arm) + " " + problem["state"] + reason)
        return ", ".join(parts)
    return " ".join([reading["state"], *(json.dumps(reading[k], sort_keys=True)
                                        for k in ("value", "reason") if k in reading)])


def saved_comparison(report):
    """Continue on the saved pair even if the draft changes. Never print private paths."""
    first, saved = report["answers"][0], report["saved"]
    left = "--left-file ANSWER" if first["received"] else first["name"]
    command = f'itl questions compare {left} {saved["name"]}'
    if first["verified"]["pinned"]:
        command += " --left-pin SHA256"
    if saved["supplied_inventory"]:
        command += " --left-inventory FILE --right-inventory FILE"
    return command


def show_roster(report):
    table = report["roster"]
    answers = report["answers"]
    labels = ("Saved",) if len(answers) == 1 else ("Left", "Right")
    for label, side in zip(labels, answers):
        if "verified" in side:
            show(side["verified"])
        else:
            print("Proposed result", side["result_sha256"], "· same input and installed reader")
        unit = "case" if side["size"] == 1 else "cases"
        print(label, side["name"], "· input", side["input"], "·", side["size"], side["population"], unit)
        show_question(label, side["settings"], {}, default_measure=side.get("default_measure"))
        if side.get("proposed_input", side["input"]) != side["input"]:
            print("  Ignoring proposed catalog input", side["proposed_input"])
        if "compare" in side["settings"]:
            print("  Pair order", " / ".join(f"{json.dumps(a)} vs {json.dumps(b)}"
                                            for a, b in side["settings"]["compare"]))
        if side.get("withheld_count"):
            print("  Hypothetical withdrawal · records withheld", side["withheld_count"])
        if side.get("sweep"):
            print("  Starting view before the additional single withdrawals.")
        if "excluded_records" in side:
            print("  Cases outside roster", side["outside_cases"], "· excluded observations", side["excluded_records"],
                  "· unknown membership", side["unknown_records"])
    if "edits" in report:
        show_edits(report["edits"])
    if "same" in report:
        changed = [k for k, same in report["same"].items() if not same]
        print("Changed", ", ".join(changed) or "no inputs or settings")
        if not report["same"]["question"] or not report["same"].get("measure", True):
            print("Check what each result means under its own question.")
    print("Distinct cases", table["size"], "· groups", table["total_groups"], "· each case counted once")
    selected = "selected" in table
    for group in table["groups"]:
        ids = group["ids"]
        print("Group", group["number"], "·", len(ids), "·", " → ".join(map(roster_label, group["readings"])))
        if selected:
            for key in ids:
                print("  --case=" + shlex.quote(key) if key.isprintable() else "  " + json.dumps(key))
        else:
            print(" ", json.dumps(ids[:3]) + (" …" if len(ids) > 3 else ""))
    if "saved" in report:
        saved = report["saved"]
        print("Saved", saved["name"], "· full answer · keep this pin separately", saved["sha256"])
        print("Continue with the two saved readings. Group numbers apply only to this result.")
        print(saved_comparison(report), "--case ID" if selected else "--members N")
    else:
        if not selected:
            print("Replace --roster with --members N for every ID in group N. Numbers apply only to this result.")
        print("Use --case ID instead to check one reading and its sources.")


def show_edits(edits):
    if "reminder" in edits:
        print(edits["reminder"])
    if "notice" in edits:
        print(edits["notice"])
        if "unrecognized" in edits:
            item = edits["unrecognized"]
            print("  Example", item["case"], item["id"], json.dumps(item["value"], ensure_ascii=False), "·", item["source"])
    else:
        print("Edited calculation fields", ", ".join(edits["calculation_fields"]))


def show_challenge(report):
    first, second = report["answers"]
    reading = report["proposal"]
    print("Replayed", first["name"], "· tested", second["name"], "with the same installed reader")
    print("Fixed input", first["input"], "·", reading["revision"])
    show_edits(report["edits"])
    if second["definition"].get("input", "default") != first["input"]:
        print("  Ignoring proposed catalog input", second["definition"].get("input", "default"))
    if reading.get("view", {}).get("without"):
        print("  Hypothetical · withheld from both", withdrawal_label(reading["view"]))
    if "impact" in reading:
        print("  Single withdrawals from the same inventory, each rule tries its own visible records.")
    for label, side, size in zip(("Left", "Right"), (first, second), report["comparison"]["sizes"]):
        show_question(label, side["definition"], side["arguments"])
        print(" ", size, "cases")
    if "unresolved_ids" in reading and reading["unresolved_ids"]:
        gaps = reading["unresolved_ids"]
        print("Unresolved under proposal", len(gaps), "·", ", ".join(gaps[:8]) + (" …" if len(gaps) > 8 else ""))
    print("Proposal result", reading["result_sha256"], "· no question installed")
    if "saved" in report:
        saved = report["saved"]
        print("Saved", saved["name"], "· full answer for", second["question"], "· keep this pin separately", saved["sha256"])
        option = " --inventory FILE" if saved["supplied_inventory"] else ""
        print("Replay with itl questions verify", saved["name"] + option)
        print(saved_comparison(report), "--roster")
        show_origin_hint(reading, saved["name"] + option)
        if reading.get("view", {}).get("without"):
            print("Test a return with itl questions recovery", saved["name"] + option, "--restore-each")


def show_crossed(report):
    study = report["crossed"]
    print("Both questions on both evidence views · calculated here with the installed reader")
    for label, answer, cell in zip(("Left", "Right"), report["answers"], study["cells"][::3]):
        show_question(label, answer["definition"], cell["arguments"])
        print(label, "evidence ·", answer["input"], "·", cell["revision"])
        if cell.get("view", {}).get("without"):
            print("  Hypothetical · withheld", withdrawal_label(cell["view"]))
    print(dict(frequency="Comparing outcome classes. Raw values can differ within a class.",
               support="Comparing support states and determined values.",
               patterns="Comparing agreement on shared ordered pairs. Raw readings can differ within a class.")[study["operation"]])
    for side, pairs in zip(("Left", "Right"), study["unpaired"]):
        for pair in pairs:
            print(side, "question only ·", " vs ".join(pair), "· no shared comparison")

    def state_label(value):
        if value is None:
            return "outside roster"
        if isinstance(value, dict):
            return value["state"] + " " + json.dumps(value["value"], ensure_ascii=False)
        return value

    focus = study["case"]
    if "expected_on_both" in study and study["cells"][0]["revision"] != study["cells"][2]["revision"]:
        summary = study["expected_on_both"]
        print("Expected on both inputs · left question", summary["left"], "· right question", summary["right"])
        if summary["left"]:
            print("Of the", summary["left"], "that met the left expectation twice, how many met the right one?")
            labels = dict(neither="unexpected twice", one="expected once and unexpected once", both="expected twice",
                          unresolved="unresolved on at least one input", outside="outside at least one roster")
            for key, label in labels.items():
                n = summary["among_left"][key]
                if n:
                    hint = " · try --case=" + shlex.quote(summary["examples"][key]) if focus is None else ""
                    print(" ", n, label + hint)

    def members(what, ids):
        note = ""
        if focus is not None:
            note = " · includes this case" if focus in ids else ""
        elif ids:
            note = " · " + ids[0] + (" …" if len(ids) > 1 else "")
        print(" ", what, str(len(ids)) + note)

    if focus is not None:
        print("Focused case", focus, "· counts cover the entire study")
    thresholds = study.get("thresholds")
    if thresholds:
        if "unavailable" in thresholds:
            show_thresholds(thresholds)
        else:
            for side, summary in zip(("left", "right"), thresholds["by_question"]):
                show_thresholds(summary, " on " + side + " evidence", focus)
            members("Saved tests agree but another combination differs", thresholds["masked"])
            print("Raw states and outcome labels")
    for table in study["tables"]:
        if table["pair"]:
            print(" vs ".join(table["pair"]))
        for cell, counts in zip(study["cells"], table["counts"]):
            population = cell.get("population", "registered")
            print(" ", cell["evidence"], "evidence ·", cell["question"], "question ·", cell["size"], population,
                  "·", ", ".join(f"{v} {k}" for k, v in counts.items()))
            if "repeats" in cell:
                show_repeats(cell["repeats"])
            if any(cell.get(k) for k in ("outside", "excluded", "unknown")):
                print("   Outside roster", cell["outside"], "cases · excluded observations", cell["excluded"],
                      "· unknown membership", cell["unknown"])
        members("Saved classifications match but another combination differs", table["masked"])
        members("Outside at least one roster", table["partial"])
        print("Changes among shared cases")
        for side, q in zip(("left", "right"), table["by_question"]):
            members("Switch question on " + side + " evidence", q)
        for side, e in zip(("left", "right"), table["by_evidence"]):
            members("Switch evidence under " + side + " question", e)
        patterns = table["patterns"]
        if focus is not None:
            patterns = [p for p in patterns if focus in p["ids"]]
        print("Left evidence [left, right question] | right evidence [left, right question]")
        for p in patterns[:8]:
            a, b, c, d = map(state_label, p["states"])
            suffix = ""
            if focus is None:
                n = len(p["ids"])
                suffix = f" · {n} including {p['ids'][0]}" if n > 1 else " · " + p["ids"][0]
            print(f"  {a}, {b} | {c}, {d}{suffix}")
        if len(patterns) > 8:
            print("  Showing 8 of", len(patterns), "patterns")
    for side, ids, cell in zip(("left", "right"), study.get("value_changes", []), study["cells"]):
        label = "agreement results" if "repeats" in cell else "measured values"
        members("Different " + label + " across evidence under " + side + " question", ids)
    if "breakdown" in study:
        for dim, fixed in (("by_question", "evidence"), ("by_evidence", "question")):
            for side, changes in zip(("left", "right"), study["breakdown"][dim]):
                if changes:
                    print("With", side, fixed, "fixed")
                    show_group_changes(changes)
    if "routes" in study:
        for dim, fixed in (("by_question", "evidence"), ("by_evidence", "question")):
            for side, delta in zip(("left", "right"), study["routes"][dim]):
                if delta is not None:
                    label = "Route changes with " + side + " " + fixed + " fixed"
                    if "unavailable" in delta:
                        print(" ", label, "·", delta["unavailable"])
                    else:
                        members(label, delta["cases"])
    if focus is not None:
        for cell, j in zip(study["cells"], (0, 1, 0, 1)):
            print(" ", cell["evidence"], "evidence ·", cell["question"], "question")
            show_reading(report["answers"][j], cell["case"], cell.get("sources"), cell.get("linked"),
                         cell.get("eligibility"))
            show_bounds(cell.get("threshold"))
            show_agreement(cell.get("agreement"))
            if "paths" in cell:
                show_routes(cell["paths"])
            for key, item in cell.get("citations", {}).items():
                print("   ", key, "·", item["source"], "·", json.dumps(item["value"], ensure_ascii=False))
            for key, source in cell.get("gap_sources", {}).items():
                print("   ", key, "·", source)
    else:
        print("Use --case ID for all four readings and their sources.")
    print("Use --json for all memberships and pins. Source truth and interpretation unchecked.")


_CHOICE_HINT = (
    'ITL reserves choice for whole choices. Matching previews cannot establish agreement.\n'
    'For ordinary labels, compare a dedicated field such as step. For whole choices, '
    'obtain the original from a producer that recorded choice_view="complete".'
)


def _paired_gap(slots, pair):
    """Distinguish a missing measured value from a missing or duplicate participant."""
    left, right = slots[pair["left"]], slots[pair["right"]]
    return len(left) == len(right) == 1 and ("gap" in left[0] or "gap" in right[0])


def _choice_slot_gap(spec, evidence, slots):
    return (slots is not None and spec["operation"] == "patterns" and spec["question"]["measure"] == "choice"
            and evidence.get("eligibility", "eligible") == "eligible"
            and any(_paired_gap(slots, dict(left=a, right=b)) for a, b in spec["compare"]))


def _choice_gap(measure, pairs, cases, side=None):
    """Use only the measured gaps available in this reading or comparison."""
    if measure != "choice":
        return False
    for pair in pairs:
        if side:
            pair = pair[side]
        if pair is None:
            continue
        for key in pair["unresolved_ids"]:
            slots = cases.get(key)
            if slots and side:
                slots = slots[side]
            if slots and _paired_gap(slots, pair):
                return True
    return False


def show_patterns(report):
    delta = report["comparison"]
    print("Measures", " → ".join(delta["measures"]))
    if "filters" in delta["same"]:
        for answer in report["answers"]:
            q = answer["definition"]["question"]
            print(" ", answer["name"], "· by", ", ".join(q["by"]), "· filters", json.dumps(q.get("where", {})))
            show_conditions(answer["definition"])
    if not delta["same"]["measure"]:
        print("Different measures · compare agreement within each reading. Raw values can mean different things.")

    def members(label, ids):
        if ids:
            print(" ", label, len(ids), "·", ", ".join(ids[:8]) + (" …" if len(ids) > 8 else ""))

    members("Roster added", delta["added"])
    members("Roster removed", delta["removed"])
    if "eligibility" in delta:
        for label, counts in zip(("Before", "After"), delta["eligibility"]["counts"]):
            print(label, end=" · ")
            show_eligibility(counts)
        for change in delta["eligibility"]["transitions"]:
            members("Eligibility " + change["before"] + " → " + change["after"], change["ids"])
        print("Agreement and resolution transitions cover cases eligible under both rules.")
    if delta["scope"]:
        print("Outside the counts · changed groups", ", ".join(delta["scope"]))
    for pair in delta["pairs"]:
        before, after = pair["before"], pair["after"]
        print(pair["left"], "vs", pair["right"], end=" · ")
        if before is None or after is None:
            p = before or after
            print("added pair" if before is None else "removed pair", "·", p["changed"], "differ ·",
                  p["same"], "agree ·", p["unresolved"], "unresolved")
            members("Disagreement", p["changed_ids"])
            continue
        print("disagree", before["changed"], "→", after["changed"], "· agree", before["same"], "→", after["same"],
              "· unresolved", before["unresolved"], "→", after["unresolved"])
        if not delta["same"]["measure"]:
            print("  Disagree under both measures", len(pair["both_different"]))
        for key, label in (("entered", "Newly eligible"), ("left_eligible", "No longer eligible")):
            for state, ids in pair.get(key, {}).items():
                members(label + " · " + state, ids)
        for key, label in (("became_different", "Agreement → disagreement"), ("became_equal", "Disagreement → agreement"),
                           ("gained", "Newly resolved"), ("lost", "Newly unresolved")):
            members(label, pair[key])
    if "case" in report:
        case = report["case"]
        show_case(report, case)
        cases = {case["id"]: case}
    else:
        cases = delta["details"]
        label = "Cases with different readings or membership"
        if "eligibility" in delta:
            label = "Cases with different readings, eligibility fields or membership"
        members(label, list(cases))
        print("Use --case ID for both readings, including unchanged cases.")
    if any(_choice_gap(measure, delta["pairs"], cases, side)
           for side, measure in zip(("before", "after"), delta["measures"])):
        print(_CHOICE_HINT)
    print("Use --json for all memberships. Source truth and interpretation unchecked.")


def show_references(data, *, sources=False):
    # Keep occurrence positions and point to the complete, ordered result.
    shown = 0
    for ref in data["references"][:6]:
        if sources:
            print(ref["id"], "·", ref["source"])
        for hit in ref["matches"][:4]:
            if sources:
                print(" ", hit["position"], *hit["link"])
            else:
                print(" ", ref["id"], f'link[{hit["position"]}]', *hit["link"])
            shown += 1
    if shown < data["occurrences"]:
        print("  Showing", shown, "of", data["occurrences"], "links. Use --json for all direct references.")


def show_lookup(report):
    data, scope = report["lookup"], report["scope"]
    item = data["observation"]
    local = scope["binding"] == "journal"
    saved = report.get("answer")
    if saved:
        print("Received answer" if saved["received"] else "Saved answer", saved["name"])
        show(saved["verified"])
    print(scope["project"], "· input", scope["input"], "· inventory", data["revision"])
    if local:
        print("Journal head", scope["source_id"])
    print(item, "·", data.get("source", "absent from inventory · named in a requirement"))
    if data["present"]:
        root = data["routes"]["nodes"][item]
        if root["mode"] in ("gap", "opaque"):
            print("Source boundary", root["mode"], root.get("gaps", {}))
    if "evidence" in data:
        print("Recorded evidence", json.dumps(data["evidence"], ensure_ascii=False))
    print("Direct links", data["occurrences"], "· referring records", len(data["references"]), "· positions start at 0")
    show_references(data)

    paths = {}
    for name, study in data["studies"].items():
        matches = study["matches"]
        print(name, "·", study.get("measure", study.get("group")), "·", study["title"])
        if saved:
            for field, label in (("rule", "Rule"), ("where", "Filter"), ("expected", "Expected")):
                if study.get(field):
                    print(" ", label, json.dumps(study[field], ensure_ascii=False))
            if "assumptions" in study:
                print(" ", study["assumptions"])
        if study.get("withheld_count"):
            print("  Hypothetical view ·", study["withheld_count"], "withheld ·", study["view_sha256"])
            print("  Links and paths describe the intact inventory. The rule uses only visible evidence.")
            if study["withheld_origins"]:
                print("  Withheld origins", ", ".join(study["withheld_origins"]))
            if study["withheld"]:
                print("  This record is withheld.")
        if "group_by" in study:
            print("  Grouped by", ", ".join(study["group_by"]))
        if "matches_rule" in study:
            print(" ", measure_label(dict(measure=study["measure"], matches=study["matches_rule"])))
            users = study.get("consulted_by", [])
            print("  Cases consulting this linked field", len(users), "·", ", ".join(users[:8]) or "none",
                  "…" if len(users) > 8 else "")
        if "repeats" in study or "same_as" in study:
            print(" ", measure_label(study))
        unit = "direct case or requirement matches" if study["operation"] == "support" else "matching records"
        print("  Roster size", study["roster_size"], "·", unit, str(len(matches)) + (" (first 8 shown)" if len(matches) > 8 else ""))
        if study.get("dependencies"):
            direct = {hit["case"] for hit in matches}
            links = [link for link in study["dependencies"] if link["id"] not in direct]
            if links:
                print("  Other records reached by a dependency path ·", len(links), "· no withdrawal inferred")
            for link in links[:4]:
                paths[link["id"]] = None
                print("   ", link["role"], link["id"] + (" · withheld" if link.get("withheld") else ""))
        if "declared_routes" in study:
            print("  Lookup follows all dependencies. The question separately checks", study["declared_routes"])
        if "counts" in study:
            print("  Whole roster ·", study["counts"])
        if "eligibility" in study:
            show_conditions(study)
            show_eligibility(study["eligibility"])
        for hit in matches[:8]:
            if "before" in hit:
                print(" ", hit["case"], "·", describe(hit["before"]))
                if "gap" not in hit:
                    print("    Case record itself ·", hit["source"])
                elif hit["gap"] is not None:
                    print("    Requirement already unresolved ·", hit["gap"])
                else:
                    print("    Without this input (hypothetical) ·", hit["change"], "·", describe(hit["without"]))
                    if hit["change"] == "gained":
                        print("    Losing evidence can hide a disagreement.")
                continue
            row = hit["record"]
            label = {"source": "record itself", "reached": "dependency", "unreached": "direct reference only",
                     "blocked": "direct link, path blocked"}[hit["path"]]
            value = row["gap"] if "gap" in row else json.dumps(row["value"], ensure_ascii=False)
            print(" ", hit["case"], "·", label, "·", row["id"], "·", value)
            if hit["path"] != "reached" or len(paths) >= 6:
                print("   ", data["routes"]["nodes"][row["id"]]["source"])
            show_match(row, study.get("linked"))
            if "declared_path" in hit:
                print("    Declared route ·", hit["declared_path"])
            if hit["path"] == "reached":
                paths[row["id"]] = None
            if "arm" in hit:
                print("   ", hit["arm"], "·", hit["occurrences"], "in slot ·",
                      ", ".join(f'{p["left"]}/{p["right"]} {p["state"]}' for p in hit["pairs"]))
                if hit["arm"] in study.get("when", {}):
                    show_context(row, study["when"][hit["arm"]], False)
            else:
                print("   ", describe(hit))
                if "repeats" in hit:
                    show_repeats(hit["repeats"])
                if "group" in hit:
                    print("    Group", hit.get("unassigned") or json.dumps(hit["group"], ensure_ascii=False))
                if local and "context" in row:
                    show_context(row, [k for k in ("pick", "alternative") if k in row["context"]], True)
        if matches or study.get("dependencies"):
            if study.get("consulted_by"):
                case = study["consulted_by"][0]
            elif matches:
                case = next((hit["case"] for hit in matches if hit.get("state") == "unexpected"), matches[0]["case"])
            else:
                case = study["dependencies"][0]["cases"][0]
            focus = "--case=" + shlex.quote(case)
            if not saved:
                target = " " + trace_options(scope) if local or name.startswith("global/") else " --input " + scope["input"]
                print("  Inspect with itl ask", name + target, focus)
            elif "legacy" not in saved["verified"]:
                print("  Inspect with itl questions challenge", saved_target(saved), "--template", focus)
                if not saved["received"]:
                    options = " --right-pin SHA256" if saved["verified"]["pinned"] else ""
                    if saved["supplied_inventory"]:
                        options += " --right-inventory FILE"
                    print("  To check for changed inputs, run itl questions compare EARLIER",
                          saved["name"] + options, focus, "--upstream")
    if paths:
        show_routes(route_detail(data["routes"], paths))
    if not data["studies"]:
        print("No maintained case studies on this input. Use --question SCOPE/NAME for a catalog definition.")
    if not saved:
        print("For an earlier reading use itl questions where", shlex.quote(item), "--answer NAME")
        print("Find saved names with itl questions private.")
    for name, reason in report["skipped"].items():
        print("Skipped", name, "·", reason)
    for error in report["errors"]:
        print(error, file=sys.stderr)
    print("Use --json for every match and link. A reference alone establishes neither delivery nor influence.")


def show_restorations(result):
    trials = result["trials"]
    print("Return one withheld record at a time. All other withdrawals stay in place.")
    print(len(trials), "records ·", sum(len(t["cases"]) for t in trials), "case and record pairs ·",
          len(result["roster"]), "of", result["total"], "cases use these records")
    print("Restored answers match the intact reading. Provisional gains lack that support.")
    if result["record"] is not None:
        trial, = trials
        key = trial["restore"]
        if not trial["cases"]:
            print(key, "· unused by the saved group")
            return
        if "gap" in trial:
            print(key, "· still a gap ·", trial["gap"], "·", result["gap_sources"].get(key, "no source"))
        else:
            print(key, "·", result["citations"][key]["source"], "·", trial["counts"])
        for hit in trial["cases"]:
            row = result["cases"][hit["case"]]
            print(hit["case"], "·", hit["change"], "·", row["current"]["source"])
            print("  Saved ·", describe(row["current"]))
            print("  After returning", key, "·", describe(hit["after"]))
            print("  Intact ·", describe(row["intact"]))
            show_citations(result, row["intact"])
        return

    unused = sum(not t["cases"] for t in trials)
    gaps = sum("gap" in t for t in trials)
    if unused or gaps:
        print(unused, "unused by this group ·", gaps, "still gaps on return")
    summary = result["summary"]
    print("Distinct cases across trials ·", summary["distinct_cases"])
    print("Most intact answers restored by one record", summary["most_restored"],
          "· records reaching it", len(summary["leaders"]))
    print("Records costing an answer", len(summary["with_loss"]), "· also restoring one", len(summary["mixed"]),
          "· records producing provisional gains", len(summary["with_provisional"]))
    examples = dict.fromkeys(summary["leaders"][:4] + summary["mixed"][:2] +
                             summary["with_loss"][:1] + summary["with_provisional"][:2])
    by_id = {t["restore"]: t for t in trials if t["restore"] in examples}
    for key in examples:
        print(" ", key, "·", result["citations"][key]["source"])
        for change in ("restored", "lost", "provisional"):
            keys = [hit["case"] for hit in by_id[key]["cases"] if hit["change"] == change]
            if keys:
                print("   ", change, len(keys), "·", ", ".join(keys[:8]) + (" …" if len(keys) > 8 else ""))
    print("Use --id ID for one return with reasons and sources, or --restore-each --json for every trial.")


def show_recovery(report):
    answer, result = report["answer"], report["recovery"]
    show(answer["verified"])
    show_question("Saved", answer["definition"], {})
    print("Hypothetical withdrawal", withdrawal_label(result["view"]), "· view", result["view_sha256"])
    print("Using the intact inventory, including withheld values. No records changed.")
    if answer["definition"]["rule"]["type"] != "all":
        print("In an initialized worktree, test completeness with the same withdrawal and a fresh private draft.")
        print("  itl questions fields", saved_target(answer, named=True),
              support_flag(answer["definition"]["group"]), "--complete --draft global/complete trial")
        print("  itl questions challenge", saved_target(answer), "--draft global/complete trial --save lists")
    if "trials" in result:
        show_restorations(result)
        return
    print(len(result["roster"]), "of", report["total"], "cases ·",
          " · ".join(f"{k.replace('_', ' ')} {v}" for k, v in result["counts"].items()))
    print("Minimum additional records per case, with all other withdrawals still in place.")
    keys = result["roster"]
    if len(keys) > 8:
        examples = {}
        for key in keys:
            examples.setdefault(result["cases"][key]["status"], key)
        keys = list(dict.fromkeys([*examples.values(), *keys[:8]]))[:8]
    for key in keys:
        row = result["cases"][key]
        intact, current = row["intact"], row["current"]
        print(key, "·", row["status"].replace("_", " "), "· minimum",
              row["minimum"] if row["minimum"] is not None else "unavailable")
        print("  Saved ·", describe({k: v for k, v in current.items() if k != "gaps"}))
        print("  Intact ·", describe(intact))
        if row["minimum"] is not None:
            print(" ", row["unit"], "· required", row["target"], "· already visible", row["have"])
            if row["restore"]:
                print("  One minimum set ·", ", ".join(row["restore"]))
                print("  Checked after restoring just this set ·", describe(row["after"]))
                options = row["options"]
                if len(options) > row["minimum"] or any(len(group) > 1 for group in options):
                    if row["minimum"] == 1 and sum(map(len, options)) <= 8:
                        others = [k for group in options for k in group if k != row["restore"][0]]
                        print("  Equally sufficient alone ·", ", ".join(others))
                    else:
                        print("  Alternatives in --json · take one ID per chosen group · groups needed", row["minimum"])
        elif row["status"] == "masked_conflict":
            print("  The withdrawal hid a conflict. The intact evidence does not support the saved conclusion.")
        if len(keys) == 1:
            print("  Case record", intact["source"])
            for item in intact["inputs"]:
                if item in intact["gaps"]:
                    print("  Gap", item, "·", intact["gaps"][item], "·", result["gap_sources"].get(item, "no source"))
                    continue
                ref = result["citations"][item]
                origin = origin_label(ref)
                print("  Withheld" if item in current["gaps"] else "  Visible", item, "·", ref["value"],
                      "·", ref["source"] + (" · origin " + origin if origin else ""))
    print("Use --case ID for one case with sources, or --json for the complete calculation.")
    print("Use --restore-each for the most answers restored by one record and any losses, or --id ID for one return.")


def show_preview(data):
    print(data["cases"], "observed cases · missing per arm", json.dumps(data["missing"]),
          "· excluded observations", data["excluded"], "· unknown keys or filters", data["unknown"])
    if "eligibility" in data:
        show_eligibility(data["eligibility"])
        print("Among eligible cases · missing per arm", json.dumps(data["eligible_missing"]))
    for key, note in data.get("project_notes", {}).items():
        print("Project note for", json.dumps(key), "·", note)
    if data["duplicates"]:
        print(data["duplicates"], "cases with duplicate readings. Check for another --by key or --where filter.")
        for field in data.get("distinct_fields", [])[:3]:
            print(" ", json.dumps(field), "distinguishes records in one duplicate case with a match on both arms.")
            if field.isprintable() and data["kind"].isprintable():
                key = shlex.quote(field)
                print("  Inspect --values", shlex.quote(data["kind"]), key, "then consider --where", key,
                      "JSON to keep one value or --by", key, "to keep separate cases.")
    if data["cases"] in data["missing"].values():
        print("One arm is absent throughout. Check the labels with --values KIND ARM_FIELD.")
        print("If a filter applies to one arm only, use --when ARM FIELD JSON in place of --where FIELD JSON.")


def fields_target(scope):
    if "answer" in scope:
        return saved_target(scope["answer"], named=True)
    return "--project " + scope["project"] + " --input " + scope["input"]


def draft_flag(scope):
    return "--draft SCOPE/NAME TRIAL" if "answer" in scope else "--draft NAME TRIAL"


def show_exploration(scope):
    if "answer" not in scope:
        return
    answer = scope["answer"]
    show(answer["verified"])
    if scope["binding"] == "journal":
        print("Saved journal head", scope["source_id"])
    else:
        print("For current field and group notes in the project checkout, run itl questions inspect --project",
              scope["project"])
        print("  Compare the configured pin for", scope["input"], "with", scope["expected"],
              "· notes are outside the saved answer")
    if scope.get("sweep"):
        print("Using the starting view before individual trials.")
    if scope.get("withheld"):
        print("Hypothetical view ·", scope["withheld"], "withheld ·", scope["view_sha256"])
        print("Only support groups are available. Value counts exclude withheld records.")
    else:
        print("Exploring the entire checked inventory, before question filters.")
    if "key" in answer:
        print("For a challenge keep the", answer["operation"], "case key", json.dumps(answer["key"]))
    if answer["operation"] in ("trace", "references", "overview"):
        print("See the original reading with itl questions verify", saved_target(answer), "--show")


def show_record(detail, scope):
    row = detail["record"]
    print(scope["project"], "· input", scope["input"], "· checked inventory", detail["revision"])
    print(json.dumps(row["id"]), "·", json.dumps(row["kind"]), "·", row["mode"], "·", json.dumps(row["source"]))
    for key, value in islice(row["facts"].items(), 32):
        text = encode(value).decode()
        print(" ", json.dumps(key), "·", text if len(text) <= 160 else "[long value · see --json]")
    for key, gap in islice(row["gaps"].items(), 12):
        print(" ", json.dumps(key), "· gap ·", json.dumps(gap))
    print(len(row["links"]), "direct links · positions start at 0")
    for i, link in enumerate(row["links"][:12]):
        parent = detail["sources"][link[1]]
        print(f"  link[{i}]", json.dumps(link), "·", parent["mode"], "·", json.dumps(parent["source"]))
    if len(row["facts"]) > 32 or len(row["gaps"]) > 12 or len(row["links"]) > 12:
        print("Showing at most 32 facts, 12 gaps and 12 links. Use --json for the full record.")
    print("Use --id with a linked record to inspect it. A citation alone does not establish source contents.")
    print("Use --values KIND FIELD for counts or --template KIND FIELD --expect JSON for a new question.")
    print("Add --where FIELD JSON to filter, --group-by FIELD to group and", draft_flag(scope), "to keep it.")


def show_values(report):
    scope, table = report["scope"], report["discovery"]
    print(scope["project"], "· input", scope["input"], "· checked inventory", table["revision"])
    print(json.dumps(table["kind"]), "·", table["records"], "observations · filters", json.dumps(table["where"]))
    print("Selected", table["selected"], "· excluded", table["excluded"], "· unknown filters", table["unknown"])
    values = table["values"]
    print(json.dumps(table["field"]), "·", len(values), "distinct values ·", table["gaps"], "selected without a value")
    if "project_note" in table:
        print("Project note ·", table["project_note"])
    for item in values[:12]:
        value = encode(item["value"]).decode()
        print(" ", value if len(value) <= 120 else "[long value · see --json]",
              "·", item["count"], "· first ID", json.dumps(item["first"]))
    if len(values) > 12:
        print("Showing the first 12 distinct values. Use --json for all values.")
    if table["first_gap"]:
        print("First gap", json.dumps(table["first_gap"]))
    print("""Use --where FIELD JSON to filter, e.g. --where stage '"test"'. For --pair use plain arm names.""")
    print("To select a whole case by one arm and keep its partner, use --when ARM FIELD JSON with --pair.")
    print("These are observation counts. Check the case key before comparing pairs.")


def support_flag(group):
    if not group.isprintable():
        return "[see --json]"
    return ("--support=" if group.startswith("-") else "--support ") + shlex.quote(group)


def show_plan(plan, scope):
    print("Support group", json.dumps(plan["group"]), "· checked inventory", plan["revision"])
    if "project_note" in plan:
        print("Project note ·", plan["project_note"])
    print(plan["cases"], "planned cases ·", plan["excluded"], "excluded ·", plan["empty"], "empty")
    widths = plan["widths"]
    if widths:
        print("IDs per case → case count ·", ", ".join(f'{r["inputs"]} → {r["cases"]}' for r in widths[:12]),
              "…" if len(widths) > 12 else "")
    print(plan["slots"], "slots ·", plan["distinct"], "distinct required IDs ·", plan["gaps"], "without values")
    if "withheld" in plan:
        print("Counted separately ·", plan["withheld"], "distinct required IDs withheld in this group")
    if gap := plan["first_gap"]:
        print("  First gap", json.dumps(gap["id"]), "in", json.dumps(gap["case"]), "·", json.dumps(gap["reason"]),
              "·", json.dumps(gap["source"]) if gap["source"] else "no record")
    print(plan["origins"], "distinct named origins among values ·", plan["unidentified"], "values without an origin")
    print("Values across all cases, counting each required ID once. No rule applied.")
    for item in plan["values"][:8]:
        value = encode(item["value"]).decode()
        print(" ", value if len(value) <= 100 else "[long value]", "·", item["count"], "IDs across the group")
    print("Use --json for all", len(plan["values"]), "distinct values with example IDs and cases.")
    print("Add --complete for every record, --agreement N for N origins with no conflict,")
    print("or --threshold N YES NO to count at least N votes for YES. Use exact string labels.")
    print("Name the two results with --outcomes MET BELOW to compare with an existing rule.")
    if len(plan["values"]) == 2 and plan["group"].isprintable():
        choices = [v["value"] for v in plan["values"]]
        if all(isinstance(v, str) and v.isprintable() and v.strip()
               and not v.startswith("-") and len(v) <= 50 for v in choices):
            print("To count", json.dumps(choices[0]), "per case, replace N with a positive integer in")
            print("  itl questions fields", fields_target(scope), support_flag(plan["group"]),
                  "--threshold N", shlex.join(choices), draft_flag(scope))
    print("Add", draft_flag(scope), "to save the question privately.")
    print("Choose a new question name." +
          (" Include its scope." if "answer" in scope else " Omit the project prefix."))
    print("To edit an existing question, use itl questions copy SCOPE/NAME TRIAL.")


def show_support_rule(review):
    rule = review["rule"]
    print("Question only · no cases evaluated yet.")
    print("Group", json.dumps(review["group"]), "· rule", json.dumps(rule))
    if "project_note" in review:
        print("Project note ·", review["project_note"])
    if rule["type"] == "threshold":
        if review["unseen"]:
            print("Check spelling · choices never observed", json.dumps(review["unseen"]))
        if review["unrecognized"]:
            print("Check the two choice labels.", review["unrecognized"], "values will count as gaps.")
            for example in review["examples"]:
                value = encode(example).decode()
                print("  Unrecognized", value if len(value) <= 100 else "[long value · inspect --support GROUP]")
    if rule["type"] == "agreement" and rule["minimum"] > review["origins"]:
        print("Too few named origins in this group for agreement anywhere. Check origin attribution.")
    elif review["maximum"] and rule.get("minimum", 0) > review["maximum"]:
        print("The minimum exceeds every case size. Check the group and rule before interpreting this result.")
    print("Review the group and assumptions. Add public examples before adoption.")


def show_fields(report):
    scope = report["scope"]
    print(scope["project"], "· input", scope["input"], "· checked inventory", scope["expected"])
    if "other_inputs" in scope:
        print("Other --input names ·", ", ".join(scope["other_inputs"]))
        print("If two inputs cover the same kinds of records, repeat --by for the fields that identify one case.")
        print("Save one answer per input. Use itl questions compare LEFT RIGHT --cross to test both questions on both inputs.")
    print("Field counts cover non-null values and recorded gaps, before applying any question.")
    cases = report["fields"].get("case", {}) if scope["binding"] != "journal" else {}
    if cases.get("support_groups"):
        print("Inspect planned evidence with --support GROUP (can reveal private values and IDs).")
        for group, stats in cases["support_groups"].items():
            if stats["records"] != cases["records"]:
                print(" ", json.dumps(group), "· unavailable · named on", stats["records"], "of", cases["records"], "cases")
            else:
                print(" ", support_flag(group), "· named on all", cases["records"], "cases")
            if "project_note" in stats:
                print("    Project note ·", stats["project_note"])
        print("Inspect --support GROUP first. Choose ONE rule for a draft.")
        print("Use --complete for every ID or --agreement N for N origins with no conflicting value.")
        print("For a count per case, add --threshold N YES NO", draft_flag(scope))
        print("YES and NO are the two exact values, e.g. --threshold 2 accept reject. Count the first value.")
        if scope.get("withheld"):
            return
        if "answer" in scope and scope["answer"]["operation"] == "support" and "legacy" not in scope["answer"]["verified"]:
            print("Group single withdrawals with itl questions impact", saved_target(scope["answer"]),
                  "--group-by FIELD or --by-link RELATION. Choose from the case fields and links below.")
        print("Use --matches only for a single link per observation.")
    print("Inspect one observation and its direct sources with --id RECORD (can reveal private fields).")
    for kind, data in report["fields"].items():
        print(json.dumps(kind), "·", data["records"], "record" if data["records"] == 1 else "records")
        for key, stats in data["fields"].items():
            print(" ", json.dumps(key), "·", stats["present"], "present ·", stats["gaps"], "gaps")
            if "project_note" in stats:
                print("    Project note ·", stats["project_note"])
        for group in data["links"]:
            label = group["label"]
            print("  --matches", group["relation"], shlex.quote(label) if label.isprintable() else "[see --json]",
                  "FIELD ·", group["occurrences"],
                  "occurrences in", group["records"], "records ·", group["multiple"], "with multiple matches")
    print("Compare two fields on the same record with --template KIND FIELD --same-as OTHER_FIELD.")
    if cases.get("support_groups"):
        print("For other observations use --template KIND FIELD or --values KIND FIELD.")
        print("Add", draft_flag(scope), "to start privately.")
        return
    print("Inspect one field with --values KIND FIELD (can reveal private values and IDs).")
    print("Compare two arms with --template KIND FIELD --by KEY --pair ARM_FIELD LEFT RIGHT [--also FIELD].")
    print("FIELD is the outcome to compare. Check exact arm names with --values KIND ARM_FIELD.")
    print("Example · --template job passed --by task --pair trial before after --when before cached true")
    print("Repeat --by for a combined case key. Use plain arm names and JSON filters, e.g. --where stage '\"test\"'.")
    print("Keep the partner with --when ARM FIELD JSON. To select by a measured outcome, put that arm first.")
    print("Count outcomes with --template KIND FIELD --expect JSON. Add --by KEY for each field identifying a case.")
    print("Test agreement across all records per case with --template KIND FIELD --by KEY --repeats.")
    print("To compare values, use --template KIND FIELD with a --matches line above. Replace its FIELD with"
          " the field on the earlier record.")
    print("Filter with --where FIELD JSON and group with --group-by FIELD. Repeat for multiple fields.")
    print("Add", draft_flag(scope), "to start privately, even with an empty catalog.")
    print("Keep private labels and values out of shared declarations. No source truth or influence checked.")


def show_private(report):
    print("Private to this worktree · saved labels only · no answers replayed")
    if "omitted" in report:
        print("By file modification time · omitted", report["omitted"], "older answers")
    for row in report["drafts"]:
        print("Draft", row["question"], "--draft", row["draft"], "·", json.dumps(row["title"]))
        print(" ", row["file"])
    taken = {r["draft"] for r in report["drafts"]}
    trial = "revisit"
    for i in range(2, len(taken) + 2):
        if trial not in taken:
            break
        trial = f"revisit-{i}"
    for row in report["answers"]:
        source = ("journal " + row["journal_head"][:12] if "journal_head" in row
                  else row["project"] + " --input " + row["input"])
        labels = [source, row["question"], row["operation"]]
        if "measure" in row:
            labels.insert(0, "measure " + json.dumps(row["measure"]))
        if "same_as" in row:
            labels.insert(1, "same as " + json.dumps(row["same_as"]))
        if "rule" in row:
            labels.append(row["rule"])
        for key, option in row["options"].items():
            label = "--" + key.replace("_", "-")
            if isinstance(option, dict):
                label += " " + json.dumps(option["first"])
                if option["count"] > 1:
                    label += f' (+{option["count"] - 1})'
            elif option is not True:
                label += " " + json.dumps(option)
            labels.append(label)
        if "draft" in row:
            labels.append("draft " + row["draft"] + " (" + row["draft_status"] + ")")
        if "challenge_sha256" in row:
            labels.append("challenge of " + row["challenge_sha256"][:12])
        if "inventory_answer_sha256" in row:
            labels.append("input from answer " + row["inventory_answer_sha256"][:12])
        print("Answer", row["name"], "·", " · ".join(labels))
        print(" ", json.dumps(row["title"]), "· inventory", row["revision"][:12])
        if row["operation"] in ("patterns", "frequency", "support"):
            print("  itl questions resume", row["name"], "--draft", trial)
        if row["operation"] == "support":
            print("  itl questions impact", row["name"], "[--id ID | [--by-origin] [--case ID]]")
            if "without" in row["options"] or "without_origin" in row["options"]:
                print("  itl questions recovery", row["name"], "--restore-each")
    for error in report["errors"]:
        print(error, file=sys.stderr)
    if not report["answers"] and not report["drafts"]:
        print("No readable private work here. Use itl ask SCOPE/NAME --save NAME to save an answer.")
    if report["answers"]:
        print("Recheck with itl questions verify NAME --show. Keep an independent answer pin for --pin.")
        print("To copy just the saved answer for review use itl questions verify NAME --export FILE.")
        if len(report["answers"]) > 1:
            print("Find cases with changed inputs using itl questions compare LEFT RIGHT --upstream.")
        print("Find references in a saved study with itl questions where ID --answer NAME.")
        print("Explore the original input with itl questions fields --answer NAME.")
        print("Ask a separate question with itl ask SCOPE/NAME --answer NAME.")
        if sum(a["operation"] == "support" for a in report["answers"]) >= 2:
            print("Compare further losses with itl questions compare LEFT RIGHT --withdraw-each or --id ID.")
        print("Resume creates a new private draft. Choose a fresh lowercase name after --draft.")
        if report["drafts"]:
            print("Test a draft on the saved view with itl questions challenge NAME --draft SCOPE/NAME TRIAL --save NEW.")
            print("If the input moved, add --inventory FILE for the original evidence.")


def show_resumed(report):
    check = report["resumed"]
    show(check)
    print("New private draft", report["created"])
    print("Review the title, assumptions and examples. Calculation overrides are now in the declaration.")
    question, trial = report["question"], report["draft"]
    if report["received"] or question != check["question"]:
        print("Check the input name, roster, fields and any comparison pairs against the destination project.")
    if report["previous_view"]:
        print("No hypothetical view carried over. Previous options",
              ", ".join("--" + k.replace("_", "-") for k in report["previous_view"]))
    if report["previous_input"] != report["input"]:
        print("Earlier input", report["previous_input"], "· draft selects", report["input"])
    target = []
    if question.startswith("global/"):
        if report["received"]:
            target = ["--project", "PROJECT"]
        else:
            target = ["--local"] if report["journal"] else ["--project", check["project"]]
    print("Try on current evidence with a fresh save name")
    print("  itl ask", question, "--draft", trial, *target, "--save next")
    if question.split("/")[0] in ("global", check["project"]):
        base = replay_options(report["name"], received=report["received"], pinned=check["pinned"],
                              inventory=report["supplied_inventory"])
        print("Keep the old view with itl questions challenge", base, "--draft", question, trial, "--save alternative")
    if report["name"] and question == check["question"]:
        option = " --left-pin SHA256" if check["pinned"] else ""
        if report["supplied_inventory"]:
            option += " --left-inventory FILE"
        print("  itl questions compare", report["name"], "next" + option)
    print("Review the proposed change with itl questions diff", question, trial)


def show_notes(item):
    groups, fields = item.get("group_notes"), item.get("field_notes")
    if not groups and not fields:
        return
    print("  Current manifest notes · configured inventory pin", item["expected"] or "none")
    for group, text in (groups or {}).items():
        print("   Group", json.dumps(group), "·", text)
    for kind, notes in (fields or {}).items():
        for field, text in notes.items():
            print("   Field", json.dumps(kind), json.dumps(field), "·", text)


def here(root, path):
    """A path of the worktree as text shows it: one that opens from where the command runs."""
    return os.path.relpath(Path(root) / path) if root else path


def show_requested(report, root):
    """Only print the checked cases. A missing side is different from an unresolved reading."""
    first = True
    choice_gap = False
    if "verification" in report:
        show(report["verification"], root=root)
    else:
        for label, answer in zip(("Before", "After"), report["answers"]):
            print(label, answer["name"], "·", answer["question"], "·", answer["input"])
            show(answer["verified"], root=root)
            show_question(label, answer["definition"], {})
    for key, item in report["readings"].items():
        if item is None:
            print(key, "· unavailable · outside the saved roster" if "verification" in report
                  else "· unavailable · outside both rosters")
        elif "verification" in report:
            show_verified_case(dict(report, readings={key: item}), heading=first, choice_tip=False)
            first = False
            choice_gap |= _choice_slot_gap(report["settings"], item, item["case"])
        else:
            answers = [dict(answer, **item["evidence"][side])
                       for side, answer in zip(("before", "after"), report["answers"])]
            show_case(dict(answers=answers), item, tips=False)
            choice_gap |= any(_choice_slot_gap(a["definition"], a, item[side])
                              for a, side in zip(answers, ("before", "after")))
    if choice_gap:
        print(_CHOICE_HINT)
    if any(item and "upstream" in item for item in report["readings"].values()):
        print("Check the producer's source list and links for omitted inputs.")
        print("For changed values use --upstream --case ID --values-for RECORD separately.")
    print("Use --json for the requested cases and pins. Source truth and interpretation unchecked.")


def show(report, *, root=None, replayed=False):
    if "readings" in report and "unavailable" in report:
        show_requested(report, root)
        return
    if "roster" in report:
        show_roster(report)
        return
    if "example_file" in report:
        name = report["question"]
        print(name, "·", "private draft " + report["draft"] if report["draft"] else "maintained question",
              "·", here(root, report["example_file"]))
        print("Fixture", report["project"], report["input"], report["inventory_sha256"])
        if report["default_input"] != report["input"]:
            print("The question normally uses", report["default_input"])
        if report["view"]:
            print("Hypothetical withdrawal", json.dumps(report["view"]))
        for item in report["results"]:
            print(item["case"], "·", item["status"])
            if item["status"] != "ok":
                print("  expected", json.dumps(item["expected"]))
                print("  actual", json.dumps(item["actual"]) if item["actual"] is not None else "outside roster")
            else:
                case = item["actual"]
                if "pairs" in case:
                    print(" ", case["eligibility"], *(" · " + a + " → " + b + " " + state
                                                       for a, b, state in case["pairs"]))
                else:
                    print(" ", describe(case))
        print("Only these examples checked · original sources and interpretation unchecked")
        return
    if "drafts" in report:
        show_private(report)
        return
    if "resumed" in report:
        show_resumed(report)
        return
    if "scope" in report:
        show_exploration(report["scope"])
    if "detail" in report:
        show_record(report["detail"], report["scope"])
        return
    if "created" in report:
        scope = report["scope"]
        source = " --local --at " + scope["source_id"] if scope["binding"] == "journal" else ""
        print("Private draft", report["created"])
        if "support" in report:
            show_support_rule(report["support"])
        elif "preview" in report:
            show_preview(report["preview"])
            print("Review question.by, arms and filters. Use --also FIELD when creating a pair to enable --measure FIELD.")
        else:
            print("Use question.where for filters. Set context and group_by to lists of fields for a breakdown.")
        if "answer" in scope:
            if scope["answer"]["comparable"]:
                print("Try itl questions challenge", saved_target(scope["answer"]),
                      "--draft", report["question"], report["trial"], "--save alternative")
            else:
                print("This is a separate question. A challenge needs a compatible operation and case key.")
            print("Ask on the original input with itl ask", report["question"], "--draft", report["trial"],
                  fields_target(scope), "--save fresh")
        else:
            print("Try itl ask", report["question"] + source, "--draft", report["trial"], "--save first")
        if "other_inputs" in scope:
            print("Check for matching cases with itl questions fields --project", scope["project"],
                  "--input", scope["other_inputs"][0])
            print("Ask with --input NAME --save second, then try itl questions compare first second.")
        print("Review a new declaration with itl questions diff", report["question"], report["trial"])
        if scope["binding"] == "fixture" and "answer" not in scope:
            print("Add --check CASE for each public example. This proposes separate checks even if examples is empty.")
        else:
            print("Review assumptions and add approved case IDs to examples in the draft before sharing.")
        return
    if "discovery" in report:
        show_values(report)
        return
    if "support" in report:
        show_plan(report["support"], report["scope"])
        return
    if "fields" in report:
        show_fields(report)
        return
    if "recovery" in report:
        show_recovery(report)
        return
    if "answer" in report and ("impact" in report or "origin_impact" in report or "matches" in report):
        show_saved_impact(report)
        return
    if "lookup" in report:
        show_lookup(report)
        return
    if "verification" in report:
        show(report["verification"], root=root)
        if "readings" in report:
            show_verified_case(report)
            return
        print(report["definition"])
        show(report["report"], root=root, replayed=True)
        if report["report"]["operation"] in ("frequency", "patterns", "support") and "legacy" not in report["verification"]:
            print("Try itl questions challenge with the same answer and --template, then --with QUESTION.json.")
            print("In a worktree, use --draft SCOPE/NAME TRIAL --save NEW to keep the alternative.")
            if report["report"]["operation"] == "support":
                print("Use itl questions impact with the same answer to test one further loss at a time.")
        return
    if "comparison" in report or "crossed" in report:
        delta = report.get("comparison")
        if delta and not any(k in report for k in ("case", "trial", "upstream", "saved")):
            print("Use --roster for cases grouped by both readings, including reasons.")
        if "proposal" in report:
            show_challenge(report)
        else:
            sizes = ["· roster sizes", *delta["sizes"]] if delta else []
            print("Replayed", *(a["name"] for a in report["answers"]), *sizes)
            print("Left", report["answers"][0]["question"], "· right", report["answers"][1]["question"])
        for i, answer in enumerate(report["answers"]):
            if "verified" not in answer:
                continue
            if "journal_head" in answer:
                print(answer["name"], "· journal head", answer["journal_head"])
            if answer["verified"]["pinned"]:
                print(answer["name"], "· answer pin matched")
            reference = answer["verified"].get("challenge_sha256")
            if reference:
                other = report["answers"][1 - i]
                if other.get("verified", {}).get("sha256") == reference:
                    print(answer["name"], "· challenge reference matches", other["name"])
                else:
                    print(answer["name"], "· challenged answer reference", reference)
            if not answer["verified"]["same_implementation"]:
                print(answer["name"], "· replayed with a different implementation")
            if "legacy" in answer["verified"]:
                print(answer["name"], "·", answer["verified"]["legacy"])
        first, second = report["answers"]
        if first["definition"].get("group") != second["definition"].get("group"):
            print("For current group notes in the project checkout, run itl questions inspect --project",
                  first["project"])
        if "crossed" in report:
            show_crossed(report)
            return
        if "views" in delta and "proposal" not in report:
            left, right = delta["views"]
            if left != right:
                for label, view in zip(("Left", "Right"), delta["views"]):
                    print(label, "· withheld", withdrawal_label(view) if view["without"] else "none")
            elif left["without"]:
                print("Still withheld in both ·", withdrawal_label(left))
        if "trial" in report:
            trial = report["trial"]
            print("Hypothetical withdrawal", trial["without"], "·", trial["source"])
            for item in trial["cases"]:
                print(item["case"])
                for side, reading in zip(("Left", "Right"), item["readings"]):
                    after = reading["after"]
                    print(" ", side, reading["question"], "·", describe(reading["before"]), "→",
                          describe(after) if after else "untested in this view")
            print("Each reading starts at its own baseline. Source truth and interpretation unchecked.")
            return
        fixed = delta["same"]
        if "without_origin" in fixed and "proposal" not in report:
            if fixed["without_origin"] and not fixed["withdrawal"]:
                print("Same origins, different ordered list of evidence IDs.")
        labels = {"withdrawal": "withheld IDs", "without_origin": "selected origins"}
        if "proposal" in report or "settings" in delta:
            labels["question"] = "declaration"
        changed = [labels.get(k, k) for k, v in fixed.items() if not v]
        print("Changed", ", ".join(changed) or "no inputs or settings")
        settings = delta.get("settings")
        if settings and not settings["calculation_fields"] and not fixed["question"]:
            print("Same settings for case readings after applying overrides. The declarations differ.")
        if (settings and settings["calculation_fields"] and "impact" not in delta
                and all("legacy" not in a["verified"] for a in report["answers"])
                and (not fixed["inventory"] or not fixed.get("withdrawal", True))):
            print("Try --cross to run each question on both evidence views.")
        if "routes" in delta:
            route_comparison(delta["routes"])
        if "upstream" in report:
            show_scan(report["upstream"])
        elif (not fixed["inventory"] or not fixed.get("withdrawal", True)) and "proposal" not in report:
            if "case" not in report:
                print("Try --upstream to find cases with changed inputs, even when readings agree.")
            elif "upstream" not in report["case"]:
                print("Try --upstream to check the recorded inputs behind both readings.")
        if "pairs" in delta:
            show_patterns(report)
            return
        tests = delta.get("thresholds")
        if tests:
            if "case" not in report:
                show_thresholds(tests)
                print("Raw states and outcome labels")
            elif "unavailable" in tests:
                show_thresholds(tests)
        if "case" in report:
            show_case(report, report["case"])
            print("Source truth and interpretation unchecked.")
            return
        if "flagged" in delta:
            show_frequency_comparison(delta)
            return
        print("Answerable under both", len(delta["both"]), "· neither", len(delta["neither"]),
              "· gained", len(delta["gained"]), "· lost", len(delta["lost"]))
        if (delta["gained"] and fixed["question"] and fixed["inventory"]
                and not delta["views"][0]["without"] and delta["views"][1]["without"]
                and report["answers"][1]["definition"]["rule"]["type"] == "agreement"):
            print("A gain after withdrawal can mean a conflict was hidden. Try --case", delta["gained"][0])
        if delta["different_values"]:
            print("Different values among cases answerable under both", len(delta["different_values"]),
                  "· try --case", delta["different_values"][0])
        print("Roster added", len(delta["added"]), "· removed", len(delta["removed"]),
              "· state or value changed", len(delta["changed"]), "· unchanged", len(delta["unchanged"]))
        show_uncertainty(delta)
        if "impact" in delta:
            show_joint(delta["impact"])
            if "trials" in delta["impact"] or "by_view" in delta["impact"]:
                print("Source truth and interpretation unchecked.")
                return
        elif fixed["inventory"] and fixed["population"] and "proposal" not in report:
            print("To compare further losses, add --withdraw-each or --id ID.")
        priority = dict.fromkeys(delta["lost"] + delta["gained"] + delta["changed"] + list(delta["details"]))
        for k in list(priority)[:10]:
            pair = delta["details"][k]
            print(k, "·", describe(pair["before"]), "→", describe(pair["after"]))
        print("Use --json for every difference and both definitions. Source truth and interpretation unchecked.")
        return
    if "catalog" in report:
        print("Find your drafts and saved answers with itl questions private.")
        if report["guide"]:
            print("This project's guide is", here(root, report["guide"]))
        if report["catalog"]:
            print("Run itl ask SCOPE/NAME. For a shared question add --project PROJECT or --local.")
        for key, value in report.get("paths", {}).items():
            print(key, value or "unavailable")
        for key, value in report.get("implementation", {}).items():
            print(key, value)
        for project, item in report["inputs"].items():
            source = here(root, item["file"]) if "file" in item else item["source_id"]
            print(project, "· --input", item["input"], "·", item["binding"], item.get("reason", source))
            show_notes(item)
        for q in report["catalog"]:
            print(f"{q['id']} · {q['operation']} · input {q['input']} · {q['title']}\n  {here(root, q['file'])}")
            for project in q.get("example_projects", ()):
                target = " --project " + project if q["scope"] == "global" else ""
                print("  Test examples with itl questions check", q["id"] + target)
        if not report["catalog"]:
            print("No questions here yet. For your recorded runs try itl init --history.")
        elif any(q["id"] == "global/outcomes" for q in report["catalog"]):
            print("For your recorded runs try itl ask global/outcomes --local.")
            print("Have an invocation ID? Run itl questions where ID --local from here.")
        if report["projects"]:
            name = report["filter"] or report["projects"][0]
            print("Explore a checked input with itl questions fields --project", name)
            print("For another inventory add --input NAME. Choose --template or --support and add --draft to start privately.")
            print("Find a record across studies with itl questions where ID --project NAME [--input NAME].")
        print("Received an answer? Try itl questions fields --file ANSWER --pin SHA256 --inventory FILE.")
        for error in report["errors"]:
            print(error, file=sys.stderr)
        return
    if "checks" in report:
        print(report["question"], report["project"], "replayed", report["result_sha256"])
        if "legacy" in report:
            print(report["legacy"])
        print("Answer pin", "matched" if report["pinned"] else "not supplied",
              "· same implementation", report["same_implementation"])
        if "challenge_sha256" in report:
            print("Challenged answer", report["challenge_sha256"], "· reference only, replay it separately")
        if "inventory_answer_sha256" in report:
            print("Input from answer", report["inventory_answer_sha256"], "· reference only, replay it separately")
        if "journal_head" in report:
            print("Local journal projection matched at", report["journal_head"], "· interpretation unassessed")
        else:
            print("Original sources unchecked · interpretation unassessed")
        if "exported" in report:
            print("Copied the full saved answer ·", report["exported"]["bytes"], "bytes · review for private data")
            print("Keep the answer pin separately", report["sha256"])
            print("Replay needs separate access to the intact inventory", report["revision"])
            if report["exported"]["withdrawal"]:
                print("The withdrawal is hypothetical. A reader with the inventory can inspect withheld values.")
            print("itl questions verify --file ANSWER --pin", report["sha256"], "--inventory FILE --show")
        return
    target = None
    earlier = report.get("input_answer")
    if earlier:
        target = saved_target(earlier, named=True)
        show(earlier["verified"], root=root)
        print("New question on the original input before filters · separate from the earlier result")
    if report["origin"] == "draft":
        print(report["question"], "· private draft", report["draft"], report["definition_sha256"])
        if "maintained_sha256" in report:
            print("Maintained definition", here(root, report["file"]), report["maintained_sha256"])
        else:
            print("Proposed path", here(root, report["file"]), "· no maintained definition cited")
    else:
        print(report["question"], "· definition", here(root, report["file"]), report["definition_sha256"])
    for r in report["results"]:
        if r.get("binding") == "journal":
            print("Journal head", r["source_id"], "· inventory", r["expected"])
        elif r["expected"] is not None:
            print(r["project"], "· input", r.get("input", "default"), "·", r["status"], "·", r["expected"])
        else:
            print(r["project"], "· input", r.get("input", "default"), "·", r["status"])
        if r["status"] != "ok":
            print(r["error"])
        elif "distribution" in r:
            show_frequency(r, report.get("focus"), replayed=replayed, target=target)
            if (not replayed and not earlier and report["origin"] == "draft" and r["binding"] == "fixture"
                    and not report.get("focus") and not r["arguments"]):
                suggest_examples(report, r)
        elif "view" in r:
            show_support(r, report.get("focus"))
        elif "records" in r:
            print(r["records"], "observations", r["kinds"], "· rows with gaps", len(r["gaps"]))
        elif "references" in r:
            print(r["observation"], "·", r["source"])
            print(r["occurrences"], "links from", len(r["references"]), "records · positions start at 0")
            show_references(r, sources=True)
            print("A recorded reference alone does not establish use or delivery.")
            if target:
                print("Inspect a record with itl questions fields", target, "--id ID")
            elif not replayed:
                print("Find matching questions with itl questions where ID", trace_options(r))
        elif "path" in r:
            print(r["observation"], "·", r["source"])
            print("Recorded ancestry including target", ", ".join(r["path"]))
            print("Direct links", r["links"])
            if "added_links" in r:
                print("Added vs", r["against"], r["added_links"], "· removed", r["removed_links"])
            print("Capture", r["capture"] or "unknown", "·", r["preview"]["reason"])
            print("Gaps", r["gaps"] or "none recorded", "· delivery and influence unknown")
        else:
            print(len(r["roster"]), r["population"], "cases · measure", r["measure"], "from", r["origins"]["measure"])
            if "selection" in r:
                q = r["selection"]
                print("By", ", ".join(q["by"]), "· arms from", q["arm"], "· filters", json.dumps(q["where"]))
                print(r["assumptions"])
            if "eligibility" in r:
                show_conditions(r)
                show_eligibility(r["eligibility"]["counts"])
                for state in ("unknown", "excluded"):
                    key = next((k for k in r["roster"] if r["eligibility"]["states"][k] == state), None)
                    if key is not None:
                        print("  Eligibility", state, "· try --case", shlex.quote(key))
            if "default_measure" in r:
                print("Comparing measures on this inventory · default", r["default_measure"], "· chosen", r["measure"])
            for pair in r["pairs"]:
                print(pair["left"], "vs", pair["right"], "·", pair["changed"], "changed ·",
                      pair["same"], "same ·", pair["unresolved"], "unresolved")
                for field, label in (("changed_ids", "Changed"), ("unresolved_ids", "Unresolved"),
                                     ("gained_changed_ids", "Disagree only with chosen measure"),
                                     ("lost_changed_ids", "Disagree only with default measure")):
                    if pair.get(field):
                        ids = pair[field]
                        suffix = f" (showing 8 of {len(ids)})" if len(ids) > 8 else ""
                        print(" ", label, ", ".join(ids[:8]) + suffix)
            focus = report.get("focus")
            cases = r["cases"] if focus is None else {focus: r["cases"][focus]}
            if _choice_gap(r["measure"], r["pairs"], cases):
                print(_CHOICE_HINT)
            if "citation" in report:
                key = report["citation"]["case"]
                if "selection" in r:
                    print(key, "· use --case", shlex.quote(key), "to focus on this case")
                else:
                    print(key, "· trace a record with itl ask global/trace", target or trace_options(r), "--id ID")
                show_slots(r["arms"], r["cases"][key], report["citation"]["sources"],
                           r["eligibility"]["states"][key] if "eligibility" in r else None)
            if r["example_order"]:
                print("Examples in order", " | ".join(r["arms"]))
            for case in r["example_order"]:
                if case in r["examples"]:
                    label = " · " + r["eligibility"]["states"][case] if "eligibility" in r else ""
                    print(case + label, " | ".join("unresolved" if v is None else json.dumps(v, ensure_ascii=False)
                                           for v in r["examples"][case]))
            print("Excluded observations", len(r["excluded"]), "· unknown keys", len(r["unknown"]))
            print("Use --json for every case and gap. No causal conclusion follows.")
            print("Available measures", ", ".join(report["measures"]), "· try --measure NAME" if len(report["measures"]) > 1
                  else "· add a field to measures in a private draft to compare another outcome")
            if "routes" not in r:
                print("Save with --save NAME and compare two readings with itl questions compare LEFT RIGHT.")
        if "routes" in r:
            routes = r["routes"]
            route_summary(routes)
            focus = report.get("focus")
            if focus is None:
                samples = r.get("unexpected_ids", [])[:1] + r["example_order"] + r["roster"]
                focus = next((key for key in samples if key in r["cases"]), None)
            if focus:
                print("Witnesses for", focus, "· use --case ID for another case")
                show_routes(route_detail(routes, (item["id"] for item in case_records(r, focus))))
    if "saved" in report:
        inventory = " --inventory FILE" if earlier and earlier["supplied_inventory"] else ""
        if "roster" in report["results"][0]:
            print("Find cases by result or reason with itl questions verify", report["saved"]["name"] + inventory, "--roster")
        if target:
            print("Replay with itl questions verify", report["saved"]["name"] + inventory, "--show")
        show_origin_hint(report["results"][0], report["saved"]["name"] + inventory)
        if "linked" in report["results"][0]:
            print("Try itl questions challenge", report["saved"]["name"] + inventory, "--template to edit this comparison.")
        print("Saved", report["saved"]["name"], "· keep this pin separately", report["saved"]["sha256"])


def show_replay_options(args, report):
    if args.export or args.case_ids:
        return  # Exports and focused batches already printed their follow-up.
    verification = report.get("verification", report)
    operation = verification["operation"]
    if operation == "support" and "legacy" not in verification:
        target = replay_options(args.name, received=args.file, pinned=args.pin, inventory=args.inventory)
        focus = " --case=" + shlex.quote(args.case) if args.case is not None else ""
        if verification["attributed"]:
            print("Test losing a whole source with itl questions impact", target, "--by-origin" + focus)
        else:
            print("Test losing one record at a time with itl questions impact", target + focus)
    if args.case is not None:
        print("Follow a record with", lookup_hint(args))
        return
    if not args.show:
        print("Add --show for the original question and its answer.")
    if operation in ("frequency", "patterns", "support"):
        print("Use --roster to find cases by result or reason, then --members N to list a whole group.")
        print("Use --case ID for one cited reading." +
              (" A measure override also shows the default." if operation == "patterns" else ""))
        print("Follow a record with", lookup_hint(args))
    if args.name:
        print("Add --export FILE to copy the full answer for review. The inventory stays separate.")
    print("Explore the checked input with itl questions fields", answer_target(args))
    print("Add --id RECORD for values and direct sources." +
          (" With withdrawals, use --support GROUP instead." if operation == "support" else ""))
    print("In a worktree, ask another question with itl ask SCOPE/NAME", answer_target(args),
          "[--draft TRIAL] --save NEW")
