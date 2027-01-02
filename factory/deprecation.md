# Deprecation and visibility

Before editing a file or proposing a new one, ask what belongs there. To plan a migration, look up the old entry point.

```sh
python3 factory test escapes llm-dlc/tools/doc_links.py
python3 factory change explain llm-dlc/tools/doc_links.py
python3 factory change callers llm-dlc/tools/brief_queue.py --json
```

All three commands accept repository-relative paths. The first includes relevant advice with earlier defects.
`explain` also works on proposed paths, including inherited folder and area rules. A forwarding header can
suggest a destination without imposing a restriction. The queries use the jj snapshot, or HEAD in a plain Git clone.
Use `--full` for all lines or `--json` for the revision, rules, caller locations and gaps.

**For Factory commands, use `load("factory.older.doc_links").anchors`.** The short Python name is closed
to new uses in those commands. The script `python3 llm-dlc/tools/doc_links.py` remains supported.
The [queue launcher](../build/checks/deprecations/queue-operations.json) is under observation. Its `next`, `hold` and
`resume` calls can stay. Adding an operation produces advice. Changing a reason on `hold` is fine.
For the checker itself, import `build.libs.deprecation` and use `explain`, `callers`, `local` or `check`.
The [implementation modules](../build/checks/deprecations/deprecation-internals.json) are private.

The [old engine tree](../build/checks/deprecations/engine-legacy-tree.json) is closed to new files
and new tool calls. [Old engine Python imports](../build/checks/deprecations/engine-python-old-imports.json)
produce a warning. Use `core/engine/python/` for new code. The mapped production areas may keep
existing calls to the [four shared review forwarders](../build/checks/deprecations/loops-shared-review-old-paths.json)
and [listed legacy tools](../build/checks/deprecations/llm-dlc-tools-moved-forwarders.json).
Use their current destinations for new calls.

The compatibility folders [factory/base/](../build/checks/deprecations/factory-base-legacy-tree.json)
and [lib/tools/](../build/checks/deprecations/lib-tools-legacy-tree.json) accept repairs to existing
files. Put new helpers in `build/libs/` and new checks in `build/checks/`. A wrapper should call its
implementation directly. These rules block new files anywhere in the two old trees and new
dependencies between wrappers within each tree. Callers outside those folders can still use
the supported imports and launchers. Retirement requires a separate decision for each route.

The [short-name rule](../build/checks/deprecations/doc-links-short-name.json) and the queue warning cover both
`factory/commands/` and `build/commands/`, including nested adapters. The loader can move independently
of its callers. A command in either folder may use either helper package during the migration.
Changing the helper import alone leaves the count unchanged for the same call in the same definition.
Moving a call to a new file still creates a new use.

## Record one decision

Add one JSON file in [deprecations](../build/checks/deprecations/) through normal review. Start with `warn`, inspect actual
callers and run the replacement and compatibility tests. Change to `no-new-uses` once the detector can
distinguish what should stay. The [short-name rule](../build/checks/deprecations/doc-links-short-name.json) is a working example.

| Field | Meaning |
| --- | --- |
| `schema`, `id` | Use `factory-deprecation/v1` and a stable lowercase name of letters, digits and single hyphens. |
| `owner`, `reason` | Who maintains this decision, why the route changed and what still needs to work. |
| `targets` | Union of `files` (exact paths), `trees` (recursive, ending in `/`) and `areas` (names from the [area map](../build/libs/area_map.py)). |
| `callers` | Optional selector in the same form. Omit to check every caller, even within the same area. |
| `interfaces` | Omit for all supported forms. Narrow with `"pythonModules": ["doc_links"]`, `"tool": true` or both. A tool rule can add `"subcommands": ["writer land-candidate"]`. |
| `replacement` | Supply exactly one `pythonModule`, `path` or `procedure`. Use a procedure if the caller needs guidance or must stop. |
| `mode` | `warn` advises. `no-new-uses` blocks increases. `visibility` blocks increases outside `visibleTo`. |
| `noNewFiles` | Optional boolean on strict rules. Closes a tree or area to new entries, including copies. Edits still get a reminder to review the repair or migration. |

Use exact case, forward slashes and no globs or traversal. Symlinks are never followed. Targets must exist.
Malformed records, duplicate keys or IDs, unknown areas and missing or circular replacements stop the check.
Area membership follows the modules classified by [borders](borders.py) at each revision. Choose a tree
to include tests, assets, nested packages and new files in other languages. Every matching decision applies.
The same check refuses a new production file in a [folder without an owner](README.md#the-areas-behind-the-commands). One that had none
before stays as it is, and is held to every rule that selects callers by area.

For example, a component could make one file public and keep future helpers private.

```json
{
  "schema": "factory-deprecation/v1",
  "id": "reports-api",
  "owner": "reports",
  "targets": {"trees": ["reports/"]},
  "mode": "visibility",
  "visibleTo": {"trees": ["reports/"]},
  "public": ["reports/query.py"],
  "replacement": {"pythonModule": "reports.query"},
  "reason": "Keep storage behind the query interface."
}
```

`visibleTo` selects callers allowed to use the internals. `public` lists optional exact entry points inside
the targets. The [area order](README.md#the-areas-behind-the-commands) applies independently.

## What counts as new

A confirmed direct reference belongs to its file, enclosing definition, kind, spelling, forwarding path,
implementation and operation. A line change keeps the count. A second lookup in one function adds one.
An accepted removal lowers the allowance immediately. Moving a use between functions or files, including a
rename, requires review as a new use. An identical file moved out of a closed tree needs a policy decision.
An edited move can appear as a removal and a separate addition. Review the removal notice in that case.

The optional `exceptions` array belongs to one strict rule. Each object allows one exact use. Land the
reviewed grant first and remove it with the last use. For example, a temporary compatibility test might need

```json
{
  "caller": "factory/commands/check.py",
  "definition": "legacy_control",
  "kind": "load",
  "spelling": "doc_links",
  "owner": "commands",
  "reason": "Check the old import in the compatibility trial.",
  "until": "The trial has a separate fixture."
}
```

Use `import` for a direct module import, `from` for a named submodule, `load` for the Factory loader or
`tool` for a launcher. For `tool` also give `operation`. Use `<module>` for top-level code. The enclosing
rule supplies the parent ID. The removal condition is reviewed by the owner. No wall clock affects replay.

## Where the check runs

`python3 factory change check` compares against each parent independently, or against the named `--from REV`.
The [canonical writer](../llm-dlc/specification.md#local-commit-writer) checks its exact before and candidate
commits, including the final merge or the files selected with `--only`. Preview uses the same comparison.
The admitted checker reads both trees as data. If the line changes it checks again. Old and proposed rules
both apply. A weakened rule or expanded exception cannot authorize a new use in that same change.
Review policy changes and area reassignments in the result.

Normally only changed Python callers need parsing. A change in resolution, area membership or rules can
bring unchanged callers into scope. Only syntax is cached, by detector version, source bytes and package.
The whole default run does a cold comparison. The writer and commands read policy from the selected
objects each time, independent of service restart filters. Receipts identify both commits, the checker,
rule digests, findings and coverage gaps. Run `python3 lib/tools/replay.py run deprecations` for the
[small decision cases](../replays/deprecations/).

## Coverage and removal

The [detector](../build/libs/references.py) counts Python imports and literal calls through known bindings of
`load` and `tool` from `factory.areas` or `build.commands.areas`, including relative imports,
imported aliases and simple string constants.
The first literal verb distinguishes operations. Longer verbs must be declared. Flags and their values
do not add operations. A literal tool call with no arguments or only flags still counts as a call
to the launcher. A computed first verb remains unknown to a tool-specific rule.
Dynamic arguments, competing module names and uncertain bindings are advisory.
An unreadable required input or a parse failure in a strict caller stops the comparison.

One import can support many calls. Equal counts within a definition can conceal a substitution.
Arbitrary loader indirection and runtime dispatch are outside coverage. `callers` groups direct evidence,
separates text mentions and tests, and shows example indirect chains. It searches Python and selected
guides, skills and shell files. A string alone supplies no evidence of execution. The search does not
analyze other languages or archived job commands. For a verification script use
`python3 jobs/script_inventory.py --callers SCRIPT --at REV` as well.

A deprecated interface can stay indefinitely. Before removing one, review dynamic callers, tests,
service startup lists, supported commands, live guide links and historical replay obligations.
Use the same ID for a planned entry in the [retirement register](../llm-dlc/retired.md).
When removing the capability, list the actual paths, mark the entry retired and remove the live rule
in the same change. Preserve historical evidence. Run `python3 llm-dlc/tools/retired.py check` and
`python3 llm-dlc/tools/doc_links.py --changed`. A search with zero hits cannot decide removal.
