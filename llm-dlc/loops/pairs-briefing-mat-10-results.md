# Synthetic briefing requests · Factory checks on 27 December 2026

The final service revision is `1d97792085ef2e7536d5dc2924e8cf09ff47d8fa`.
The independent test additions are in `8f3f2de4b182524bccd8fc4719f1dab61dd7a5a9`.
Both use the same frozen contract. The timings below identify the measured
revision separately. The later changes distinguish a paused advisor, handle
reads across projection replay and recover a transient write failure.

The [isolated source](../../factory/pair-briefing-requests.md) at
`327b5cd46179deff639eb2bc7c4063c02b323910` accepted all 52 review intents
and published 52 valid answers. The slowest acceptance took 195 ms against a
two-second upstream deadline. This is adequate for the expected 5 to 16 reads a
minute from a tab. It does not establish capacity for many synchronized tabs.

## Measurements

Three bounded local runs used 64 fictional pairs, a general subject, 62 links
and two items. Each used its own directory, Work repository, broker, private
socket and client with the frozen v1 checker. Times are milliseconds, with
nearest-rank p95. Socket timings run from connection through end of response,
excluding subsequent validation by the test client. The concurrent trial started
one GET and one selected-64 POST together at a barrier.

| Operation | Count | Median | p95 | Maximum |
|---|---:|---:|---:|---:|
| Read briefing | 32 | 57.8 | 69.5 | 74.9 |
| Accept selected review | 20 | 90.6 | 107.1 | 110.1 |
| Read during acceptance | 20 | 88.0 | 99.7 | 110.4 |
| Accept during read | 20 | 163.2 | 191.7 | 194.7 |
| Read active list, direct run | 20 | 67.5 | 103.5 | 109.3 |
| Read terminal list, direct run | 20 | 70.3 | 109.5 | 113.3 |
| Submit report to first validated warning | 12 | 335 | 384 | 384 |
| Queued receipt creation to script start | 12 | 310 | 425 | 425 |
| Script CPU for changed subjects | 12 | 0.445 | 0.566 | 0.566 |
| Script return to publication acknowledgement | 12 | 583 | 1,281 | 1,281 |
| Script return to first validated changed reading | 12 | 666 | 1,362 | 1,362 |

Each of the 12 report cycles marked 61 pairs as changed, hid the reporting
pair's summary and restored 61 updated results on review. These timings use
immediate claim, submission, publication and reread. They exclude scheduler,
scripted delay, polling and page rendering. Each request spent one script call,
zero model calls. A replay of the first accepted intent returned its existing
receipt. The script CPU measurement uses thread time around the review only.

The 32 direct reads used 2.6454 CPU seconds including client checks. At 5 to
16 such reads per minute that is about 0.69 to 2.20 percent of one core.
Peak memory was 31.3 MB. The longest trial took 24.4 seconds. Host load varies.
The fixture allows 120 reads per session per minute. Its separate cap of 30
new reviews per minute is a rehearsal setting only.

## Independent effects

- Three simultaneous launches on the same code completed 179 local socket
  exchanges, including six v2 reads, 60 scene controls, three lost responses
  recovered by ID and 15 expected refusals. Six reviews published, three were
  partial and three failed as requested. Another three launches handled 72
  synchronized read and command overlaps in 150 exchanges. All six cleaned up
  on SIGINT. No browser or actual board listener participated.
- Twenty-four interrupted runs reconstructed the broker, source and journal
  after injected stops or changes around admission, claim, input capture,
  answer storage, SQLite commit, publication and settlement. They included
  arrivals before and after publication, loss of a lease and deadline passage.
  Nineteen published, two were partial, two failed without another delivery
  and one uncommitted input ended as superseded under a fresh epoch. Each
  released the slot, accepted the next request and spent at most one review.
  These are object reconstructions in the same private directory. They do not
  simulate a hard power failure.
- Four further checks restored an older private ledger or Work repository
  under queued or claimed work. No orphan was delivered. Every subsequent
  request published and released the slot.
- The final service revision passed all 24 restart and four restore cases again.
  In a separate check of reads across 12 rebuilds, a paired reader received
  24 successes and 116 temporary refusals. It stayed paired through every
  replay. A subsequent revocation ended the session.
- The [launcher check](../../factory/test_pair_briefing_rehearsal.py) watches
  imports and process launches while serving both sockets and publishing a review.
  Only the fixed Work operations ran. No message, approval, assignment, dispatch
  group mutation or publication under a lost lease was observed. The separate
  [broker checks](../../factory/test_pair_briefing_requests.py) distinguish the
  explicit group scene change from a review and cover omitted items and old owners.

## Scope

The [strategy](../regressions/strategies/pair-briefing-requests.json) names
the individual checks. The quick selector can defer cases over its timing
threshold. No slow sweep, live input, real session, installed service, viewer
script or browser test was run in this round. The joint rehearsal needs the
reviewed revision on the writer line first. Browser authorization remains a
separate decision.

## Interrupted epoch change

Review of the first handoff at `09a2875741a528fc4805882db5c02da37ee88b29`
found that one failed ledger or witness write during a rebuild or revocation
left the source closed. Continuing the supervisor for 400 simulated seconds
did not reopen it. An explicit withdrawal followed by reopening did recover.
The slot was released and no withdrawn document was disclosed.

The new guard injected a single failed ledger save or projection write for each
of rebuild, revoke and withdrawal. All six cases failed on the original code
because a tick never completed the epoch change. The same guard passed after
routing control, startup and supervisor recovery through the same operation.
A second tick left the epoch alone. A retained hold continued to refuse pairing.

A separate run with the actual disposable register and Work journal interrupted
the first, second or third ledger or witness write with an active lease for each
of those three controls. All 18 cases freed the slot, refused the old answer
and presented a fresh epoch. Rebuild kept the original session. Revocation and
withdrawal ended it. Withdrawal required an explicit reopening.

The independent reviewer also reported no duplicate review, mismatched
receipt or blocked next request after 700 injected process kills. In 450
invented histories covering 54,000 steps, the reviewer reported no remaining
violation. These checks were separate from the timed trials and the quick
selector. An interrupted initial setup still needs a new disposable home.
