import io.opentelemetry.api.OpenTelemetry;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.AbstractExecutorService;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import org.apache.bookkeeper.client.BookKeeper;
import org.apache.bookkeeper.common.util.OrderedScheduler;
import org.apache.bookkeeper.mledger.ManagedLedgerFactoryConfig;
import org.apache.bookkeeper.mledger.impl.EntryImpl;
import org.apache.bookkeeper.mledger.impl.ManagedLedgerFactoryImpl;
import org.apache.bookkeeper.mledger.impl.ManagedLedgerFactoryMBeanImpl;
import org.apache.bookkeeper.mledger.impl.ManagedLedgerImpl;
import org.apache.bookkeeper.mledger.impl.cache.EntryCache;
import org.apache.bookkeeper.mledger.impl.cache.EvictionTrigger;
import org.apache.bookkeeper.mledger.impl.cache.RangeEntryCacheManagerImpl;
import org.apache.pulsar.metadata.api.extended.MetadataStoreExtended;

/**
 * T2.12 of Pulsar #25988, the control of T2.9: two callers of the original
 * RangeEntryCacheManagerImpl.triggerEvictionWhenNeeded() on one manager that is below its threshold. Every order of
 * the two calls should leave both with an empty optional and nothing accepted by the eviction executor, on both
 * revisions: the change touches only what happens above the threshold.
 *
 * The state is that of the comparison's T2.3: a manager made by its public constructor at maximum 200 bytes and
 * watermark 1.0, one 97-byte entry put in through the public EntryCache.insert, and the maximum then lowered to 100
 * with updateCacheSizeAndThreshold, so the strict threshold is 98. Each actor calls the method once through
 * EvictionTrigger, the comparison's adapter in the manager's package. The fixtures, the recorder and what observe()
 * returns are those of NoEvictionBelowThreshold, written out again here so that this file is the whole scenario:
 * the factory and ledger fixtures made without running a constructor, an eviction executor that accepts and starts
 * nothing, a real ordered scheduler built, handed over and shut down inside setup(), and the Log4j context shut down
 * at the end of setup(), which ends its scheduler thread (the controller admits no thread besides the actors).
 */
public final class NoEvictionBelowThreshold {
    static final int PRIMED_BYTES = 97;

    static Fixture fixture;
    static volatile Optional<CompletableFuture<Void>> returnedA;
    static volatile Optional<CompletableFuture<Void>> returnedB;

    private NoEvictionBelowThreshold() {
    }

    static void setup() throws Exception {
        // Each actor's path once on a throwaway manager: two calls below the threshold.
        Fixture warm = new Fixture(PRIMED_BYTES);
        Optional<CompletableFuture<Void>> first = EvictionTrigger.call(warm.manager);
        Optional<CompletableFuture<Void>> second = EvictionTrigger.call(warm.manager);
        String warmed = read(first, second, warm.recorder);
        if (!warmed.equals("A=empty B=empty handles=none jobs=[] started=0")) {
            throw new IllegalStateException("warm-up: " + warmed);
        }
        fixture = new Fixture(PRIMED_BYTES);
        // The class path's Log4j configuration keeps a scheduler thread; the trigger path logs nothing, so logging ends here.
        org.apache.logging.log4j.LogManager.shutdown();
        settle();
    }

    static void actor0() {
        returnedA = EvictionTrigger.call(fixture.manager);
    }

    static void actor1() {
        returnedB = EvictionTrigger.call(fixture.manager);
    }

    static String observe() {
        return read(returnedA, returnedB, fixture.recorder);
    }

    static String read(Optional<CompletableFuture<Void>> a, Optional<CompletableFuture<Void>> b, Recorder recorder) {
        if (a == null || b == null) {
            return "incomplete A=" + (a == null ? "no-return" : state(a)) + " B=" + (b == null ? "no-return" : state(b))
                    + " jobs=" + recorder.submitters() + " started=" + recorder.started();
        }
        String handles = a.isPresent() && b.isPresent() ? (a.get() == b.get() ? "same" : "distinct") : "none";
        return "A=" + state(a) + " B=" + state(b) + " handles=" + handles + " jobs=" + recorder.submitters()
                + " started=" + recorder.started();
    }

    static String state(Optional<CompletableFuture<Void>> returned) {
        if (returned.isEmpty()) {
            return "empty";
        }
        CompletableFuture<Void> handle = returned.get();
        return !handle.isDone() ? "pending" : handle.isCompletedExceptionally() ? "failed" : "done";
    }

    /** Every thread the fixtures started has ended before the actors start; a thread that has not is named. */
    static void settle() throws Exception {
        for (Thread thread : Thread.getAllStackTraces().keySet()) {
            ThreadGroup group = thread.getThreadGroup();
            String in = group == null ? "" : group.getName();
            if (thread == Thread.currentThread() || in.equals("system") || in.equals("InnocuousThreadGroup")) {
                continue;
            }
            thread.join(10_000);
            if (thread.isAlive()) {
                throw new IllegalStateException("a thread the fixture started is still alive: " + thread.getName());
            }
        }
    }

    /** One fresh manager at the given size, maximum 100, threshold 98, with nothing queued. */
    static final class Fixture {
        final Recorder recorder = new Recorder();
        final RangeEntryCacheManagerImpl manager;

        Fixture(int primedBytes) throws Exception {
            ManagedLedgerFactoryConfig config = new ManagedLedgerFactoryConfig();
            config.setMaxCacheSize(200);
            config.setCacheEvictionWatermark(1.0);
            Factory factory = withoutConstructor(Factory.class);
            factory.config = config;
            factory.metrics = new ManagedLedgerFactoryMBeanImpl(factory);
            factory.executor = recorder;
            factory.evictionAgeNanos = TimeUnit.HOURS.toNanos(1);
            OrderedScheduler scheduler = OrderedScheduler.newSchedulerBuilder().numThreads(1).name("t2-scheduler").build();
            try {
                manager = new RangeEntryCacheManagerImpl(factory, scheduler, OpenTelemetry.noop());
            } finally {
                scheduler.shutdownNow();
            }
            EntryCache cache = manager.getEntryCache(withoutConstructor(Ledger.class));
            boolean primed = cache.insert(EntryImpl.create(1, 1, new byte[primedBytes]));
            if (!primed || manager.getSize() != primedBytes || recorder.count != 0) {
                throw new IllegalStateException("fixture: primed=" + primed + " size=" + manager.getSize() + " jobs=" + recorder.submitters());
            }
            manager.updateCacheSizeAndThreshold(100);
            if (recorder.count != 0 || manager.getSize() != primedBytes || manager.getMaxSize() != 100) {
                throw new IllegalStateException("fixture: after lowering the maximum, jobs=" + recorder.submitters());
            }
        }
    }

    /** Answers the manager's four questions from its fields; made without running the factory's constructor. */
    static class Factory extends ManagedLedgerFactoryImpl {
        ManagedLedgerFactoryConfig config;
        ManagedLedgerFactoryMBeanImpl metrics;
        Recorder executor;
        long evictionAgeNanos;

        Factory() throws Exception {
            super((MetadataStoreExtended) null, (BookKeeper) null, new ManagedLedgerFactoryConfig());
        }

        @Override
        public ManagedLedgerFactoryConfig getConfig() {
            return config;
        }

        @Override
        public ManagedLedgerFactoryMBeanImpl getMbean() {
            return metrics;
        }

        @Override
        public ScheduledExecutorService getCacheEvictionExecutor() {
            return executor;
        }

        @Override
        public long getCacheEvictionTimeThreshold() {
            return evictionAgeNanos;
        }
    }

    /** The named ledger the cache belongs to. */
    static class Ledger extends ManagedLedgerImpl {
        Ledger() {
            super(null, null, null, null, null, "unused");
        }

        @Override
        public String getName() {
            return "t2-ledger";
        }
    }

    @SuppressWarnings("unchecked")
    static <T> T withoutConstructor(Class<T> type) throws Exception {
        return (T) sun.reflect.ReflectionFactory.getReflectionFactory()
                .newConstructorForSerialization(type, Object.class.getDeclaredConstructor()).newInstance();
    }

    /** Accepted work: who submitted it, and whether anything started it. */
    static final class Accepted implements Runnable {
        final Thread submitter;
        final Runnable work;
        volatile boolean started;

        Accepted(Thread submitter, Runnable work) {
            this.submitter = submitter;
            this.work = work;
        }

        @Override
        public void run() {
            started = true;
            work.run();
        }
    }

    /** Accepts each submission once, in the order of its lock, and starts nothing. */
    static final class Recorder extends AbstractExecutorService implements ScheduledExecutorService {
        private final Object lock = new Object();
        final Accepted[] accepted = new Accepted[8];
        volatile int count;

        @Override
        public void execute(Runnable work) {
            Accepted job = new Accepted(Thread.currentThread(), work);
            synchronized (lock) {
                accepted[count] = job;
                count = count + 1;
            }
        }

        /** The submitting actor of every accepted job, in the order accepted. Read without the lock, at a terminal state. */
        String submitters() {
            StringBuilder names = new StringBuilder("[");
            for (int i = 0, n = count; i < n; i++) {
                String thread = accepted[i].submitter.getName();
                names.append(i == 0 ? "" : ",").append(thread.equals("itl-actor-0") ? "A" : thread.equals("itl-actor-1") ? "B" : thread);
            }
            return names.append("]").toString();
        }

        int started() {
            int started = 0;
            for (int i = 0, n = count; i < n; i++) {
                started += accepted[i].started ? 1 : 0;
            }
            return started;
        }

        @Override
        public void shutdown() {
        }

        @Override
        public List<Runnable> shutdownNow() {
            return List.of();
        }

        @Override
        public boolean isShutdown() {
            return false;
        }

        @Override
        public boolean isTerminated() {
            return false;
        }

        @Override
        public boolean awaitTermination(long timeout, TimeUnit unit) {
            return false;
        }

        @Override
        public ScheduledFuture<?> schedule(Runnable command, long delay, TimeUnit unit) {
            throw new UnsupportedOperationException("the recorder schedules nothing");
        }

        @Override
        public <V> ScheduledFuture<V> schedule(Callable<V> callable, long delay, TimeUnit unit) {
            throw new UnsupportedOperationException("the recorder schedules nothing");
        }

        @Override
        public ScheduledFuture<?> scheduleAtFixedRate(Runnable command, long initialDelay, long period, TimeUnit unit) {
            throw new UnsupportedOperationException("the recorder schedules nothing");
        }

        @Override
        public ScheduledFuture<?> scheduleWithFixedDelay(Runnable command, long initialDelay, long delay, TimeUnit unit) {
            throw new UnsupportedOperationException("the recorder schedules nothing");
        }
    }
}
