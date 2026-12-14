# Proof Workflow review

Read whether the production channel terminates after shutdown() when a cancel completed while start waited to register its stream

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** One call, one hold point and one order of the two calls. Other interleavings of start and cancel, a cancel that arrives before RetriableStream.start has stored its listener, retry and hedging policies, and a channel with a ready transport or a stream in flight are outside this history.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `a74c3982e3d5`.** The original JVM observation was `{"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start held at io.grpc.internal.ManagedChannelImpl$UncommittedRetriableStreamsRegistry.add inside RetriableStream.start; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; hold released; start threw java.lang.NullPointerException at io.grpc.internal.RetriableStream.start; registered=1; shutdown returned: isShutdown=true isTerminated=false state=SHUTDOWN; awaitTermination(2s)=false transports=1 streams=0 transportShutDown=false factoryClosed=false registered=1; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=1"}`.

**Landed revision `b73115867acd`.** The original JVM observation was `{"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start held at io.grpc.internal.ManagedChannelImpl$UncommittedRetriableStreamsRegistry.add inside RetriableStream.start; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; hold released; start returned; registered=0; shutdown returned: isShutdown=true isTerminated=true state=SHUTDOWN; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0"}`.

[Landed comparison](https://github.com/grpc/grpc-java/compare/a74c3982e3d547ce6dc481d9f9e6489c1ce61810...b73115867acdc501984e037440702a01498cffaa) · [Submitted PR](https://github.com/grpc/grpc-java/pull/13083) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · termination-after-early-cancel

After a cancel that completes while ClientCall.start waits to register its stream, shutdown() terminates the channel at once on the landed revision. On the parent, start then throws NullPointerException, the stream stays registered, and the channel is shut down but not terminated when the 2 s deadline expires; shutdownNow() terminates it. On both, the listener is told CANCELLED before start ends.

One unary call on a ManagedChannelImpl that ManagedChannelImplBuilder builds for a direct address, with the direct executor, retry as it is by default, the default pick-first policy and one transport that is still connecting. A second thread runs ClientCall.start. The main thread owns the monitor of the channel's stream registry until that thread is blocked on it inside RetriableStream.start, completes ClientCall.cancel, and lets go. Then shutdown(), awaitTermination(2 s), shutdownNow() and awaitTermination(2 s), on the main thread.

The parent's start adds its start entry to a buffer the cancel's commit has already cleared, after it has registered a stream nothing is left to remove; the channel shuts its delayed transport down only once that registry is empty. The landed start runs the post-commit step again after registering. The first assessment read the upstream fixture's own registry and one close of its listener, on no channel.

Falsifier — The parent's channel is terminated after shutdown(), or its start returns. The landed channel is not terminated after shutdown(), its start throws, or its registry still holds the stream. Either listener is not told CANCELLED.

Alternative implementation — What the registry holds decides nothing by itself: the parent's channel could terminate with the stream still registered, or the landed channel could stay open with an empty registry.

Distinguishing public observation — isTerminated() and awaitTermination(2 s) after shutdown(), with the transport's and the transport factory's own record of being shut down and closed, read beside the registry's size and the listener's callbacks, each at the same points of the history.

Independent control — The same hold released before the cancel: start returns, the cancel closes the listener and empties the registry, and shutdown() terminates the channel at once on both revisions.

Independent control — termination-after-ordinary-cancel

- **parent** · finite original JVM · matched. {"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start held at io.grpc.internal.ManagedChannelImpl$UncommittedRetriableStreamsRegistry.add inside RetriableStream.start; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; hold released; start threw java.lang.NullPointerException at io.grpc.internal.RetriableStream.start; registered=1; shutdown returned: isShutdown=true isTerminated=false state=SHUTDOWN; awaitTermination(2s)=false transports=1 streams=0 transportShutDown=false factoryClosed=false registered=1; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=1"} [Evidence](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json)
- **fix** · finite original JVM · matched. {"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start held at io.grpc.internal.ManagedChannelImpl$UncommittedRetriableStreamsRegistry.add inside RetriableStream.start; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; hold released; start returned; registered=0; shutdown returned: isShutdown=true isTerminated=true state=SHUTDOWN; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0"} [Evidence](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json)

### Control · termination-after-ordinary-cancel

With the same hold released before the cancel, start returns with the stream registered, the cancel closes the listener with CANCELLED and empties the registry, and shutdown() terminates the channel at once, on both revisions.

One unary call on a ManagedChannelImpl that ManagedChannelImplBuilder builds for a direct address, with the direct executor, retry as it is by default, the default pick-first policy and one transport that is still connecting. A second thread runs ClientCall.start. The main thread owns the registry's monitor until that thread is blocked on it inside RetriableStream.start and lets go; ClientCall.cancel follows once start has returned. Then shutdown(), awaitTermination(2 s), shutdownNow() and awaitTermination(2 s), on the main thread.

A call cancelled after it started is the order every caller of ClientCall is promised. It goes through the same registry, the same pending stream of the delayed transport and the same shutdown, and neither revision changed it.

Falsifier — Either channel is not terminated after shutdown(), either start throws, the registry is not empty after the cancel, or the two revisions differ.

Alternative implementation — The hold, the reflection or the caller's transport could by themselves keep a channel from terminating, or make start throw.

Distinguishing public observation — The whole history with the hold in place and the cancel moved after start's return.

Independent control — The same history with no hold at all: start, cancel, shutdown, on both revisions.

Independent control — termination-after-ordinary-cancel

- **parent** · finite original JVM · matched. {"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start held at io.grpc.internal.ManagedChannelImpl$UncommittedRetriableStreamsRegistry.add inside RetriableStream.start; hold released; start returned; registered=1; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; shutdown returned: isShutdown=true isTerminated=true state=SHUTDOWN; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0"} [Evidence](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json)
- **fix** · finite original JVM · matched. {"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start held at io.grpc.internal.ManagedChannelImpl$UncommittedRetriableStreamsRegistry.add inside RetriableStream.start; hold released; start returned; registered=1; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; shutdown returned: isShutdown=true isTerminated=true state=SHUTDOWN; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0"} [Evidence](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json)

### Control · termination-without-hold

With no hold, start returns with the stream registered, the cancel closes the listener with CANCELLED and empties the registry, and shutdown() terminates the channel at once, on both revisions.

One unary call on a ManagedChannelImpl that ManagedChannelImplBuilder builds for a direct address, with the direct executor, retry as it is by default, the default pick-first policy and one transport that is still connecting. A second thread runs ClientCall.start to its end; ClientCall.cancel follows on the main thread. Then shutdown(), awaitTermination(2 s), shutdownNow() and awaitTermination(2 s), on the main thread.

The ordinary shutdown of a channel whose one call was cancelled, with nothing of the caller's between start and the registry.

Falsifier — Either channel is not terminated after shutdown(), either start throws, the registry is not empty after the cancel, or the two revisions differ.

Alternative implementation — A channel built on the caller's transport could fail to terminate whatever its calls did.

Distinguishing public observation — The whole history with nothing held: start, cancel, shutdown.

Independent control — The same history with the hold in place and released before the cancel.

Independent control — termination-without-hold

- **parent** · finite original JVM · matched. {"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start returned; registered=1; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; shutdown returned: isShutdown=true isTerminated=true state=SHUTDOWN; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0"} [Evidence](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json)
- **fix** · finite original JVM · matched. {"return": "channel=io.grpc.internal.ManagedChannelImpl call=io.grpc.internal.ClientCallImpl state=CONNECTING transports=1 streams=0 transportShutDown=false factoryClosed=false registered=0; start returned; registered=1; listener.onClose CANCELLED \"cancelled by the caller\" on main; cancel returned; registered=0; shutdown returned: isShutdown=true isTerminated=true state=SHUTDOWN; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0; shutdownNow returned: isTerminated=true; awaitTermination(2s)=true transports=1 streams=0 transportShutDown=true factoryClosed=true registered=0"} [Evidence](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/observations.json)

## Preservation and coverage

Registered controls include termination-after-ordinary-cancel, termination-without-hold.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.7 minutes after submission.

[`20261214-025623-pr-grpc-java-13083-f-review-36330a8f` job specification](../../../../../../../jobs/2026/12/14/20261214-025623-pr-grpc-java-13083-f-review-36330a8f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/fresh-builds.json)

- fix grpc-api-1.86.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix grpc-context-1.86.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix grpc-core-1.86.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent grpc-api-1.86.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent grpc-context-1.86.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent grpc-core-1.86.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/execution.json)

The first assessment read the upstream fixture's registry and listener and left the production channel's termination open. This one reads the channel's own termination, with the registry and the listener beside it.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
