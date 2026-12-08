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
 * T2.9 of Pulsar #25988: two callers of the original RangeEntryCacheManagerImpl.triggerEvictionWhenNeeded() on one
 * manager that is above its threshold with an empty eviction marker. The schedule explorer runs every order of the
 * two calls' dependent transitions; this class only builds the state, makes the two calls and reads the result.
 *
 * The state is the one the comparison's caller histories start from: a manager made by its public constructor at
 * maximum 200 bytes and watermark 1.0, one 99-byte entry put in through the public EntryCache.insert, and the
 * maximum then lowered to 100 with updateCacheSizeAndThreshold, so the strict threshold is 98 and nothing is queued.
 * Each actor calls the method once through EvictionTrigger, the comparison's adapter in the manager's package,
 * which returns what the method returns. The manager, its AtomicReference marker, CompletableFuture and Optional
 * are the original classes and the JDK's own.
 *
 * What is the scenario's own: the factory and ledger fixtures (made without running a constructor, as in the
 * caller), and the eviction executor, which is a recorder. It accepts each execute once, keeps the submitting
 * thread and the runnable, and nothing in this class runs what it accepted. The ordered scheduler the constructor
 * asks for is a real one, built, handed over and shut down inside setup(), and setup() ends by shutting the Log4j
 * context down, which ends its scheduler thread: the controller admits no thread besides the actors, the trigger
 * never reads the scheduler and logs nothing.
 *
 * observe() returns, for A (actor 0) and B (actor 1): whether the returned optional is empty or holds a pending,
 * done or failed future; whether the two futures are one object (same), two (distinct) or not both there (none);
 * the recorder's accepted jobs by submitting actor, in the order accepted; and how many accepted jobs were started.
 * A call that has not returned normally gives "incomplete ...".
 */
public final class OneEvictionForTwoTriggers {
    static final int PRIMED_BYTES = 99;

    static Fixture fixture;
    static volatile Optional<CompletableFuture<Void>> returnedA;
    static volatile Optional<CompletableFuture<Void>> returnedB;

    private OneEvictionForTwoTriggers() {
    }

    static void setup() throws Exception {
        // Each actor's path once on a throwaway manager: the call that installs and submits, and the call that joins.
        Fixture warm = new Fixture(PRIMED_BYTES);
        Optional<CompletableFuture<Void>> first = EvictionTrigger.call(warm.manager);
        Optional<CompletableFuture<Void>> second = EvictionTrigger.call(warm.manager);
        String warmed = read(first, second, warm.recorder);
        if (!warmed.equals("A=pending B=pending handles=same jobs=[main] started=0")) {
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
