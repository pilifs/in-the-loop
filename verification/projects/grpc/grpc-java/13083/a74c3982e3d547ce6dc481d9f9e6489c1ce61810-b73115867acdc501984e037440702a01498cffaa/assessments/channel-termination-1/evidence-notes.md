# Channel termination after a cancel that completes while start waits to register

The [caller](public/caller/PublicCaller.java) builds grpc-core's own `ManagedChannelImpl` through `ManagedChannelImplBuilder` for a direct address, with the direct executor, retry as it is by default and the default pick-first policy. It makes one unary call. One thread runs `ClientCall.start`. The main thread cancels the call, then calls `shutdown()`, `awaitTermination(2 s)`, `shutdownNow()` and `awaitTermination(2 s)`.

**The trigger.** In the first history the main thread owns the monitor of the channel's stream registry before `start` begins. It waits until the starting thread is blocked on that monitor at `ManagedChannelImpl$UncommittedRetriableStreamsRegistry.add`, inside `RetriableStream.start`, completes `ClientCall.cancel`, and lets go. The JVM's own thread record names the monitor, its owner and the frame: the caller goes on only when the monitor and the owner are the ones it holds, and records the frame. The second history holds and lets go the same way and cancels after `start` has returned. The third holds nothing.

Three things are read apart, at the same points of each history: what the listener was told and on which thread, what the registry holds, and whether the channel terminated. Termination is read from the channel (`isTerminated`, `awaitTermination`), from the transport (was it told to shut down) and from the transport factory (was it closed, which the channel does when it terminates).

| History | Revision | Listener | `start` | Registered after `start` | `isTerminated` after `shutdown()` | `awaitTermination(2 s)` | Transport shut down, factory closed | After `shutdownNow()` |
| --- | --- | --- | --- | ---: | --- | --- | --- | --- |
| Cancel while `start` is held | parent | `CANCELLED`, on the cancelling thread, before `start` ends | throws `NullPointerException` in `RetriableStream.start` | 1 | false | false, the deadline expires | no, no | terminated, 1 still registered |
| Cancel while `start` is held | landed | `CANCELLED`, on the cancelling thread, before `start` ends | returns | 0 | true | true | yes, yes | terminated, 0 registered |
| Hold released, then cancel | both | `CANCELLED`, on the cancelling thread, after `start` returned | returns | 1, and 0 after the cancel | true | true | yes, yes | terminated, 0 registered |
| No hold | both | `CANCELLED`, on the cancelling thread, after `start` returned | returns | 1, and 0 after the cancel | true | true | yes, yes | terminated, 0 registered |

All six observations are the strings registered beforehand, character for character. [Observations](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json) · [Execution record](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/execution.json)

## What each reading says by itself

- **The listener does not tell the two revisions apart.** Both are told `CANCELLED` with the caller's own description, inside `cancel`, while `start` is still held. On the parent that close is followed by an exception from `start`.
- **The parent's `start` throws.** The thread that called `ClientCall.start` gets a `NullPointerException` whose first frame is `RetriableStream.start`, after the stream has been registered. The landed `start` returns.
- **The registry and termination are different facts.** On the parent the stream is still registered after `shutdownNow()` has terminated the channel: 1 registered, and terminated.
- **The parent's channel is shut down and not terminated.** `isShutdown()` is true and the state is `SHUTDOWN`, while `isTerminated()` is false, the 2 s deadline expires, the connecting transport is never told to shut down and the factory is not closed. `shutdownNow()` then terminates it at once. The landed channel terminates inside `shutdown()`.
- **The hold changes nothing by itself.** With the hold released before the cancel, and with no hold, both revisions give one and the same history apart from the two lines of the hold.

## The bytes that ran

Each observation names the class the JVM loaded and the archive it came from. [Setup and original bytes](handoff.json) · [Launch order](original-deployment.json)

| Class | Parent | Landed |
| --- | --- | --- |
| `io.grpc.internal.RetriableStream` | `60d42c6a4c4c…` | `1966144c04e6…` |
| `io.grpc.internal.ManagedChannelImpl` | `fcd12b4ea823…` | the same |
| `io.grpc.internal.ManagedChannelImpl$UncommittedRetriableStreamsRegistry` | `5f4ddf8b1167…` | the same |
| `io.grpc.internal.ClientCallImpl` | `0bc3bc0407df…` | the same |
| `PublicCaller` | `254fc27efce7…` | the same |

The job built both pins again, offline, on the bundle of receipt `82e04fb3505e`, with Temurin 21.0.13+9. Its six archives have other bytes than the setup's and the same entries, name for name and content for content ([build differences](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/fresh-builds.json)). The class path is the receipt's resolved runtime scope of module `core`: grpc-core, grpc-context, grpc-api and eleven dependencies.

## What the caller adds, and what ran before registration

grpc-core ships no transport. The caller's transport stays connecting for the whole history and ends when it is told to, and no stream reaches it (`streams=0` in every observation). The hold and the registry's size use reflection on two private fields of the channel. No class of grpc-core is replaced or changed.

Before the three histories were registered, three things ran in the session and nothing else:

- the caller was compiled against both sides' archives, to the same bytes;
- the hold and the reading of the blocked thread were tried on a stand-in with no gRPC class;
- the caller's channel and transport alone were run once on the landed archives, with a call created and never started: it reached `CONNECTING` with one transport and terminated at `shutdown()`. No `start` and no `cancel` ran.

The predictions were written from the two revisions' sources and committed with the job (`d38a45880881`). The job's run is the first execution of any of the three histories.

## What stays open

- **Other schedules.** This is one hold point and one order. A cancel that arrives before `RetriableStream.start` has stored its listener, and every other interleaving of the two calls, is not exercised. The first assessment's obligation on unrestricted scheduling is as it was.
- **Other channels.** A ready transport, a stream in flight, a retry or hedging policy and an executor other than the direct one are outside this history.
- **Beyond the deadline.** The parent's wait is bounded at 2 s. That nothing left in the history could terminate that channel later is read from the source, not observed.

The [first assessment](../../evidence-notes.md) is kept as it was: 60 landed recorder tests, three transplanted histories that stopped on the parent at a `NullPointerException`, and the fixture's own membership.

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
```

A later job of the same registration takes these observations in place of new ones when nothing they rest on has changed, and says so in its execution record; `ITL_FRESH_OBSERVATIONS=1` in its step asks for new ones. The run that wrote this page read the collected records and did not submit a second job.
