# Skip callbacks and the test log

Each call constructs a separate in-memory job and step. The [caller](public/caller/PublicCaller.java) registers an object with no typed listener interface. In J08.4 three fresh listeners each have a single annotation. This distinguishes independent discovery from a proxy that works for all callbacks only when one particular annotation is present.

The write phase throws before recording a successful write. A read failure consumes the token before throwing. Each failing step therefore has exactly one read, one process and one write skip. The phase counts stayed the same on the parent, where the callbacks were silent.

[Caller observations](runs/20261215-000136-spring-04-batch-obse-j08-a1bd335c/observations.json) · [Plan and control](plan.json)

## Four memory messages

The collector recorded four occurrences of `OutOfMemoryError: Simulated OOM`. All four came from the upstream test that deliberately throws this error to check retry behaviour. The [parent test](https://github.com/spring-projects/spring-batch/blob/980f8ccd7a4371108a890c1ee9204cdac7370b2e/spring-batch-core/src/test/java/org/springframework/batch/core/step/item/ChunkOrientedStepTests.java#L174-L203) and [landing test](https://github.com/spring-projects/spring-batch/blob/abb16b8b795846ce2f7661636e23bc3b19e3de98/spring-batch-core/src/test/java/org/springframework/batch/core/step/item/ChunkOrientedStepTests.java#L245-L274) include that throw. The job completed, the collector verified the outputs and all eight caller observations matched. Peak usage was 1.8 GiB.
