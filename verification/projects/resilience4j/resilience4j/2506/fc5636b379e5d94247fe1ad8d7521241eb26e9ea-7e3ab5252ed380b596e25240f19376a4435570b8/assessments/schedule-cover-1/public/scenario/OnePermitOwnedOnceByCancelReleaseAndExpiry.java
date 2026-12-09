import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.bulkhead.event.BulkheadEvent;
import io.github.resilience4j.core.EventConsumer;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RunnableScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/**
 * X4.19 of Resilience4j #2506: one permit is owned exactly once, whichever of a cancellation, a release and W1's
 * expiry wins.
 *
 * The state is X4.6's: a fair one-permit bulkhead with a one-day wait, H holding the permit, W1 and then W2 queued
 * by `acquirePermissionAsync()`. Three actors, one call each: actor 0 is H's `releasePermission()`, actor 1 is
 * `W1.cancel(false)`, actor 2 is T, which calls `run()` once on the timeout task the bulkhead itself scheduled for
 * W1. The semaphore, the queue, the futures, the grant loop and the timeout action are the bulkhead archive's own,
 * and the task is the JDK's.
 *
 * What is shaped, as the card allows (the timeout is gated with logical time): before the first request the
 * bulkhead's shared timeout scheduler (the field of its internal SchedulerFactory) is given a JDK
 * ScheduledThreadPoolExecutor whose thread factory makes no thread. The bulkhead's own `schedule` calls queue W1's
 * and W2's real timeout tasks on it and no worker exists that could run one. W1's deadline is the point at which
 * the schedule lets T run that task; nothing waits for a clock. W2's task is never run, and the observation says
 * `timer=W2-ran` if it ran all the same.
 *
 * One order the contract leaves open: when the expiry wins, its rejected event and W2's permitted event are
 * published by two threads, so `R,P` and `P,R` are both allowed while the calls overlap. If T had returned before H
 * began, `P,R` is a violation: T sets a flag when its call has returned, H reads it before its own call, and the
 * observation then ends in `forbidden=...`. The flag orders nothing: it is one volatile store and one volatile read.
 */
public final class OnePermitOwnedOnceByCancelReleaseAndExpiry {
    static History registered;

    static void setup() throws Exception {
        // class initialization and linkage on throwaway receivers: each of the three winners, through its returns
        History expiryFirst = new History();
        expiryFirst.expireFirstWaiter();
        expiryFirst.cancelFirstWaiter();
        expiryFirst.releaseByHolder();
        String one = expiryFirst.observe();
        History cancelFirst = new History();
        cancelFirst.cancelFirstWaiter();
        cancelFirst.expireFirstWaiter();
        cancelFirst.releaseByHolder();
        String two = cancelFirst.observe();
        History releaseFirst = new History();
        releaseFirst.releaseByHolder();
        releaseFirst.expireFirstWaiter();
        releaseFirst.cancelFirstWaiter();
        String three = releaseFirst.observe();
        expiryFirst.clock.shutdownNow();
        cancelFirst.clock.shutdownNow();
        releaseFirst.clock.shutdownNow();
        // and a timeout task that runs to its normal end, which no whole-call order gives: in the interval T can run W1's
        // task after another actor decided W1 and before that actor cancelled the task
        ScheduledThreadPoolExecutor spare = new ScheduledThreadPoolExecutor(1, task -> null);
        RunnableScheduledFuture<?> idle = (RunnableScheduledFuture<?>) spare.schedule(new Idle(), 1, TimeUnit.DAYS);
        idle.run();
        spare.shutdownNow();
        if (!idle.isDone() || idle.isCancelled()) {
            throw new IllegalStateException("the spare timeout task did not run to its normal end");
        }
        if (!one.startsWith("cancel=false W1=expired(BulkheadFullException) W2=granted available=0 events=R,P returned=W2 final=1")
                || !two.startsWith("cancel=true W1=cancelled W2=granted") || !three.startsWith("cancel=false W1=granted W2=pending")) {
            throw new IllegalStateException("the three whole-call orders gave: " + one + " | " + two + " | " + three);
        }
        registered = new History();
    }

    static void actor0() {
        registered.releaseByHolder();
    }

    static void actor1() {
        registered.cancelFirstWaiter();
    }

    static void actor2() {
        registered.expireFirstWaiter();
    }

    static String observe() {
        return registered.observe();
    }

    /** One fresh receiver in the registered state, the three calls, and the readback. */
    static final class History {
        final ScheduledThreadPoolExecutor clock;
        final Bulkhead bulkhead;
        final Trail events = new Trail();
        final CompletableFuture<Void> w1, w2;
        final RunnableScheduledFuture<?> firstTimeout, secondTimeout;
        volatile String release = "not-ended";
        volatile String cancel = "not-ended";
        volatile String expiry = "not-ended";
        volatile boolean expiryReturned;
        volatile boolean releaseBeganAfterExpiryReturned;

        History() throws Exception {
            clock = logicalClock();
            bulkhead = Bulkhead.of("one", BulkheadConfig.custom().maxConcurrentCalls(1).maxWaitDuration(Duration.ofDays(1))
                    .fairCallHandlingStrategyEnabled(true).build());
            bulkhead.acquirePermission();                                                   // H
            bulkhead.getEventPublisher().onCallPermitted(new Recorder<>(events, "P")).onCallRejected(new Recorder<>(events, "R"))
                    .onCallFinished(new Recorder<>(events, "F"));
            w1 = bulkhead.acquirePermissionAsync();
            Object[] afterFirst = clock.getQueue().toArray();
            w2 = bulkhead.acquirePermissionAsync();
            Object[] afterSecond = clock.getQueue().toArray();
            if (afterFirst.length != 1 || afterSecond.length != 2 || (afterSecond[0] != afterFirst[0] && afterSecond[1] != afterFirst[0])) {
                throw new IllegalStateException("the bulkhead queued " + afterFirst.length + " and then " + afterSecond.length + " timeouts on the logical clock");
            }
            firstTimeout = (RunnableScheduledFuture<?>) afterFirst[0];
            secondTimeout = (RunnableScheduledFuture<?>) (afterSecond[0] == afterFirst[0] ? afterSecond[1] : afterSecond[0]);
            if (w1 == w2 || w1.isDone() || w2.isDone() || available() != 0 || !events.read().equals("none") || clock.getPoolSize() != 0
                    || firstTimeout.isDone() || secondTimeout.isDone()) {
                throw new IllegalStateException("not the registered state: W1 " + decision(w1) + ", W2 " + decision(w2) + ", available "
                        + available() + ", events " + events.read() + ", workers " + clock.getPoolSize());
            }
        }

        void releaseByHolder() {
            releaseBeganAfterExpiryReturned = expiryReturned;
            try {
                bulkhead.releasePermission();
                release = "returned";
            } catch (Throwable thrown) {
                release = "threw(" + thrown.getClass().getSimpleName() + ")";
            }
        }

        void cancelFirstWaiter() {
            try {
                cancel = w1.cancel(false) ? "true" : "false";
            } catch (Throwable thrown) {
                cancel = "threw(" + thrown.getClass().getSimpleName() + ")";
            }
        }

        /** T: the timeout task the bulkhead scheduled for W1, run once, on this thread. */
        void expireFirstWaiter() {
            try {
                firstTimeout.run();
                expiry = "returned";
            } catch (Throwable thrown) {
                expiry = "threw(" + thrown.getClass().getSimpleName() + ")";
            }
            expiryReturned = true;
        }

        int available() {
            return bulkhead.getMetrics().getAvailableConcurrentCalls();
        }

        /** The one decision a request reached, from its future alone; a pending future is not joined. */
        static String decision(CompletableFuture<Void> request) {
            if (!request.isDone()) {
                return "pending";
            }
            if (request.isCancelled()) {
                return "cancelled";
            }
            try {
                return request.join() == null ? "granted" : "granted(not-null)";
            } catch (CompletionException failed) {
                Throwable cause = failed.getCause();
                return (cause instanceof BulkheadFullException ? "expired(" : "failed(") + (cause == null ? "no-cause" : cause.getClass().getSimpleName()) + ")";
            } catch (RuntimeException other) {
                return "failed(" + other.getClass().getSimpleName() + ")";
            }
        }

        /** A successful owner's return, made once by the observer: what it threw, or nothing. */
        String returned(String owner) {
            try {
                bulkhead.releasePermission();
                return owner;
            } catch (Throwable thrown) {
                return owner + ":threw(" + thrown.getClass().getSimpleName() + ")";
            }
        }

        String observe() {
            String releaseSeen = release, cancelSeen = cancel, expirySeen = expiry;
            String first = decision(w1), second = decision(w2);
            int free = available();
            String published = events.read();
            StringBuilder seen = new StringBuilder("cancel=" + cancelSeen + " W1=" + first + " W2=" + second + " available=" + free
                    + " events=" + published);
            if (!releaseSeen.equals("returned")) {
                seen.append(" release=").append(releaseSeen);
            }
            if (!expirySeen.equals("returned")) {
                seen.append(" expiry=").append(expirySeen);
            }
            boolean ended = !releaseSeen.equals("not-ended") && !cancelSeen.equals("not-ended") && !expirySeen.equals("not-ended");
            int owners = (first.equals("granted") ? 1 : 0) + (second.equals("granted") ? 1 : 0);
            if (!ended) {
                return seen.append(" blocked").toString();                              // nothing is returned or settled here
            }
            if (free + owners != 1) {
                return seen.append(" owners=").append(owners).append(" ledger=broken").toString();
            }
            if (first.equals("granted")) {
                seen.append(" returned=").append(returned("W1"));
                second = decision(w2);
                seen.append(" W2-after=").append(second).append(" available-after=").append(available())
                        .append(" events-after=").append(events.read());
                if (second.equals("granted")) {
                    seen.append(" returned-last=").append(returned("W2"));
                }
            } else if (second.equals("granted")) {
                seen.append(" returned=").append(returned("W2"));
            } else {
                seen.append(" returned=none");
            }
            seen.append(" final=").append(available());
            if (first.startsWith("expired") && published.equals("P,R") && releaseBeganAfterExpiryReturned) {
                seen.append(" forbidden=permitted-before-rejected-though-the-expiry-had-returned-before-the-release-began");
            }
            if (secondTimeout.isDone() && !secondTimeout.isCancelled()) {
                seen.append(" timer=W2-ran");
            }
            if (clock.getPoolSize() != 0 || clock.getCompletedTaskCount() != 0) {
                seen.append(" clock=worked");
            }
            return seen.toString();
        }
    }

    /** A timeout action that finds nothing to do. */
    static final class Idle implements Runnable {
        @Override
        public void run() {
        }
    }

    /** Logical time: the scheduler the bulkhead queues its timeouts on starts no thread, so no timeout runs by itself. */
    static ScheduledThreadPoolExecutor logicalClock() throws Exception {
        ScheduledThreadPoolExecutor clock = new ScheduledThreadPoolExecutor(1, task -> null);
        Class<?> factory = Class.forName("io.github.resilience4j.bulkhead.internal.SchedulerFactory");
        Method instance = factory.getDeclaredMethod("getInstance");
        instance.setAccessible(true);
        Field held = factory.getDeclaredField("scheduler");
        held.setAccessible(true);
        held.set(instance.invoke(null), clock);
        return clock;
    }

    /** A consumer that returns normally and is safe on any thread: it adds its letter, or the letter marked if the event names another bulkhead. */
    static final class Recorder<E extends BulkheadEvent> implements EventConsumer<E> {
        private final Trail trail;
        private final String letter, foreign;

        Recorder(Trail trail, String letter) {
            this.trail = trail;
            this.letter = letter;
            this.foreign = letter + "?";
        }

        @Override
        public void consumeEvent(E event) {
            trail.add("one".equals(event.getBulkheadName()) ? letter : foreign);
        }
    }

    /** The events in the order their consumers were called: an immutable chain replaced by compare-and-set, no lock. */
    static final class Trail {
        private static final class Entry {
            final String name;
            final Entry before;

            Entry(String name, Entry before) {
                this.name = name;
                this.before = before;
            }
        }

        private final AtomicReference<Entry> last = new AtomicReference<>();

        void add(String name) {
            Entry seen;
            do {
                seen = last.get();
            } while (!last.compareAndSet(seen, new Entry(name, seen)));
        }

        String read() {
            StringBuilder all = new StringBuilder();
            for (Entry entry = last.get(); entry != null; entry = entry.before) {
                all.insert(0, all.length() == 0 ? entry.name : entry.name + ",");
            }
            return all.length() == 0 ? "none" : all.toString();
        }
    }
}
