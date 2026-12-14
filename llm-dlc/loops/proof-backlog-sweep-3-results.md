# Proof backlog sweep 3 · 14 December 2026

**gRPC Java #13083's channel shutdown history is observed on both revisions, as predicted.** After a cancel that completes while `ClientCall.start` waits to register its stream, the parent's channel is shut down and not terminated, and the landed channel terminates inside `shutdown()`. The review is prepared and waits for the landing to be published.

[Machine-readable row](proof-backlog-sweep-3-roster.json) · [Brief](13c-proof-backlog-sweep-3.md) · [Original commission](13-proof-backlog-sweep.md) · [The other 13 assignments](proof-backlog-sweep-2-results.md) · [Case notes][notes]

Brief 13's roster has 14 assignments. Brief 13b gave 13 of them a disposition and left this one held ([its results](proof-backlog-sweep-2-results.md), [its roster](proof-backlog-sweep-2-roster.json), [its job ledger](../../verification/experiments/proof-backlog-sweep/jobs.json)). They are cited here and were not reopened.

## The history

Parent `a74c3982e3d547ce6dc481d9f9e6489c1ce61810`, landed `b73115867acdc501984e037440702a01498cffaa`, assessment `channel-termination-1` beside the [first one][first], which is kept as it was.

The [caller][caller] builds grpc-core's own `ManagedChannelImpl` for a direct address, with the direct executor, default retry and the default pick-first policy, on a transport that stays connecting. One thread runs `ClientCall.start`. The main thread owns the monitor of the channel's stream registry until that thread is blocked on it inside `RetriableStream.start`, completes `ClientCall.cancel`, and lets go. Then `shutdown()`, `awaitTermination(2 s)`, `shutdownNow()`, `awaitTermination(2 s)`.

| Reading | Parent | Landed |
| --- | --- | --- |
| Listener | `CANCELLED` on the cancelling thread, before `start` ends | the same |
| `ClientCall.start` | throws `NullPointerException` in `RetriableStream.start` | returns |
| Streams registered after `start` | 1 | 0 |
| After `shutdown()` | `isShutdown` true, `isTerminated` false | `isShutdown` true, `isTerminated` true |
| `awaitTermination(2 s)` | false: the deadline expires | true |
| Transport told to shut down, factory closed | no, no | yes, yes |
| After `shutdownNow()` | terminated, with 1 still registered | terminated, 0 registered |

- **Termination is read apart from the registry and the listener.** The listener is told the same on both revisions. On the parent the stream is still registered when `shutdownNow()` has terminated the channel.
- **The ordinary shutdown control works on both.** With the same hold released before the cancel, `start` returns with 1 registered, the cancel closes the listener and empties the registry, and `shutdown()` terminates the channel at once. A second control holds nothing and gives the same.
- **Six observations, six predictions matched.** The three histories and their exact strings on each revision were committed before any of them ran. The job's run is their first execution.

## Revisions, bytes and receipts

| What | Identity |
| --- | --- |
| Registration | commit `d38a45880881cd2a5e67f5c237736e187de12f74`; [plan][plan] `8f590d1d5eaf…`; caller source `7a710070a40c…` |
| Setup | reused with no new preparation: `proof-campaign-replays`, landed-tests receipt `82e04fb3505e8362cec1422f6ce16deea6903683c651dcf8d02c9eaebdbac50f` (117 tests), input lock `5bf39a25c5b1…` |
| Job | `20261214-025623-pr-grpc-java-13083-f-review-36330a8f`, passed; receipt `5db4745d92e4…`, recorded in `3bd1f7b59b10` |
| Observations | [`observations.json`][obs] `99582b107bcb…`; [execution][exec] `5fe7741912f0…` |
| JVM | Eclipse Temurin 21.0.13+9, release file `f83f6dcc9660…` |
| `RetriableStream` as loaded | parent `60d42c6a4c4c…`, landed `1966144c04e6…` |
| `ManagedChannelImpl`, its registry, `ClientCallImpl` | `fcd12b4ea823…`, `5f4ddf8b1167…`, `0bc3bc0407df…`, the same on both |

The job built both pins again, offline, on the receipt's bundle. Its six archives are bound to the setup's by their entries. VF-105's decision stands as the user took it: the r8 8.1.44 pins are trust on first use ([decision][r8]).

## Stopping point

The brief stops when the history is observed and published in the ordinary review path, with its exact revisions and a replay command.

- **Observed: reached.** The job passed and its records are collected.
- **Published: not reached, and not this run's to reach.** On the writer's line a review is prepared from the canonical line. `brief_queue.py project-publish` from the run's workspace answers "awaiting canonical case", because the registration is in a commit this run prepared and the watcher has not admitted. The brief has the run land nothing. The publisher's own preparation was run privately on the registration and the collected receipt, and wrote nothing: it gives a review in state `reported`, primary outcome `covered`, six finite original-JVM conclusions, no unexpected difference, and the first line "the change was observed as predicted, on the parent and on the merge". [VF-132][pub] has the command for the watcher after the landing.
- **No filter stop.** The session ran to its end. [VF-061][stop] has the note.

## Cost

| Work | Jobs | Passed | Failed | Elapsed | CPU | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Preparation | 0 | | | | | |
| The review job: two builds and six JVM histories | 1 | 1 | 0 | 164 s | 327.5 s | 2.5 GiB |

The job waited 895 s for a runner. No attempt failed and none was repeated. With 13's and 13b's 36 jobs the campaign stands at 37 submitted and started, 33 passed and 4 failed. Model spend is in the run's record.

## Replay

From the repository root:

```sh
U=https://github.com/grpc/grpc-java/pull/13083
R=b73115867acdc501984e037440702a01498cffaa
K=channel-termination-1

# Read what is registered and collected. No job runs.
python3 llm-dlc/tools/brief_queue.py status "$U" --revision "$R" --assessment "$K"
python3 llm-dlc/tools/project_plan.py check "$U" --assessment "$K"
python3 jobs/pipeline.py view 20261214-025623-pr-grpc-java-13083-f-review-36330a8f

# Run it again as a job: both pins are rebuilt offline on receipt 82e04fb3505e, then the six histories.
python3 llm-dlc/tools/brief_queue.py project-job "$U" --revision "$R" --assessment "$K"
python3 jobs/pipeline.py submit --manifest verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/"$K"/job.manifest.json

# After the landing, from the integration checkout: publish, then read the review.
python3 llm-dlc/tools/brief_queue.py project-publish "$U" --revision "$R" --assessment "$K"
python3 llm-dlc/tools/brief_queue.py report "$U" --revision "$R" --assessment "$K"
```

The first three commands were run by this run. It did not submit a second job. A later job of the same registration takes these observations in place of new ones when nothing they rest on has changed; `ITL_FRESH_OBSERVATIONS=1` in its step asks for new ones.

## Left open, and for the user

- **Publish the review after the landing** ([VF-132][pub]).
- **Other schedules stay open.** This is one hold point and one order of the two calls. A cancel that arrives before `RetriableStream.start` has stored its listener is not exercised, nor is any other interleaving. What would justify more: a question about that earlier window, which needs a hold no monitor gives, so a debugger-held thread or the schedule explorer on a smaller scenario.
- **A ready transport and a stream in flight are outside this history.** grpc-core ships no transport, and the caller's never becomes ready. A history on `grpc-inprocess` needs that module prepared at both pins, which is a setup request.
- **The parent's wait is bounded at 2 s.** That nothing left could terminate that channel later is read from the source.
- **Nothing to file upstream.** The parent's behaviour is what the pull request repaired, and no defect was found on the landed revision in this history. Filing is the user's call in any case.
- **Brief 13's held entry and its stopped session are as they were.** Nothing of the sessions the brief names was opened or read.

[notes]: ../../verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/channel-termination-1/evidence-notes.md
[first]: ../../verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/evidence-notes.md
[caller]: ../../verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/channel-termination-1/public/caller/PublicCaller.java
[plan]: ../../verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/channel-termination-1/plan.json
[obs]: ../../verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/channel-termination-1/runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json
[exec]: ../../verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/channel-termination-1/runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/execution.json
[r8]: ../../verification/findings.md#vf-105-grpc-13083s-r8-files-are-taken-by-digests-pinned-on-first-receipt
[pub]: ../../verification/findings.md#vf-132-two-qualified-release-reviews-wait-for-a-landing-to-be-published-and-a-run-on-the-writer-line-cannot-publish-or-reuse-one-itself
[stop]: ../../verification/findings.md#vf-061-openais-filter-stops-clustered-on-raw-bytecode-lean-work-precautions-for-more-lean-work
