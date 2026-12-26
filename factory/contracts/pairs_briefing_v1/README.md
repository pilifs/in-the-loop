# Pairs briefing v1

**Offline contract for synthetic testing.** A refresh asks one enrolled interpreter to
review evidence for a set of subjects. It never approves, assigns, sends a message, signs
a list, runs work or tells a worker what to do. The selection names the subjects of that
review. It cannot select its recipient. No route, service, session or permission exists
by virtue of this bundle.

A refresh also says nothing about its author's opinion. It is no evidence that the operator
read, agreed with or answered anything in the briefing. Text in a briefing is an advisor's
wording, never the operator's, whoever reads it. The dispatcher uses the same word for
freezing a new group of messages. The two are unrelated, and neither may cause the other.
The interpreter gets a fixed task, “Review the evidence for these subjects and return
text”, through a path that reaches no message, group, list, signature or approval. A
session that holds such a power cannot be the interpreter until that path is separate.

The current Pairs board and its two pages remain independent. No fields, permissions or
commands carry over from that board. Except for the invented examples this release
contains no roster, text, journal associations or authorization material.

## Check a copy

Use the SHA-256 of `SHA256SUMS` supplied separately by the operator. Verify it before
trusting the copy, including the checker. Compare the first result below with that
independent pin. From inside this directory, with Python 3.11+ and jsonschema 4.x, run

```sh
sha256sum SHA256SUMS
sha256sum --check SHA256SUMS
python3 -B check.py
```

The checker also accepts the expected manifest digest as its sole argument. It checks
the complete inventory, the [seven closed schemas](briefing.schema.json), field
relationships, [examples](examples/), [rejections](rejected/) and [vectors](vectors.json).
It never connects, obtains a grant, reads a clock, or submits anything. A digest
identifies bytes. Only an independently approved pin can establish which bytes to use.
Every new field, meaning or enum needs a new reviewed release. Reject unknown releases.

The consumer should reproduce each verdict with its own parser. Run the schema at the
specified `#/$defs/` entry, then the semantic checks. Every defined key is required.
A nullable key stays present. Array order is significant. The root union alone cannot
decide which operation an object belongs to. Neither the schema nor the checker proves
that a source told the truth, a person consented or a request was recorded.

## Proposed operations

A future private adapter has exactly these method and path pairs. The browser would use
the same paths prefixed by `/api` at the paired origin. Bodyless means zero bytes.

| Method and upstream path | Request root | Success status and root |
|---|---|---|
| POST `/v1/pairs-briefing/session` | pairing | 200 session |
| DELETE `/v1/pairs-briefing/session` | bodyless | 204 bodyless |
| GET `/v1/pairs-briefing` | bodyless | 200 briefing |
| POST `/v1/pairs-briefing/refreshes` | refresh | 202 active receipt, 200 terminal replay receipt |
| GET `/v1/pairs-briefing/refreshes` | bodyless | 200 list |

No browser-selected upstream, query, redirect, compression, model call in an HTTP
handler, free-form prompt or arbitrary header forwarding. Both GETs are observational.
Opening the page, polling and advisory text cannot create requests. The fixed upstream
host is `pairs-briefing`. Pin the private socket outside the browser. Use
`application/json` for bodies and `Cache-Control: no-store` for every response.
Upstream deadline two seconds, browser deadline six seconds. Schedule reads and
commands independently. Never cache or share a success or refusal between sessions.

Limit the raw POST body to 8,192 bytes and any response to 262,144 bytes, including
whitespace. A briefing that would be larger is unavailable. Never drop rows silently.
Reject invalid UTF-8, BOM, duplicate keys including escaped equivalents, non-integer
number syntax, non-finite numbers, booleans as integers, unknown keys and enum values.
Use positive safe integers up to 9,007,199,254,740,991 except that a window may start at
zero. Reject rather than round, truncate, coerce or ignore.

### Refusals and uncertainty

The error root always carries exactly `schema` = `pairs.briefing-error/1` and `code`.
Never include a subject, diagnostic, underlying text or proof. Status and code must agree.

| HTTP | Code | Consumer action |
|---|---|---|
| 400, 413, 415 | invalid, too-large, media-type respectively | Correct the input before trying again. |
| 401, 403 | unpaired, withheld respectively | Clear content, selection, receipts and session immediately. No fallback. |
| 409 | selection-changed, conflict, busy | Reload the roster and reselect, stop on ID reuse, or inspect status, respectively. |
| 429 | limited | Wait at least 60 seconds. Never create a replacement request automatically. |
| 503 | unavailable | Clear a failed read. Treat a lost command response as uncertain. |
| 503 | paused, offline | New refresh refused. Preserve an independently valid, authorized read. |

Anything outside the five operations gets 400 and `invalid`, without a hint whether a
session exists. The 409 codes and paused/offline apply only to refresh submission. Clear
the affected read on malformed data, lost access, expiry, transport failure or a
mismatched response. If access is in doubt, clear everything. For an ambiguous POST show
“Checking request status” and recover by the original ID. A missing receipt in a bounded
list cannot prove rejection. Never infer cancellation from a timeout.

## Authorization boundary for a future pilot

- Require separate, attended authorization outside the viewer and writable checkout.
  Bind installation, exact origin, operator, interpreter generation, capabilities,
  policy generation and time limits. Use independent revocation and key rotation.
  Invalidate outstanding proofs, sessions and request grants on revocation, binding
  loss or incompatible key change. Never silently issue a replacement.
- A pairing body contains only `proof`. A session body has only `session`,
  `capabilities` and `expiresAtMs`. Proof and session are distinct opaque, random
  32-byte values encoded as 64 lowercase hex digits. Reserve the all-zero test
  pattern exclusively for offline checks. Reject it at any future live boundary.
  A proof has one atomic use within 60 seconds. The session ends within two hours.
  The authority also expires it 30 minutes after pairing or the last newly accepted
  review request, whichever is later. Polls, repeats and errors cannot extend it.
  The viewer clears the tab after 30 minutes without operator input. The wire cannot
  distinguish reading from background polls. Even an attentive read-only user must
  therefore pair again after 30 minutes. Neither timer protects a compromised tab.
- Only the ordered capabilities `[briefing.read]` and
  `[briefing.read, briefing.refresh]` exist. Require read for the document and
  receipts, and both for submission. An interpreter requires a separate binding.
  Recheck the live grant, holds, target generation and eligibility before acceptance,
  claim, input release, result, publication and each disclosure. A request expires
  independently. A later withdrawal wins over an earlier success.
- Each subsequent request including logout requires a dedicated Authorization header
  with the Bearer scheme. For changes, including pairing, require the exact paired
  Origin, same-origin browser metadata and fixed `Pairs-Briefing: 1` header.
  Check Host on every request. Disable CORS, form and preflight access. Require
  same-origin reads. Keep material only in tab memory. No cookies, browser storage,
  URL credentials, service worker, analytics, logs of data, or persistence in the
  checkout. Navigation needs fresh pairing. Open other pages without an opener.
- **A shared OS account is not an operator identity.** Other programs with that
  account may access the socket, change writable code, observe the terminal or
  read browser and process state. Loopback, Unix peer ID, origin checks and file
  modes alone cannot exclude them. Before deployment the operator must approve a
  boundary protecting trusted code, browser, terminal and broker from other sessions,
  or explicitly accept which programs are trusted. If the intended isolation cannot
  be demonstrated, stay offline. No current permit, standing list, signing authority
  or exception for kept cases is sufficient.
- Under a shared account assume that another program could read an open briefing,
  take over a session and consume its entire review budget. A compromised broker or
  interpreter could do more. Limit both separately. Never display a proof in a
  terminal or session that another program records. A recorded proof can reach a log.

## What a briefing means

The briefing root binds `pairs.briefing/1` to `pairs-briefing/1`. IDs, scope, epoch,
selection revision and group revision are opaque 32-digit lowercase hex strings.
Subject, seat and item IDs are unique across one response. Names, windows, group
and queue numbers serve only for display. Do not infer a source ID from a label.

**Time and identity.** Use UTC integer milliseconds. A checked envelope is valid
from `checkedAtMs` inclusive until `expiresAtMs` exclusive, at most 60 seconds and
shortened by earlier deadlines. A GET cannot renew it. Poll about every 15 seconds
while visible. Clear on hide, expire independently, and check again before revealing
data. On untrusted time show unavailable. An open page may miss changes between checks.

Within a configured scope and epoch, publication versions increase even on a clock-only
update. Repeats must be identical as parsed, ignoring object key order. Reject regressions,
contradictions and late replies. Reset comparisons, selection and pending controls on
scope or epoch change. Reject the wrong scope. Never compare opaque IDs numerically.
Rotate epoch on source replacement, incompatible restore, policy or authorization
generation change. Effective read-only and refreshable representations must use
separate authorization epochs when their bytes differ. Re-pairing with the same
authorization can recover recent status in that epoch.

`selectionRevision` binds the eligible roster, current assignment, seat owner
generations, role and window mappings, interpreter and supported target set. Replace it
on a binding change, even without an event. Do not rotate it for ordinary reports. Clear
old selections. Only a fresh view with a known roster, a ready interpreter and an
effective grant may say `canRefresh=true`. Partial coverage does not block a review. A
target whose evidence cannot be read ends as `unavailable`. The flag is a hint. A client
also needs both capabilities and a live session. No inference about authority follows
from an ID, timestamp or status.

**Coverage.** Complete refers to the expressly declared inputs. It says nothing about
unregistered work, correctness, reviews, capacity or whether there are outstanding
questions. Partial coverage suppresses headline conclusions and totals.
It also names its gap. At least one row is unknown, the general subject if no other fits.
Beside `gap` its reasons name the kind of source that is missing, if known.
An absent roster has empty arrays and partial coverage. A known roster includes
exactly one general subject and zero to 64 pairs, including idle slots. General alone
means zero known pair slots in this roster. Only explicit, dated evidence can establish
unassigned capacity. A missing assignment, a stop and a report of review do not prove
availability, a question or a verdict.

**Null and absence.** Null means not stated. A null `waitingFor` or `gate` never means
that nothing is awaited, a null `group` never that no group is pending, a null `window`
never that no window is open. No headline, no action or no item at all means that none
was written. Never turn any of these into “nothing to do” or “all clear”.

**Subjects.** Each pair has one worker and one reviewer, in either order. Match by
ID and role. A missing seat requires unknown freshness and partial coverage.
General has no seats and only other or unknown state. Keep overlapping assignments
distinct. A seat ID denotes one owner generation. Window is a hint from 0 to 999999
or null. A retired owner cannot inherit a selection. This release reserves `roundId`
as null because no authorized cross-epoch v2 association has been established.
Never join to a round by a name, window, ID coincidence or guessed fragment.

**Items.** Preserve producer order. Count each item once even with several owners.
At most 128 items and one headline. The other areas are action, upcoming, queue and
note. Nonempty owners are a subset of dependencies. All references stay inside the
snapshot. Queue references are Q followed by a positive number of up to six digits,
only on queue items. A group is optional on actions and queue entries. A current
pending group needs a rechecked positive number and opaque revision. Superseded,
closed or unknown groups carry neither value and require a noncurrent row with a group
or gap reason. Dropping a withdrawn item is also valid. A reference grants no authority.

### Evidence and review clocks

The producer sets freshness separately for every subject and item. The consumer displays
it without guessing from clocks. Evidence time records the latest relevant observed
arrival, review time the accepted interpretation. Neither can exceed the envelope check.
An older report arriving now counts now. Occurrences can share a timestamp. Internal
positions and dependency generations decide coverage, even when a report has identical
content. An interpretation can miss a report that arrived while it was being written.

| Freshness | Required interpretation |
|---|---|
| current | Both clocks, review at or after evidence, no reasons. Every dependency is current and its evidence is covered. |
| unreviewed | Evidence known, review null, no reasons. Show “Not reviewed”. |
| unknown | Insufficient evidence, partial coverage, at least one gap reason. Either clock can be null. |
| changed | Both clocks and at least one relevant change reason besides age. No gap. |
| aged | Both clocks and age reasons only. A time-sensitive claim requires a new review. |

Missing evidence wins over a positive state. Use changed ahead of aged for a reviewed
row with both. An unreviewed row with insufficient evidence is unknown. Allow up to
eight distinct reasons. Each points to the affected subject itself or a declared
dependency. Linked means a dependency. A seat must belong to that reason's subject.
The reason time is the observed arrival or expiry, null if unavailable. Use only the
fixed vocabulary in the schema. Include the relevant subject directly when a change
travels through several edges. Use a gap when its identity cannot be established.
Kind, subject and seat occur once together, with the latest time. If more than eight
remain, retain required gap, group and assignment warnings before the newest others.
When a required warning cannot fit, suppress the claim and report a gap. Eight reasons
may therefore be incomplete. Except for age, no
reason is later than the evidence time of its row.

A noncurrent subject has unknown state, null summary and null waitingFor. A current
one needs a summary and a current decision or waiting state needs waitingFor.
Noncurrent items have null title, body and gate. Never repeat an unverified instruction,
obsolete group reference or reassuring aggregate. An unrelated heartbeat cannot advance
review times. A selected review never clears a linked subject by implication.

A pair at work reports often, so its row is changed most of the time. For such rows
`earlier` may repeat the last accepted summary, word for word, on a changed or aged
subject. Show it only together with the review time and the reason, visibly apart from
current text. Never derive a state, a count or a conclusion from it. It is null in every
other case, across a change of owner, assignment or seat binding, once its source is
withdrawn, and whenever the producer's policy keeps it back. A viewer comparing two
observations must check seat bindings even if no assignment reason survived. The
producer independently establishes that the repeated text remains eligible. Only
descriptive context may be repeated. Suppress old assessments of capacity, decisions,
recommendations and totals. Items have no such field.

**Text policy.** Names are approved display labels or neutral substitutes of at most 48
ASCII letters, digits or hyphens, starting with a letter. Do not expose arbitrary source
labels. The last rule on text below holds for them too. Titles have 140 characters,
summaries, waitingFor and gates 320, bodies 1,200. Current items require nonempty title
and body. The grammar starts with a letter or digit and otherwise permits ASCII letters,
digits, spaces and `. , : ' ? ! ( ) -`. A colon stands only between digits, as in a time
of day. A full stop ends a word or stands once between digits. The same rules hold for
`earlier`. No surrounding spaces, control characters, double hyphen, embedded dotted
address or 32 consecutive hex digits. A text also never holds what a person types to
approve a group of messages. Reject a whole number joined by a hyphen to another
whole number or the word all, including the first selection of a comma-separated
list. This also excludes ambiguous ranges. Write “2 to 3” instead. Reject the
words `dispatch-approve`, `dispatch-show` and `dispatch-close`. These checks are
case-insensitive and apply to names as well. Render only as text. This
deliberately narrow grammar cannot establish authorship or detect an instruction or a
false claim of approval. The producer must independently approve the author, audience,
wording, eligibility and expiry, withhold private evidence and remove withdrawn prose
before disclosure. Invalid new text ends its target as `failed` without advancing
the previous review. Apply any newer warnings regardless. If existing text becomes
ineligible, suppress its claim and mark any affected rows uncertain. If permission or the safety of that
separation is unclear, withhold the whole briefing. Reject a malformed response in full.
Never turn text into links, instructions to a model or actionable controls.

## One review intent

A deliberate gesture supplies a new random request ID. A selected request has 1–64
unique pair subject IDs sorted by ascending ASCII bytes. All sends an empty list.
The authority expands all eligible subjects including idle pairs and general,
independent of filters. Freeze those sorted targets. Reject any change of membership,
scope, epoch or selection revision. New reports alone are welcome. Capture the most
recent verified input when interpretation begins.

Authenticate before lookup. Deduplicate by installation, operator and request ID,
binding the exact parsed intent including selection revision. A matching retry returns
the original receipt at its current state. A changed intent conflicts even when busy.
Allow one outstanding request per installation. Two tabs do not get two interpreters.
A 202 requires durable acceptance. No click, HTTP status, receipt or completed model
call changes the briefing. Only a fresh verified publication can do so.

The receipt root is `pairs.refresh-status/1`. Its scope, epoch, request ID, mode,
creation time, deadline and frozen targets are immutable. Keep the original intent,
selection revision, grant and input cut privately. Never resolve historical targets
against today's roster. Status advances from queued through reviewing and publishing
to published or partial. Polls can skip steps. Failures can end any active state.
Terminal receipts never change. Updates are monotone, with a maximum five-minute
lifetime from creation. An expired receipt is recorded at or after its deadline.
Other states must precede it. Reject an active receipt after its deadline.

Active receipts have no results. Terminal results cover the exact targets once in the
same order. Published means every outcome is updated or unchanged. Partial requires
both a nonsuccess and at least one updated, unchanged or changed-again outcome. A
changed-again target keeps its warning even when alone. Failed has only unavailable
or failed outcomes. Expired, cancelled and superseded each repeat that single outcome.
A lost lease conveys no permission to retry work or accept a late result. Publication
failure cannot be reported as success.

| Outcome | Meaning for this target |
|---|---|
| updated | Reviewed and reworded. No statement about whether the work is good or done. |
| unchanged | Reviewed, and the accepted wording still fits. Not “no news”. |
| changed-again | Reviewed, but newer evidence arrived meanwhile. The warning stays. |
| unavailable, failed | Its evidence could not be read, or no valid text came back. |
| expired | The deadline passed first. |
| cancelled | The operator withdrew or paused the grant. There is no cancel operation here. |
| superseded | Its owner, assignment, interpreter or epoch was replaced. |

A rotated epoch ends an outstanding request as superseded before the new epoch serves.
A busy refusal does not confer access to another operator's receipt. Only an authorized
receipt in the same scope and epoch may explain it.

A `pairs.refresh-list/1` is a separately timed read for one authorized operator, scope
and epoch. Return the active receipt if present and at least the last terminal one if
available, up to twenty distinct IDs, newest update first, ties by ascending ID.
Shorten its lifetime at the active deadline. No request ID in a URL. An empty list
means only that no receipts in this view are available.

## Reproduce the cases

[Cases and expected meanings](CASES.md) describes how to replay the examples offline
and what remains a future integration check. Do not enable live use based on this release.
