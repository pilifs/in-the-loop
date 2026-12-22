# A notified thread that waits to get its monitor back reads as waiting on it

[Caller](public/caller/PublicCaller.java) · [Thread fixture](public/caller/ThreadFixture.java) · [Registered histories](plan.json) · [Deployment](original-deployment.json) · [JVM observations](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json) · [Executed class path](runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/runtime.json)

Spring Boot #52509 makes the plain text thread dump say `waiting on` for a thread whose top frame is `Object.wait0`, which is where a thread in `Object.wait()` stands on Java 19 and later. This run added row U25.6 and registered it before any measurement: a waiting thread that has been notified, and is blocked until it gets its monitor back, would also be called `waiting on` after the merge, and the line would no longer name the thread that holds the monitor. It did. On the same JDK the parent names the owner.

## Reproduce U25.6

Use the pinned `module/spring-boot-actuator` archive with its recorded runtime class path on OpenJDK 25. These are the essential steps of the registered caller.

```java
Object monitor = new Object();
Thread worker = new Thread(() -> {
    synchronized (monitor) {
        while (!released) {
            monitor.wait();           // interruption handling left out
        }
    }
}, name);
worker.start();
// wait until the JDK reports the worker WAITING on the monitor, with Object.wait0 on top

synchronized (monitor) {
    monitor.notifyAll();
    // wait until the JDK reports the worker BLOCKED, Object.wait0 on top, this thread as owner
    String dump = new ThreadDumpEndpoint().textThreadDump();
}
```

The caller reads the worker's block of the dump, found by its name and id. `<target>` is the monitor's identity hash and `<holder>` the calling thread's name and id.

| Pin | State line | Line below the `Object.wait0` frame |
|---|---|---|
| `5ee8f7edb165` (parent) | `java.lang.Thread.State: BLOCKED` | `- waiting to lock <target> (a java.lang.Object) owned by <holder>` |
| `fc1dc39b3426` (landing) | `java.lang.Thread.State: BLOCKED` | `- waiting on <target> (a java.lang.Object)` |

Before each dump the JDK's own management bean reported the worker three times in a row as `BLOCKED` with `java.lang.Object.wait0` on top, waiting for the monitor, owned by the calling thread. It reported the same after the dump.

Two rows bound this one. The control U25.5 starts a worker that has never entered the monitor: both pins say `waiting to lock` and name the owner, so the landing still names an owner for a thread whose top frame is not an `Object` method. U25.7 holds the monitor without notifying: the worker stays `WAITING`, the JDK still reports the calling thread as owner, the parent says `waiting to lock … owned by <holder>` and the landing `waiting on`. There the landing's line is the accurate one.

## Why the revisions differ

Both revisions choose the line from the top frame first. The [parent](https://github.com/spring-projects/spring-boot/blob/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/management/PlainTextThreadDumpFormatter.java#L70-L83) writes `waiting on` when that frame is `Object.wait`. On Java 25 it never is, so the parent falls through to the owner test and writes `waiting to lock … owned by` when the JDK reports an owner, and `parking to wait for` when it reports none. The [landing](https://github.com/spring-projects/spring-boot/blob/fc1dc39b342644ada72cc43f39ad7abde976ac67/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/management/PlainTextThreadDumpFormatter.java#L70-L91) also accepts `wait0`, so every thread inside `Object.wait()` gets `waiting on`, whatever its state. Neither revision reads the thread state when it chooses the line.

## Whose obligation this is

The pull request says the change makes the output match Java 17 again. On a JDK whose top frame is `Object.wait`, both revisions already wrote `waiting on` for a notified, blocked thread, by the same source lines. Under that reading U25.6 is the restored behaviour and no defect. That is the strongest reading against one.

The reading for a defect is the pull request's own yardstick. It contrasts the dump with `jstack`, and for this state the JDK's stack printer does not say `waiting on`: it says [`waiting to re-lock in wait()`](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/hotspot/share/runtime/vframe.cpp#L190-L199). On Java 19 and later the parent's line for this state named the thread that holds the monitor, and after the merge the block of the blocked thread does not. No documentation of the endpoint says what the line below the top frame must be.

## Who can reach it

`ThreadDumpEndpoint.textThreadDump()` is public and is what `/actuator/threaddump` returns for `text/plain`. The receipt is of the direct call. The state arises in ordinary programs: every `notify` leaves the notified thread blocked until the notifying thread leaves its synchronized block, and it lasts as long as that thread keeps the monitor. A reader can still find the owner in the dump, because the owning thread's block lists the monitor as `- locked`. No HTTP request was made, and no application that shows this state in a real dump was looked for.

## Limits and what would reopen this

- One history with a control and one variation, on Temurin 25.0.5+8 and the reconstructed `4.0.10-SNAPSHOT` archives of the pins. No released artifact was run, and no JDK older than 19.
- That Java 17 gives `waiting on` for this state on both revisions is read from the source and was not run.
- The JSON form of the dump carries the thread state and the lock owner as the JDK reports them and is not affected.
- Upstream on 22 December 2026: `main` at `4f153f065644` has the same lines. A search of open and closed issues and pull requests of `spring-projects/spring-boot` for `PlainTextThreadDumpFormatter`, and for thread dump with `waiting`, `BLOCKED` and `jstack`, found no report of this. Related and distinct: #52509 (this change) and #35782 (open, the JSON thread dump format of `jcmd`).
- Reopen on a maintainer statement of what the line should say for a blocked thread inside `Object.wait()`, or on a user who was misled by it. Nothing is prepared for upstream.
