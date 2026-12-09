import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.bulkhead.event.BulkheadEvent;
import io.github.resilience4j.core.EventConsumer;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RunnableScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicReference;

/**
 * X4.6 of Resilience4j #2506: one permit is owned exactly once, whichever of a cancellation and a release wins.
 *
 * The state: a fair one-permit bulkhead with a one-day wait. H holds the permit. W1 and then W2 are queued behind it
 * by `acquirePermissionAsync()`, both pending, none available. Two actors, one call each: actor 0 is H's
 * `releasePermission()`, actor 1 is `W1.cancel(false)`. The semaphore, the queue, the futures and the grant loop are
 * the bulkhead archive's own.
 *
 * What is shaped, as the card allows (expiry is outside this interval): logical time. Before the first request the
 * bulkhead's shared timeout scheduler (the field of its internal SchedulerFactory) is given a JDK
 * ScheduledThreadPoolExecutor whose thread factory makes no thread. The bulkhead's own `schedule` calls queue W1's
 * and W2's real timeout tasks on it, and no worker exists that could run one, so no timeout expires and no thread
 * but the actors lives. The observation says `timer=ran` if a timeout task ran all the same.
 *
 * The observation is the whole history: the cancellation's result, each request's one decision read from its future,
 * the available count and the events before any cleanup, then each successful owner's return, made here once and in
 * order of the grants, with the reads the plan lists after each. A request that is still pending is never joined or
 * settled, and a permit nobody was granted is never returned.
 */
public final class OnePermitOwnedOnceByCancelAndRelease {
    static History registered;

    static void setup() throws Exception {
        // class initialization and linkage on throwaway receivers: both winners, each through its returns
        History cancelFirst = new History();
        cancelFirst.cancelFirstWaiter();
        cancelFirst.releaseByHolder();
        String one = cancelFirst.observe();
        History releaseFirst = new History();
        releaseFirst.releaseByHolder();
        releaseFirst.cancelFirstWaiter();
        String other = releaseFirst.observe();
        cancelFirst.clock.shutdownNow();
        releaseFirst.clock.shutdownNow();
        if (!one.startsWith("cancel=true W1=cancelled W2=granted") || !other.startsWith("cancel=false W1=granted W2=pending")) {
            throw new IllegalStateException("the two whole-call orders gave: " + one + " | " + other);
        }
        registered = new History();
    }

    static void actor0() {
        registered.releaseByHolder();
    }

    static void actor1() {
        registered.cancelFirstWaiter();
    }

    static String observe() {
        return registered.observe();
    }

    /** One fresh receiver in the registered state, the two calls, and the readback. */
    static final class History {
        final ScheduledThreadPoolExecutor clock;
        final Bulkhead bulkhead;
        final Trail events = new Trail();
        final CompletableFuture<Void> w1, w2;
        final List<RunnableScheduledFuture<?>> timeouts = new ArrayList<>();
        volatile String release = "not-ended";
        volatile String cancel = "not-ended";

        History() throws Exception {
            clock = logicalClock();
            bulkhead = Bulkhead.of("one", BulkheadConfig.custom().maxConcurrentCalls(1).maxWaitDuration(Duration.ofDays(1))
                    .fairCallHandlingStrategyEnabled(true).build());
            bulkhead.acquirePermission();                                                   // H
            bulkhead.getEventPublisher().onCallPermitted(new Recorder<>(events, "P")).onCallRejected(new Recorder<>(events, "R"))
                    .onCallFinished(new Recorder<>(events, "F"));
            w1 = bulkhead.acquirePermissionAsync();
            w2 = bulkhead.acquirePermissionAsync();
            for (Runnable queued : clock.getQueue()) {
                timeouts.add((RunnableScheduledFuture<?>) queued);
            }
            if (w1 == w2 || w1.isDone() || w2.isDone() || available() != 0 || !events.read().equals("none")
                    || timeouts.size() != 2 || clock.getPoolSize() != 0) {
                throw new IllegalStateException("not the registered state: W1 " + decision(w1) + ", W2 " + decision(w2) + ", available "
                        + available() + ", events " + events.read() + ", queued timeouts " + timeouts.size() + ", workers " + clock.getPoolSize());
            }
        }

        void releaseByHolder() {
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
            String releaseSeen = release, cancelSeen = cancel;
            String first = decision(w1), second = decision(w2);
            int free = available();
            StringBuilder seen = new StringBuilder("cancel=" + cancelSeen + " W1=" + first + " W2=" + second + " available=" + free
                    + " events=" + events.read());
            if (!releaseSeen.equals("returned")) {
                seen.append(" release=").append(releaseSeen);
            }
            boolean ended = !releaseSeen.equals("not-ended") && !cancelSeen.equals("not-ended");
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
            for (RunnableScheduledFuture<?> timeout : timeouts) {
                if (timeout.isDone() && !timeout.isCancelled()) {
                    seen.append(" timer=ran");
                }
            }
            if (clock.getPoolSize() != 0 || clock.getCompletedTaskCount() != 0) {
                seen.append(" clock=worked");
            }
            return seen.toString();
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
