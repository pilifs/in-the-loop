# Board names and numbered rounds

**Q237 · Proposed edition 2 · inactive**

Review the [complete candidate mapping](board-roster.json) and the round
rule as one disclosure decision. Only [disposable comparisons](../../build/observability/test_pairs_roster_proposal.py)
use this edition. The [current projection](../../build/observability/pairs_board.py)
and [grant check](../../build/observability/pairs_policy.py) keep their existing
definitions. No access, installation or display change follows from
reviewing this page.

## Exact labels

Match the **team and seat together**, including case and punctuation.
Either participant may build or review. Take the role from the current
assignment. Retain the [existing board's 15 keys](../../build/observability/pairs.md#before-any-live-use).

| Existing team | Permitted seat spellings | Existing team | Permitted seat spellings |
| --- | --- | --- | --- |
| age | AGE, ad-r, ag-r | merge | PRF, pr-r |
| ask | SET, se-r | oco | OCO, oc-r |
| axe | AXE, ax-r | prf | PRF, pr-r |
| door | INK, in-r | set | SET, se-r |
| ink | INK, in-r | sha | SHA, sh-r |
| jet | JET, je-r | spy | SPY, sp-r |
| lab | LAB, la-r | zip | ZIP, zi-r |
| mat | MAT, ma-r | | |

The eight new entries match the names in the frozen assignment and
the 26 December domain introduction. Show a new seat label only for a
verified editor assignment with current owner evidence. Keep a moving
seat or an unconfirmed replacement opaque. A new report from the
replacement can confirm its own work. Never carry the old report or
stop across the change.

| Added team | Candidate seat spellings | Added team | Candidate seat spellings |
| --- | --- | --- | --- |
| jav | JAV, ja-r | con | CON, cn-r |
| cor | COR, co-r | eff | EFF, ef-r |
| fac | FAC, fa-r | sec | SEC, sc-r |
| evi | EVI, ev-r | tec | TEC, te-r |

The frozen page gives the following seat spellings without a verified
team key. Keep these five entries in the same proposal with **no name
disclosure**. Do not guess the team by folding case, removing punctuation
or taking the first seat. If an approved example establishes a key,
bind that exact spelling and review the revised digest before use.

| Candidate pair | Other seat | Projected labels in this edition |
| --- | --- | --- |
| L-C-1 | lc-r-1 | opaque |
| L-C-2 | lc-r-2 | opaque |
| L-C-3 | lc-r-3 | opaque |
| L-C-4 | lc-r-4 | opaque |
| L-C-5 | lc-r-5 | opaque |

Tokens reuses the original team and participant spellings. It adds no
team key, seat, role inference or round suffix. A new team named
`Tokens` or `tokens` remains opaque. Shared spellings such as INK under
`door` and `ink` convey nothing about another team. A duplicate key is
invalid. A duplicate live assignment for one seat still fails the
existing consistency check.

## Exactly which rounds change

For a listed team, match the complete literal team followed by one
hyphen and the **entire** ASCII suffix `q?[1-9][0-9]{0,5}`. Construct the
label from those checked parts. The current decimal form stays valid,
including `ink-6`. The lowercase q form adds
[`spy-q89`](../../llm-dlc/loops/escape-k-results.md) and permits, for
example, `fac-q191`. The same rule can handle an explicitly verified
hyphenated team. In tests only, `trial-1` and `trial-1-q89` exercise that
case. No trial key belongs to this edition.

The number is 1 through 999999 with no leading zeros. Reject uppercase Q,
Unicode digits, whitespace, a trailing newline, extra punctuation, paths,
arbitrary text and mismatched teams. Fall back to the existing opaque
seat or round identifier. Never substitute actor, client or session IDs,
workspace names, report text, phase text or advice. No identifier,
material, role, review, action, integration state or wire field changes
for the same observation. A new publication epoch regenerates opaque IDs.

Keep [all current limits](../../build/observability/pairs.md#freshness-and-limits),
including 32 ASCII characters per label, 64 open rounds, the latest eight
closed rounds, 12 seats and 48 actions per round, counts up to 999999,
262144 bytes per response and at most 60 seconds of validity.

**Working** means last reported working. The existing boundary field
can record an explicit stop from the same owner. Treat it as a reported
event. It supplies no evidence of a current turn, idleness, availability
or an active wait. A later report can supersede that stop. Silence
changes no status. No additional observation or monitoring is proposed.

## One operator checklist for renewal or return

1. Keep the viewer disconnected during a switch. Confirm the intended
   audience, scope, hold policy and complete roster with Filip before a
   disclosure change. Loopback can be read by other local accounts.
   Keep unconfirmed names opaque. Review the label consumers, including
   the [terminal comparison](../../build/observability/pairs_compare.py), with the
   projection, grammar and grant binding together.
2. Compare the installed edition with the approved one. Today the alias
   digest is `d11ccb230020ad1db59846a0941763ebefb0fdf39aec2ac7f2d3f79c8955222e`.
   The proposed fixture digest is `de98e4610d01cf801d798da31340ea9b49965270b4c528f6f948ce97fe91e619`,
   computed with `factory.base.refs.key` over the complete parsed JSON.
   Both numbers identify definitions only. Changing the mapping or
   grammar requires a fresh comparison and decision.
3. Only after separate approval and implementation, select the reviewed
   edition together with its policy digest. For a return, select the old
   implementation and digest. The old grant cannot authorize another
   edition. Have the operator follow the [authorization procedure](../../build/observability/pairs.md#authorize-and-start)
   for the intended installation and scope. Use a fresh grant even on
   return. Never restore old permit bytes, witnesses or epochs.
4. Verify that prior data is withheld, obtain a new observation and
   confirm a fresh epoch and valid scope before reconnecting. Recheck
   opaque fallbacks, age, permissions and terminal agreement. Discard old
   cursors, cached labels and comparisons. If evidence is missing,
   keep the board unavailable.

## Reproduce without the live board

Use the approved timing-only baseline in a private scratch cache and
inspect the preview before running the permitted checks. The test uses
invented assignments and a disposable store with the fixture audience.
It opens no client, directory service or listener. The grant trial keeps
the scope constant to isolate the digest change. Each switch needs a
fresh grant and publication, with a different epoch starting at version 1.

```sh
python3 lib/tools/test_costs.py run --dry-run build/observability/test_pairs_roster_proposal.py
python3 lib/tools/test_costs.py run build/observability/test_pairs_roster_proposal.py
```
