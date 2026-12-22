# Proof Workflow review

Spring Boot #52509 · Distinguish monitor waits from parking in Actuator text dumps

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `U25.6` · Parent says `waiting to lock`, with the monitor and the owning thread → merge says `waiting on` with the monitor and names no owner. The state line says `BLOCKED` on both. The parent `5ee8f7edb165` returned `fixture: state=BLOCKED top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=" java.lang.Thread.State: BLOCKED" top frame=java.lang.Object.wait0 line below="\u0009- waiting to lock <target> (…`. The merge `fc1dc39b3426` returned `fixture: state=BLOCKED top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=" java.lang.Thread.State: BLOCKED" top frame=java.lang.Object.wait0 line below="\u0009- waiting on <target> (a jav…`. [Claim](#remaining-defect--u256) · [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json) · candidate [`RC-19e660450e`](../../../../../review-candidates.md#rc-19e660450e)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U25.1 to U25.4 are the brief’s. Rows U25.5 to U25.7 were added by this run and registered with them, before any measurement. The observations are of ThreadDumpEndpoint called directly on the two pinned module/spring-boot-actuator archives (4.0.10-SNAPSHOT) and Temurin 25.0.5+8 on Linux, for platform threads. On that JDK a thread in `Object.wait` has `Object.wait0` as its top frame, and each row checks this before it reads a dump. A JDK whose top frame is `Object.wait`, virtual threads, an HTTP request to the endpoint and the JSON form of the dump are outside them. A row whose fixture state is not reached says so and reads no dump. Both builds resolved released Spring Framework 7.0.10 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `5ee8f7edb165`.** The original JVM observation was `{"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- parking to wait for <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"}`.

**Landed revision `fc1dc39b3426`.** The original JVM observation was `{"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting on <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b...fc1dc39b342644ada72cc43f39ad7abde976ac67) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52509) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U25.1

Parent says `parking to wait for` → merge says `waiting on`, followed by the monitor's hexadecimal identity and `java.lang.Object`.

Read the lock line below the worker's `Object.wait0` frame.

The worker explicitly entered a monitor wait. Compare with `Integer.toHexString(System.identityHashCode(monitor))` and the independent management snapshot.

Falsifier — The merged block retains the park label, misses the line or names another object.

Alternative implementation — The merged block retains the park label, misses the line or names another object.

Distinguishing public observation — Read the lock line below the worker's `Object.wait0` frame. Parent says `parking to wait for` → merge says `waiting on`, followed by the monitor's hexadecimal identity and `java.lang.Object`.

Independent control — U25.3 — A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller.

Independent control — U25.3

- **parent** · finite original JVM · matched. {"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- parking to wait for <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)
- **fix** · finite original JVM · matched. {"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting on <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)

### Variation · U25.2

Parent still says `parking to wait for` → merge reports `waiting on` for this monitor immediately below the frame.

Change only the `wait` timeout from 0 to 60,000 milliseconds. Require `TIMED_WAITING` with the same top method before sampling.

A timeout changes the thread state while the wait still releases the same monitor.

Falsifier — The merge fixes only indefinite waits or prints the wrong state.

Alternative implementation — The merge fixes only indefinite waits or prints the wrong state.

Distinguishing public observation — Change only the `wait` timeout from 0 to 60,000 milliseconds. Require `TIMED_WAITING` with the same top method before sampling. Parent still says `parking to wait for` → merge reports `waiting on` for this monitor immediately below the frame.

Independent control — U25.3 — A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller.

Independent control — U25.3

- **parent** · finite original JVM · matched. {"return": "fixture: state=TIMED_WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: TIMED_WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- parking to wait for <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)
- **fix** · finite original JVM · matched. {"return": "fixture: state=TIMED_WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: TIMED_WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting on <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)

### Control · U25.3

Both describe `parking to wait for` with the blocker's identity.

Use `LockSupport.park(blocker)` with a plain object and verify the worker has no lock owner and the expected blocker. Unpark during cleanup.

A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller.

Falsifier — Either calls this an object monitor wait or reports another blocker.

Alternative implementation — Either calls this an object monitor wait or reports another blocker.

Distinguishing public observation — Use `LockSupport.park(blocker)` with a plain object and verify the worker has no lock owner and the expected blocker. Unpark during cleanup. Both describe `parking to wait for` with the blocker's identity.

Independent control — A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller.

Independent control — U25.3

- **parent** · finite original JVM · matched. {"return": "fixture: state=WAITING top=jdk.internal.misc.Unsafe.park lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=jdk.internal.misc.Unsafe.park line below=\"\\u0009- parking to wait for <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)
- **fix** · finite original JVM · matched. {"return": "fixture: state=WAITING top=jdk.internal.misc.Unsafe.park lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=jdk.internal.misc.Unsafe.park line below=\"\\u0009- parking to wait for <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)

### Challenge · U25.4

Both structured snapshots show `WAITING`, `Object.wait0` and the same `LockInfo` identity. Only the merged text should describe this as a monitor wait.

While the original wait is stable, match the text against `threadDump().getThreads()` by ID on the same endpoint.

The structured endpoint exposes JVM `ThreadInfo` independently of text formatting.

Falsifier — The text uses a different identity, or structured data for the stable worker loses the monitor.

Alternative implementation — The text could be built from another snapshot or another thread than the structured dump, and a `waiting on` line somewhere in the dump would still be found. Only the block with the worker’s own id, beside the structured record of the same id, shows whose line it is.

Distinguishing public observation — First bring the worker to a state that the JDK’s own management bean reports three times in a row: its thread state, its top frame, the object it waits for and who owns that object. Only then read the endpoint, find the worker’s block by its name and id, and record its state line, its top frame and the line below that frame. Ask the bean again after the dump.

Independent control — U25.3 — A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller.

Independent control — U25.3

- **parent** · finite original JVM · matched. {"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / structured: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- parking to wait for <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)
- **fix** · finite original JVM · matched. {"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / structured: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=none / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting on <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)

### Control · U25.5

Both describe `waiting to lock` with the monitor’s identity, `java.lang.Object` and the owning thread’s name and id.

Hold a plain monitor in the calling thread and start a worker that tries to enter it. Verify the worker is `BLOCKED` on that monitor, owned by the caller, with its own method on top.

A thread that has not entered the monitor is contending for it. Its top frame is no `Object` method, so the changed test does not apply.

Falsifier — Either revision calls this a monitor wait or parking, or names another owner.

Alternative implementation — Either revision calls this a monitor wait or parking, or names another owner.

Distinguishing public observation — Hold a plain monitor in the calling thread and start a worker that tries to enter it. Verify the worker is `BLOCKED` on that monitor, owned by the caller, with its own method on top. Both describe `waiting to lock` with the monitor’s identity, `java.lang.Object` and the owning thread’s name and id.

Independent control — A thread that has not entered the monitor is contending for it. Its top frame is no `Object` method, so the changed test does not apply.

Independent control — U25.5

- **parent** · finite original JVM · matched. {"return": "fixture: state=BLOCKED top=ThreadFixture.enterMonitor lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=\"   java.lang.Thread.State: BLOCKED\" top frame=ThreadFixture.enterMonitor line below=\"\\u0009- waiting to lock <target> (a java.lang.Object) owned by <holder>\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)
- **fix** · finite original JVM · matched. {"return": "fixture: state=BLOCKED top=ThreadFixture.enterMonitor lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=\"   java.lang.Thread.State: BLOCKED\" top frame=ThreadFixture.enterMonitor line below=\"\\u0009- waiting to lock <target> (a java.lang.Object) owned by <holder>\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)

### Remaining defect · U25.6

Parent says `waiting to lock`, with the monitor and the owning thread → merge says `waiting on` with the monitor and names no owner. The state line says `BLOCKED` on both.

Let the worker reach `Object.wait()`. In the calling thread enter the monitor, call `notifyAll()` and keep the monitor. Verify the worker is `BLOCKED` with `Object.wait0` on top and the caller as owner, then read the dump before leaving the monitor.

A notified thread stays in `wait0` until it gets its monitor back, and the JDK reports it as blocked by the thread that holds the monitor. The merged test looks at the top frame alone.

Falsifier — The merge still names the owner for the blocked worker, or the parent already says `waiting on`.

Alternative implementation — The merge could look at the thread state before it calls a frame a monitor wait. A thread blocked on getting its monitor back would then keep the line that names who holds it.

Distinguishing public observation — Let the worker reach `Object.wait()`. In the calling thread enter the monitor, call `notifyAll()` and keep the monitor. Verify the worker is `BLOCKED` with `Object.wait0` on top and the caller as owner, then read the dump before leaving the monitor. Parent says `waiting to lock`, with the monitor and the owning thread → merge says `waiting on` with the monitor and names no owner. The state line says `BLOCKED` on both.

Independent control — U25.3 — A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller.

Independent control — U25.3

- **parent** · finite original JVM · matched. {"return": "fixture: state=BLOCKED top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=\"   java.lang.Thread.State: BLOCKED\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting to lock <target> (a java.lang.Object) owned by <holder>\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)
- **fix** · finite original JVM · matched. {"return": "fixture: state=BLOCKED top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=\"   java.lang.Thread.State: BLOCKED\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting on <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)

### Variation · U25.7

Parent says `waiting to lock`, with the monitor and the owning thread → merge says `waiting on` with the monitor.

Let the worker reach `Object.wait()` and enter its monitor in the calling thread without notifying. Verify the worker is still `WAITING` with the caller reported as the monitor’s owner, then read the dump.

The JDK reports the owner of the monitor a waiting thread waits on whenever some thread holds it. The parent takes its `parking` branch only when there is no owner.

Falsifier — The parent says `parking to wait for` here, or the merge does not say `waiting on`.

Alternative implementation — The parent’s wrong line could always be the `parking` one. With an owner it is the contention line, and a reader of the parent’s dump would look for a thread that waits to enter the monitor.

Distinguishing public observation — Let the worker reach `Object.wait()` and enter its monitor in the calling thread without notifying. Verify the worker is still `WAITING` with the caller reported as the monitor’s owner, then read the dump. Parent says `waiting to lock`, with the monitor and the owning thread → merge says `waiting on` with the monitor.

Independent control — U25.3 — A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller.

Independent control — U25.3

- **parent** · finite original JVM · matched. {"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting to lock <target> (a java.lang.Object) owned by <holder>\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)
- **fix** · finite original JVM · matched. {"return": "fixture: state=WAITING top=java.lang.Object.wait0 lock=<target> (a java.lang.Object) owner=holder / text: blocks=1 state line=\"   java.lang.Thread.State: WAITING\" top frame=java.lang.Object.wait0 line below=\"\\u0009- waiting on <target> (a java.lang.Object)\" / fixture unchanged after the dump=true"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json)

## Preservation and coverage

Registered controls include U25.3, U25.5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.9 minutes after submission.

[`20261222-020556-boot-u21-u25-diagnos-u25-528d68ce` job specification](../../../../../jobs/2026/12/22/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce.json)

[Execution record and original classpath](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/execution.json)

The brief found no earlier thread dump fixture, and this run reuses none. ThreadFixture.java is new in this registration and uses the JDK alone. Its six fixture states were checked on Temurin 25.0.5+8 with no Spring Boot class on the class path, before registration. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
