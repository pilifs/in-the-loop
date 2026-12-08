import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.bulkhead.event.BulkheadEvent;

import java.lang.reflect.Method;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;

/**
 * What every history of this case shares, and the three histories that run on both revisions.
 *
 * A history is public calls on one semaphore bulkhead with one permit, made by Bulkhead.of("one", config) with fair
 * call handling: maxWaitDuration is one day unless the history says zero. Its line is "head | trail". The head is
 * the registered summary. The trail is every checkpoint in order, step[snapshot], where a snapshot reads, through
 * public calls only,
 *   W1=pending|granted|cancelled|rejected(BulkheadFullException)|failed(Type)   each retained future: isDone(),
 *                                         isCancelled() and, once it is done, join() (null is a grant)
 *   available=N                           getMetrics().getAvailableConcurrentCalls()
 *   events=P,R,F  or  trace=P,enter,..    what the recorders appended, in order: P a permitted, R a rejected and F a
 *                                         finished event of the bulkhead named "one"; a trace also holds the marks of
 *                                         a future's own continuation.
 * A step that names a call ends with what the call did: "->true", "->returned", "->threw(Type,the listener's own)"
 * when the object thrown is the one the recorder threw, "->threw(Type:message,cause=the listener's own)" when it is
 * another object whose cause is that one, "->threw(Type)" otherwise.
 *
 * This class makes no call the parent revision lacks: the histories that call acquirePermissionAsync() directly are
 * in AsyncHistories, and the second caller below reaches it by name where Bulkhead declares it.
 */
final class PermitHistories {
    static final Duration DAY = Duration.ofDays(1);
    static final String NAME = "one";

    interface Call {
        void run() throws Throwable;
    }

    /** One bulkhead, its recorders' log, the retained futures W1 to W4 and the trail. */
    static final class Run {
        final Bulkhead b;
        final List<String> log = Collections.synchronizedList(new ArrayList<>());
        final StringBuilder trail = new StringBuilder();
        final CompletableFuture<?>[] w = new CompletableFuture<?>[5];
        final boolean[] returned = new boolean[5];
        String logName = "events";

        Run(Duration wait) {
            b = Bulkhead.of(NAME, BulkheadConfig.custom().maxConcurrentCalls(1).maxWaitDuration(wait).fairCallHandlingStrategyEnabled(true).build());
        }

        int available() {
            return b.getMetrics().getAvailableConcurrentCalls();
        }

        String log() {
            synchronized (log) {
                return String.join(",", log);
            }
        }

        String event(String letter, BulkheadEvent event) {
            return NAME.equals(event.getBulkheadName()) ? letter : letter + "?" + event.getBulkheadName();
        }

        /** One recorder for each event kind, none of which throws. */
        void record() {
            b.getEventPublisher().onCallPermitted(event -> log.add(event("P", event)));
            b.getEventPublisher().onCallRejected(event -> log.add(event("R", event)));
            b.getEventPublisher().onCallFinished(event -> log.add(event("F", event)));
        }

        String snap() {
            StringBuilder text = new StringBuilder();
            for (int i = 1; i < w.length; i++) if (w[i] != null) text.append('W').append(i).append('=').append(state(w[i])).append(' ');
            return text + "available=" + available() + " " + logName + "=" + log();
        }

        void mark(String step) {
            trail.append(trail.length() == 0 ? "" : " ").append(step).append('[').append(snap()).append(']');
        }

        /** The retained futures that hold a permit: granted and not yet returned. */
        String owners() {
            List<String> names = new ArrayList<>();
            for (int i = 1; i < w.length; i++) if (w[i] != null && state(w[i]).equals("granted") && !returned[i]) names.add("W" + i);
            return names.isEmpty() ? "none" : String.join(",", names);
        }

        /** The owner of a granted future returns its permit, once. */
        void giveBack(int i) {
            b.releasePermission();
            returned[i] = true;
            mark("return(W" + i + ")");
        }
    }

    static String state(CompletableFuture<?> future) {
        if (!future.isDone()) return "pending";
        if (future.isCancelled()) return "cancelled";
        try {
            Object value = future.join();
            return value == null ? "granted" : "completed(" + value.getClass().getSimpleName() + ")";
        } catch (CompletionException failed) {
            Throwable cause = failed.getCause();
            return (cause instanceof BulkheadFullException ? "rejected(" : "failed(") + cause.getClass().getSimpleName() + ")";
        }
    }

    static Throwable thrownBy(Call call) {
        try {
            call.run();
            return null;
        } catch (Throwable thrown) {
            return thrown;
        }
    }

    static String type(Throwable thrown) {
        return thrown == null ? "returned" : thrown.getClass().getSimpleName();
    }

    /** What a call did, with the thrown object compared by identity with the one a recorder threw. */
    static String outcome(Throwable thrown, Throwable own) {
        if (thrown == null) return "returned";
        if (thrown == own) return "threw(" + type(thrown) + ",the listener's own)";
        if (own != null && thrown.getCause() == own) return "threw(" + type(thrown) + ":" + thrown.getMessage() + ",cause=the listener's own)";
        return "threw(" + type(thrown) + ")";
    }

    /** X4.3: two acquisitions and two returns of the one permit by synchronous calls. */
    static String serialAcquireRelease() {
        Run r = new Run(DAY);
        r.record();
        StringBuilder counts = new StringBuilder().append(r.available());
        r.mark("start");
        for (int round = 0; round < 2; round++) {
            r.b.acquirePermission();
            counts.append(',').append(r.available());
            r.mark("acquire");
            r.b.releasePermission();
            counts.append(',').append(r.available());
            r.mark("release");
        }
        return "available=" + counts + " events=" + r.log() + " | " + r.trail;
    }

    /** X4.18: the synchronous entry with a permitted recorder that throws after logging; zero wait, so no call blocks. */
    static String syncListenerThrows() {
        Run r = new Run(Duration.ZERO);
        IllegalStateException own = new IllegalStateException("permitted listener");
        r.b.getEventPublisher().onCallPermitted(event -> {
            r.log.add(r.event("P", event));
            throw own;
        });
        r.b.getEventPublisher().onCallRejected(event -> r.log.add(r.event("R", event)));
        r.mark("start");
        Throwable first = thrownBy(r.b::acquirePermission);
        int after = r.available();
        r.mark("first->" + outcome(first, own));
        Throwable second = thrownBy(r.b::acquirePermission);
        r.mark("second->" + outcome(second, own));
        return "first=" + type(first) + " sameException=" + (first == own) + " available=" + after + " second=" + type(second) + " events=" + r.log() + " | " + r.trail;
    }

    /**
     * X4.17: while a holder has the permit, a second caller asks for one on a thread of its own, by
     * acquirePermissionAsync() where Bulkhead declares it and by acquirePermission() where it does not. The caller's
     * thread is then either back from its call or sampled inside it (Thread.getState() and its stack).
     */
    static String secondCaller() throws Exception {
        Run r = new Run(DAY);
        r.b.acquirePermission();
        r.record();
        Method declared = null;
        for (Method method : Bulkhead.class.getMethods()) if (method.getName().equals("acquirePermissionAsync") && method.getParameterCount() == 0) declared = method;
        Method async = declared;
        Object[] got = new Object[2];
        Thread caller = new Thread(() -> {
            try {
                if (async != null) got[0] = async.invoke(r.b);
                else r.b.acquirePermission();
            } catch (Throwable thrown) {
                got[1] = thrown;
            }
        }, "second-caller");
        caller.setDaemon(true);
        caller.start();
        String held = null;
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (held == null && System.nanoTime() < deadline) {
            if (!caller.isAlive()) {
                held = got[1] != null ? "threw(" + got[1] + ")" : "returned(" + (got[0] == null ? "no future" : "future=" + state((CompletableFuture<?>) got[0])) + ")";
            } else if (caller.getState() == Thread.State.TIMED_WAITING || caller.getState() == Thread.State.WAITING) {
                for (StackTraceElement frame : caller.getStackTrace())
                    if (frame.getClassName().endsWith(".SemaphoreBulkhead") && frame.getMethodName().equals("tryEnterBulkhead"))
                        held = caller.getState() + "(in SemaphoreBulkhead.tryEnterBulkhead)";
            }
            if (held == null) Thread.sleep(5);
        }
        if (held == null) held = "unobserved(" + caller.getState() + ")";
        StringBuilder counts = new StringBuilder().append(r.available());
        r.mark("while-held");
        r.b.releasePermission();
        String after;
        if (got[0] != null) {
            after = "future-" + state((CompletableFuture<?>) got[0]);
        } else {
            caller.join(TimeUnit.SECONDS.toMillis(5));
            after = caller.isAlive() ? "caller-still-in-call" : got[1] != null ? "caller-threw(" + got[1] + ")" : "caller-returned";
        }
        counts.append(',').append(r.available());
        r.mark("after-release");
        r.b.releasePermission();
        counts.append(',').append(r.available());
        r.mark("second-caller-returns-permit");
        return "async-entry=" + (async == null ? "absent" : "present") + " wait=" + (async == null ? "acquirePermission" : "acquirePermissionAsync")
                + " caller-while-held=" + held + " after-release=" + after + " available=" + counts + " events=" + r.log() + " | " + r.trail;
    }
}
