# Pairs board v2 · proposed exchange contract

**Draft for agreement between the Factory producer and the separate web consumer.** All examples are invented. The producer owns operational meaning and field selection. The consumer owns presentation. This document, [JSON Schema](board.schema.json), [examples](examples/) and [offline checks](check.py) travel together. Until both owners adopt the same digest, use fixtures only.

## Moving from v1

Use a separate v2 endpoint and verify the SHA-256 of `SHA256SUMS` out of band. Run `sha256sum --check SHA256SUMS` here before testing the consumer. Both success and refusal envelopes use `pairs.board/2`. Require `pairs-desk/2` on success. A v1 permit cannot disclose a v2 board. Reauthorize and start a fresh epoch only after adoption and operator approval. Never fall back to v1 on refusal or failure.

Every round gains `baseReplaced`. Add `no-change` to integration states, `move` to action reasons and `writer-base-unknown` to gaps. A closed round can now have a historical receipt problem without a current coverage gap. Keep the individual round actions. The terminal's grouped suggestions, writer control reference and private source identifiers do not travel with them.

## Transport

One operation, `GET /v2/pairs`, no request body, query, filters, user-supplied paths or pagination. Factory serves it privately over a local Unix socket. The web server proxies only that operation at same-origin `GET /api/v2/pairs`. Use a fixed operator-configured socket, no redirects, URL fetching, shell commands or alternate sources. Reject other methods. Use a 2 second upstream deadline, 256 KiB maximum decoded JSON and at most one in-flight refresh per web instance. No application data in request logs. No access to Factory files, checkout, sessions, private notes, live journals or database from the web process.

| Result | HTTP | Payload and behavior |
|---|---:|---|
| Complete or partial observation | 200 | Validate the entire envelope and invariants before display. |
| Disclosure refused or no longer verifiable | 403 | Only `{"schema":"pairs.board/2","state":"withheld"}`. Remove previously displayed data immediately. |
| Missing, stale, expired, incompatible or failed read | 503 | Only `{"schema":"pairs.board/2","state":"unavailable"}`. Clear operational data. |
| Invalid upstream reply, timeout, transport error or unexpected status | Local unavailable | Mask details and drop the old display. A refusal takes precedence over any stale success. |

Use UTF-8 `application/json` and `Cache-Control: no-store` on all responses. Every successful response needs a fresh access and disclosure check by the producer. No shared cache, service worker, browser persistence, offline copy, analytics, public endpoint, push subscription or web-triggered materialization. A page load cannot start or refresh ingestion. Poll at 15 seconds while visible, revalidate before revealing data after visibility changes, and back off on failures up to one minute. A local expiry timer clears the page independently of polling. An open browser cannot learn of a change between checks. Document that interval and demonstrate immediate clearing on a refusal.

## Identity, version and time

- `scope` identifies exactly one approved installation and view. Provision it out of band for live use. Reject scope mismatch. `epoch` identifies the active publication stream. Rotate on rebuild, source identity or disclosure policy change. Scope, epoch, pins, IDs and material versions are producer-issued opaque identifiers encoded as 32 lower-case hex characters. They carry no capability.
- `version` increases on each verified publication within the epoch, even when only freshness changes. The same version has the same complete response, including times. Compare parsed values, ignoring object member order. A repeated version never extends expiry. A lower version or a different body with the same version indicates inconsistent data. Drop it and report unavailable. On a different epoch clear prior data, focus keys and comparisons, then take a fresh full baseline through the configured source. Ignore late responses from the prior request generation.
- `workPin` covers the work head and sequence, including mutable binding changes. `writerPin` covers the writer line, journal descriptor and control reference. A writer-only move can update integration with the same work pin. The writer pin is null exactly when a top-level `writer-unavailable` or `writer-moved` gap makes the board partial. The pins cannot be compared numerically. The consumer never joins stores.
- `checkedAtMs` and `expiresAtMs` are integer UTC milliseconds. Start the validity window at source verification, with a maximum duration of 60 seconds. Earlier input deadlines take precedence. Reading or serving a stored value cannot extend it. The observation is usable only while `checkedAtMs <= now < expiresAtMs`. On a skewed or untrusted clock show unavailable. The fixture clock is artificial. Freeze the test clock at the example's `checkedAtMs`.
- The presentation contract accepts exactly `pairs.board/2` and the declared producer policy `pairs-desk/2`. A changed policy or incompatible schema requires a reviewed mapping, updated examples and agreement between both readers. No silent acceptance of added fields. Keep the previous route during a future migration only while disclosure permits. A rollback must never bypass a refusal.

## Meaning

A complete response covers the active assignments in this one journal and the writer evidence used by the desk. It leaves required reviewers, review verdicts, tests, landing readiness, approval, actual client health and watcher questions unestablished. `limits` makes four of those exclusions explicit. A complete empty active set says there are no open enrolled rounds at that observation. It says nothing about unenrolled work. A partial response or an absent row cannot clear an earlier concern or establish zero.

**Round selection.** Include all open rounds, then up to eight recently closed rounds ordered by most recent closure sequence. Maximum 64 open, 12 seats and 48 actions per round. Refuse the snapshot on overflow, even if it would fit the byte limit. Never silently drop open work. Call the closed section “Recently closed, up to eight” and never present its length as a historical total. The array order is the producer's suggested order at the cut. Preserve the user's chosen position while reading.

**Fields.** Every defined key is required. Object types are closed. No null means zero. No unspecified display string, URL, file path, report, actor, workspace, free-text reason or raw event ID may cross this interface.

| Field | Consumer meaning |
|---|---|
| Round `id`, `material`, `label` | Stable identity within scope and epoch, semantic version, approved display alias. The visible label never determines identity. |
| `review` | `observed-match` says current reported phase, base and head match among observed participants. `partial` means only some match. `unmatched`, `no-current-handoff` and `unknown` remain distinct. Never infer this value from display revisions. |
| `integration` | `accepted` means the writer admitted a candidate, potentially a merge. `satisfied` found it included already. `indirect` has ancestry evidence without a matching direct receipt. `outside` means outside the verified line at this cut. `unreported`, `unknown` and `conflict` indicate absent candidate, absent evidence and contradictory evidence respectively. Conflict here is about evidence. |
| `integration: no-change` | The worker reported equal base and head. Show the incoming revision and no admission, even with a missing writer or an older receipt. Review can remain open. Never infer verification or cleanup. |
| `baseReplaced` | True means the current handoff rests on replaced history. False means the check found no replacement. Null means unavailable or inapplicable, including a closed round, no handoff, a missing writer or an uncertain base. A receipt alone cannot settle this question. |
| `incoming`, `admitted`, seat `revision` | Producer-selected display references, 12 hex characters. Incoming labels the submitted head. Admitted labels the verified resulting line for a direct receipt if available. Resolve display collisions on the producer side by using aliases. These strings are never execution targets or durable keys. |
| Seat `id`, `role`, `progress`, `phase`, `boundary` | Owner-generation-specific identity, authoritative enrolled role, last reported state, optional approved phase alias and most recent declared check. A stop is a boundary. The client's actual availability is unknown. |
| `cleanup`, `held`, `inbox` | Per participant. Due means reconcile at the next authorized return. Closed is distinct from integrated. Held counts are keyed by earliest release point. Inbox counts offered, outstanding notes. No messages or text are visible. Missing queue evidence gives null and a gap. |
| Action `id`, `material`, `seat`, `reason` | Opaque subject, semantic version, reference to this round's seat or null if unknown, enumerated reason. Preserve separate owners even when rendering one line. Never promote a suggestion to an instruction. |
| `gaps` | Declared evidence issues, independent of normal limits. Show a prominent partial banner and affected rows. Preserve uncertainty, suppress aggregate claims and disable before/after conclusions on incomplete reads. |

An action with unchanged ID and material warrants no new attention. Row and action materials need not change when an unrelated writer commit, a repeat report or time changes. Always refresh the independently checked writer position and expiry. Compare actions on successive complete snapshots from the same epoch. Describe absence as “no longer listed” only. Do not claim delivery, resolution or a full change history from periodic observations.

### Rendering vocabulary

| Reasons | Suggested wording |
|---|---|
| `check-return`, `check-offers`, `check-holding` | Confirm whether a return is needed · Check remaining offers · Recheck ownership and holding |
| `check-binding`, `check-move`, `check-writer` | Verify assignment · Reconcile move at return · Verify inclusion |
| `move` | Coordinate a move to the current line and refresh both reports |
| `blocked`, `incomplete` | Check reported blocker · Identify missing check |
| `review`, `roster`, `verify` | Check uncovered work · Confirm reviewer coverage · Verify verdicts, checks and current preview |
| `decide`, `cleanup`, `observe` | Review offered items at a break · Reconcile at next return · Await next report |

An unavailable work journal, inconsistent work position or repository change requires a 503 response. Omit superseded owner data. If a current owner report is missing, clear that seat's previously reported progress, revision, phase and boundary to unknown or null.

- With no writer pin, integration is `unknown` for a reported candidate, `no-change` for equal endpoints or `unreported` without a candidate. A receipt failure alone retains the writer pin. On open rounds pair `unknown` with `writer-unknown` and `conflict` with `writer-conflict`. Include each in the board gaps too. On closed rounds show that integration state as historical evidence only. Other gaps still apply.
- `writer-base-unknown` flags an open handoff whose ancestry could not be checked at an otherwise known writer position. Keep its actual integration and any simultaneous receipt gap. Leave `baseReplaced` null. Suppress verification, cleanup and a move off replaced history. Independent review and roster checks can still appear during writer gaps.
- `move` is an action for the current worker exactly when `baseReplaced` is true. It displaces review, roster, verification and cleanup for this handoff. The distinct `check-move` concerns an unfinished workspace operation and can coexist with it. A short operation can be quiet for a minute. A `move` in the **gaps** list signals inconsistent workspace evidence.
- A `verify` action needs an observed match, `outside` and `baseReplaced` false. Display only actions received. Never infer a verdict or permission from these fields.

## Validation and acceptance

Validate before rendering, including bounds, unique JSON keys, strict UTF-8, printable ASCII strings, integer notation, unique opaque IDs, seat references within a round, permitted scope, expiry, gap consistency, closure, review and integration relationships. The semantic examples in `check.py` supplement the structural schema. A client that parses JSON with silent duplicate-key replacement needs a strict decoder at its server boundary. Never interpolate invalid values into an error page.

Run `python3 check.py` in this folder in an environment with the dependency named in its docstring. A separate implementation may use another validator but must exercise the same vectors. The script checks shape and local invariants. Transport, authorization, policy changes, lineage, clock behavior across requests and visual behavior need separate integration tests.

- `01-open` → `02-writer-only` is the one consecutive pair. A previously matching round now has a merge receipt and two cleanup owners despite unchanged work position. One other round has four held notes grouped into one return check. Another worker resumed despite matching display revisions.
- The other files are independent scenes. `03-cleanup` has six owners and a competing verification. `04-closed` shows a recently closed round. `05-partial` loses the writer. `06-empty` has verified empty coverage. Both `07` responses contain no data. `08-eleven` exercises a busy board. `09-partial-offer` leaves one held item and three offered items needing decisions, with complete source coverage. `10-isolated-gap` has one unreadable receipt while another round has verified inclusion.
- `11-no-change` retains review. `12-replaced-base` shows both move actions. `13-uncertain-base` has a verified receipt without cleanup. `14-two-gaps` also has conflicting receipt evidence. `15-closed-conflict` is complete. `16-no-change-offline` preserves the scope and review despite writer loss.
- Test a timer expiring while a request is in flight, a rejected response followed by a late success, source reset, a repeated version with changed content, lower versions, unknown policy and identical observation with a newer validity window. Never extend an old validity window locally.
