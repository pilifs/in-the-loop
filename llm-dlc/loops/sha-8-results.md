# Should the new `itl why` become the default?

25 December 2026 · SHA and sh-r · repository cut `b96bcfff88146786f22e83e735900668b96b68b7`

## Recommendation

**Keep the current default and keep trace capture.** Use `itl why COMMIT --collaboration`
to investigate reviews and rewrites today. The current text led to recorded sessions on
22 of 25 sampled commits. The collaboration view added review coverage on 13, but it
could verify the committing call on none. A reader switching today would lose session
links even when a review is available. Neither view justified naming a maker in this sample.

I would make three checks before asking to switch the default text.

1. **For readers**, keep the landing story, explicit links and `itl show` routes. Label
   requests, time-based hints and incoming sessions separately from a verified committing call.
   Keep a merge's own review status distinct from reviews of the changes it brings in.
2. **For agents and tools**, keep `--json`, `--at` and `--offline` compatible. Test all three
   [VF-154 reader cases](../../verification/findings.md#vf-154-itl-why-and-the-backup-miss-some-of-what-the-shared-history-knows)
   through the proposed default.
   They cover a missing local object, a remote pending call and an interrupted turn across checkouts.
3. **For historical queries**, check the seven recorded calls within their original writer
   generation. Keep the gap at a restart explicit. Never span that gap to infer a turn.
   Repeat this comparison with new confirmed calls and measure the cost of a cold query.

Reducing the number of trace references needs a separate decision. First demonstrate
that an alternative still finds relevant sessions, preserves withdrawals and supports
the existing publication checks. The archive counts below show why a change to the
text alone cannot establish that.

## What changes in this round?

**No run-loop pause is needed.** The `why` command, trace capture and stored formats stay as they are.

- The [daily backup](../../factory/services/backup.py) (`8092c82f3d25`) warns once when the largest journal
  exceeds 300,000,000 confirmed event bytes. Packed events count at their original size.
  Payloads and reserved space do not count. On a synthetic packed journal the previous
  backup gave no warning at 300,023,812 bytes. The warning leaves retention and success unchanged.
- With CLI revision `0805a6209d40`, [streaming event writers](../../engine/python/events.md) get exit 3 at
  the first line over 8 MiB, excluding the newline. Previously a complete oversized line
  could get an error reply and the next batch could still be written. Delivering the extra
  byte before the newline stopped the process. Tests with both boundaries and at end of input
  now preserve earlier replies and prevent later writes. Exactly 8 MiB remains valid.
  A malformed batch within the limit still gets an error reply and the stream continues.

## How do the two views compare?

I ran the old text and `--json` alongside `--collaboration` and `--json=v2` with the same
development build. Each comparison used a read-only repository and journals, no network,
a disposable write layer for derived indexes and report receipts, and an 896 MiB memory limit.
The shared journal continued to advance between reads. Each count describes its own read.
The measurements retained counts and revisions only.

The sample is deliberately weighted toward known evidence. In `git rev-list --topo-order`
order at the cut, I chose positions 11,487 (the root), 8,616, 5,744, 2,872, 1,436 and 718
counting from zero, all seven reachable candidates with a recorded call in the writer chain,
the four previous review examples, then the first four merges and first four non-merges.
This selection overrepresents commits with known reviews and receipts.

The first two columns after the revision count recorded sessions named directly or only by
incoming messages, and those with a turn hint. The landing column compares shared events
in v1 with all landing rows in v2. V2 can add direct writer records. A receipt alone cannot
establish a maker. The review column reports coverage of this object, even when the report
also shows reviews of an incoming change.

| Revision | Named here / incoming only | Turn hints | Landing rows v1 / v2 | Receipts | Predecessors | Review coverage |
|---|---:|---:|---:|---:|---:|---|
| `9c2f2310d682` | 0 / 0 | 0 | 0 / 0 | 0 | 0 | not on record |
| `767fe7970be8` | 2 / 0 | 0 | 0 / 0 | 0 | 1 | not on record |
| `bb7c8b4b7da5` | 0 / 0 | 0 | 0 / 0 | 0 | 1 | not on record |
| `af3e375b7a9b` | 0 / 0 | 0 | 0 / 0 | 0 | 1 | not on record |
| `5e592be07a6f` | 2 / 0 | 0 | 0 / 0 | 0 | 1 | not on record |
| `3e6a7d8ebe68` | 1 / 15 | 4 | 2 / 2 | 0 | 1 | not on record |
| `a99cc0454de4` | 1 / 0 | 1 | 2 / 2 | 0 | 1 | reviewed |
| `e2ae86a2b8e2` | 1 / 0 | 1 | 2 / 2 | 0 | 1 | reviewed |
| `225746ee2c6d` | 1 / 0 | 1 | 2 / 2 | 0 | 1 | in reviewed range |
| `a1bb5773fcf5` | 1 / 0 | 1 | 2 / 2 | 0 | 1 | reviewed |
| `1d7e84009335` | 1 / 0 | 1 | 2 / 2 | 0 | 1 | reviewed |
| `109a682a4a9b` | 1 / 0 | 1 | 2 / 2 | 0 | 1 | in reviewed range |
| `fc9f6e5aeeea` | 1 / 0 | 1 | 2 / 2 | 0 | 1 | in reviewed range |
| `61cdf0962694` | 1 / 0 | 1 | 2 / 4 | 1 | 1 | reviewed |
| `293c9a049d7a` | 1 / 0 | 1 | 2 / 4 | 1 | 1 | reviewed |
| `510efb3240a6` | 1 / 1 | 2 | 0 / 2 | 0 | 0 | not on record |
| `b92a5e4a5846` | 1 / 0 | 1 | 4 / 4 | 1 | 1 | not on record |
| `b96bcfff8814` | 0 / 1 | 1 | 4 / 4 | 0 | 1 | not on record |
| `74d2bf0696be` | 0 / 1 | 1 | 18 / 18 | 0 | 1 | not on record |
| `c75c23144f35` | 0 / 1 | 1 | 22 / 22 | 0 | 1 | not on record |
| `0714f23c318f` | 0 / 1 | 1 | 12 / 12 | 0 | 1 | not on record |
| `562a4198181c` | 1 / 0 | 1 | 2 / 4 | 1 | 1 | reviewed |
| `3578f752e5d3` | 1 / 0 | 1 | 2 / 4 | 1 | 1 | reviewed |
| `ecb17794c72b` | 1 / 0 | 1 | 2 / 2 | 1 | 0 | in reviewed range |
| `371dbcc9077c` | 1 / 0 | 1 | 2 / 2 | 1 | 0 | in reviewed range |

- **Finding people.** The default found 40 commit/session matches across 22 commits.
  Twenty came only from incoming messages. It showed 24 turn hints on 20 commits.
  All of these were time-based hints. These are useful leads, with
  `itl show` links. The collaboration text omits that route.
- **Attributing the command.** All 25 optional reports said “Maker not on record”.
  Seven contained a receipt with an unavailable caller. The other 18 lacked a receipt
  in the current generation. None supplied a verified interval. Every report noted
  the writer restart. All 25 reported current source reads, with 64 registered
  streams and shared positions from 5,847 through 6,052. Freshness does not imply
  that a historical action was recorded. Neither format returned an assertion in this sample.
- **Review and history.** Eight commits were reviewed heads and five more fell
  inside a reviewed range. Four recent merge reports showed an incoming review
  while keeping the merge itself open. V2 identified 21 predecessor edges,
  included advice on 14 commits and showed later changes on six. Three reports
  flagged unavailable jj evolution. V1 has no corresponding review or rewrite sections.
- **Landings.** V2 JSON preserved every one of the 88 shared event references
  counted per report in v1 and had 98 landing rows overall. The collaboration
  text does not display the full v1 landing story. The extra context in JSON
  will not help a reader who only uses the text command.
- **Timing.** The first `--json=v2` read of `767fe7970be8` exceeded a 38 s
  timeout. It succeeded on a separate bounded attempt. A switch would need
  a separate check of response times.

## Who depends on the current interface?

A search of executable sources in `llm-dlc/tools/`, `factory/` and `engine/python/` found one Python
dispatcher, two production consumers of its contribution report and one integration demo.
**No caller in these roots parses the default text.** A text-only change can leave their arguments
alone. Replacing `--json` with `--json=v2` would break all three consumers.

| Caller at this revision | Behavior to preserve |
|---|---|
| [Events](../../engine/python/itl_events.py) · `contributions`, `provenance`, `job_provenance` | Emits `why` with an explicit format. Contributions accept `--at` and `--offline`. Commit and job provenance replay with `--as-of`. Keep those entry points separate. |
| [Factory turns](../tools/factory_events.py) · `turns --commit` | Uses the returned commit and local head, then reads turns at that head. Only active invocation assertions count. A session-wide link cannot bound one turn. |
| [Brief evidence](../tools/brief_evidence.py) · `assertions`, called by [evidence coverage](../tools/evidence_coverage.py) | Verifies the offline commit and head. A withdrawal or session assertion still rules out suggesting a new link. An empty list has a different meaning. |
| [Event demo](../../factory/older/event_demo.py) via [its launcher](../tools/event_demo.py) | Checks earlier and later offline cuts with `--tools`, including invocation outcomes, the selected context, delivery, binding and individual tool results. It also follows Factory turns. |

In a temporary Git repository, a synthetic command produced one tool pair. At three journal positions
the invocation link was absent, active and withdrawn. The Python client, Factory turn selection,
brief assertion reader and fields checked by the demo agreed on those states. Four focused caller tests
also passed. The v2 report kept the assertion ID and left the maker open. It has a vector of source
positions instead of the local `head`, and lacks the v1 `scope` and `invocations` fields.
The collaboration text did not show the explicit link. This case matters even if a sample has few
manual assertions. The full demo was not run.

## How far back can we answer?

The reachable history at `b96bcfff8814` contains 11,488 distinct commits, including 953 merges.
The counts below use the exact candidate ID. A later merge, a rebase or the same patch does
not transfer a receipt. Dates are UTC commit dates. The writer record was pinned separately
at `95b7d9e55ed55af58d9514750da54d485488e750`.

| Evidence | Earliest matching commit | Coverage at these cuts |
|---|---|---|
| Local Git history | 24 Oct · `9c2f2310d682` | 11,488 commits can supply object facts. |
| Direct `LLM-Trace` trailers | 24 Oct · `9c2f2310d682` | 10,509 commits have 26,263 trailer references. 6,933 commits name more than one session and digest pair. |
| Trace log bindings with a cut ID, excluding entries marked withdrawn or withheld | 13 Dec · `7dad57b89ab1` | 5,705 references across 3,274 commits. A transcript cut and a commit command receipt are different records. |
| Writer preparation or landing request | 23 Dec · `4b3471dbc27a` | 1,155 candidates across two recording generations. |
| Origin receipt on that request | 25 Dec · `fc9f6e5aeeea` | 282 candidates. Only seven have a recorded call. All seven precede the restart. |
| Current writer generation | 25 Dec · `29427f864670` | 296 candidates. Of 237 receipts, 226 say unavailable and 11 say excluded. The remaining 59 candidates have no receipt. |

The [writer reader](../../engine/cli/src/provenance/index.rs) clears its index at a new
`LandingRecordStarted`. The current record starts at `a815b5beb708` on line position
`98becd739429`. The previous generation starts at `1769b1158694` and has 859 matching
candidates, 45 with receipts. The earlier records still exist. A new generation cannot
supply a continuous turn window across the break. In the current generation 286 candidates
have an agent actor on at least one request. That weaker fact can identify a requester
even when the exact committing call is unavailable.

### What would be lost by ending older capture?

All 26,263 trailer references resolve to log metadata in the 1,369 manifests at the selected cut.
They identify 13,371 distinct session and digest pairs. There are 29 references on 25 commits with
a withdrawal or withholding marker. **A metadata match establishes neither permission nor byte
availability.** This was a read-only comparison of Git metadata and journal evidence. No private
backup, transcript, log body or external store was opened for an availability test.

Of the 10,509 commits with trailers, **10,227 have no matching writer origin receipt even if
both generations are counted**. Existing trailers would remain if capture stopped today.
For future work, dropping the concurrent names would remove useful discovery leads, including
sessions the writer did not identify as the producer. A name alone cannot assign authorship.
To estimate the size of that change I counted candidates whose preparation and request
records all identify one agent and whose trailers include that same identifier. Both
generations together have 935 such candidates. On 249 of them, retaining only that
requester would drop 1,207 additional references. These name 713 distinct session and
digest pairs. Of those, 666 would no longer appear on any reachable trailer.
Three session identifiers would disappear entirely from trailer search. This is a
counterfactual about discovery. An extra name does not prove simultaneous work or
a contribution, and removing a reference need not remove the archived bytes.

Stopping transcript capture itself would also remove evidence used to inspect the work,
verify redaction and establish custody. The [writer](../../factory/landing/writer_commit.py)
still binds these logs, and [publication checks](../../factory/landing/writer_checks.py)
depend on those bindings.

The [daily backup](../operating-notes.md#the-daily-backup-of-itls-journals) protects local
history and writer refs separately. A clone with manifests does not have the private journal,
pending observations, pair history or local report receipts. [Pinned v2 replay](../../engine/cli/README.md#pin-and-replay-a-commit-report)
also checks repository identity, retained boundaries and current withdrawals. Neither the
first trailer date nor the most recent backup proves that all prior answers can be replayed.
