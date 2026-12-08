import io.opentelemetry.api.OpenTelemetry;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.AbstractExecutorService;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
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
 * Histories of size-triggered cache eviction on the original RangeEntryCacheManagerImpl of Pulsar #25988.
 *
 * Every history builds a fresh manager with the manager's own public constructor, takes its cache with the public
 * getEntryCache, and inserts through the public EntryCache.insert. The histories that compare returned futures call
 * the original triggerEvictionWhenNeeded() through EvictionTrigger, in the manager's package. The executor is a
 * recorder: it accepts each submission once, notes the name of the submitting thread, and runs an accepted runnable
 * only when the history says so, on one worker thread. What the executor accepted is read from the recorder, never
 * from a returned future.
 *
 * T2.1, T2.2 and T2.6 need a caller stopped between two instructions of the original method, where the method
 * offers no call to hold on. ScheduledTriggers runs them in a second JVM under the JDK's debugger interface.
 * T2.11 needs the worker stopped between the last two statements of a threshold job, and InsertBeforeClearing runs
 * it the same way.
 */
public class PublicCaller {
    static final long LIMIT_SECONDS = 20;

    public static String observe(String[] args) throws Exception {
        switch (args[0]) {
            case "T2.1": return ScheduledTriggers.scheduled("release-A-first");
            case "T2.2": return ScheduledTriggers.scheduled("release-B-first");
            case "T2.3": return belowThreshold();
            case "T2.4": return afterCleanup();
            case "T2.5": return strictThreshold();
            case "T2.6": return ScheduledTriggers.scheduled("worker-before-return");
            case "T2.7": return periodicPassBetweenInserts();
            case "T2.8": return raisedThreshold();
            case "T2.11": return InsertBeforeClearing.observed();
            default: throw new IllegalArgumentException("no history " + args[0]);
        }
    }

    /**
     * The factory the manager is given. The manager asks it for four things: the configuration, the metrics
     * receiver, the eviction executor and the age limit of the periodic pass. They are answered from this object.
     * It is made without running a constructor, as a mock of the upstream test is: the original factory's own
     * constructor needs a metadata store and a BookKeeper client and starts timers of its own.
     */
    static class Factory extends ManagedLedgerFactoryImpl {
        ManagedLedgerFactoryConfig config;
        ManagedLedgerFactoryMBeanImpl metrics;
        RecordingExecutor executor;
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

    /** The named ledger the cache belongs to. The cache asks it for its name, logger and interceptor only. */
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

    /** Accepts each submission once and runs nothing by itself. */
    static final class RecordingExecutor extends AbstractExecutorService implements ScheduledExecutorService {
        static final class Job {
            final String submitter;
            final boolean timer;
            final Runnable work;
            volatile boolean started;
            volatile boolean finished;

            Job(String submitter, boolean timer, Runnable work) {
                this.submitter = submitter;
                this.timer = timer;
                this.work = work;
            }
        }

        private final List<Job> accepted = new ArrayList<>();
        private int next;
        private final ExecutorService worker = Executors.newSingleThreadExecutor(runnable -> {
            Thread thread = new Thread(runnable, "cache-eviction-worker");
            thread.setDaemon(true);
            return thread;
        });

        @Override
        public synchronized void execute(Runnable work) {
            accepted.add(new Job(Thread.currentThread().getName(), false, work));
        }

        /** The already-due periodic pass, queued as the factory's timer queues it. */
        synchronized void timer(Runnable pass) {
            accepted.add(new Job("timer", true, pass));
        }

        synchronized boolean hasPending() {
            return next < accepted.size();
        }

        /** Run the oldest accepted work that has not run, on the one worker thread, to its end. */
        Job runNext() throws Exception {
            Job job;
            synchronized (this) {
                job = accepted.get(next++);
            }
            worker.submit(() -> {
                job.started = true;
                job.work.run();
                job.finished = true;
            }).get(LIMIT_SECONDS, TimeUnit.SECONDS);
            return job;
        }

        private synchronized String thresholdJobs(boolean pendingOnly) {
            StringBuilder names = new StringBuilder("[");
            for (Job job : accepted) {
                if (job.timer || (pendingOnly && job.started)) {
                    continue;
                }
                names.append(names.length() > 1 ? "," : "").append(job.submitter);
            }
            return names.append("]").toString();
        }

        /** The submitting thread of every accepted threshold job, in the order the executor accepted them. */
        String submitters() {
            return thresholdJobs(false);
        }

        String pendingThreshold() {
            return thresholdJobs(true);
        }

        synchronized long thresholdStarted() {
            return accepted.stream().filter(job -> !job.timer && job.started).count();
        }

        @Override
        public void shutdown() {
            worker.shutdownNow();
        }

        @Override
        public List<Runnable> shutdownNow() {
            worker.shutdownNow();
            return new ArrayList<>();
        }

        @Override
        public boolean isShutdown() {
            return worker.isShutdown();
        }

        @Override
        public boolean isTerminated() {
            return worker.isTerminated();
        }

        @Override
        public boolean awaitTermination(long timeout, TimeUnit unit) throws InterruptedException {
            return worker.awaitTermination(timeout, unit);
        }

        @Override
        public ScheduledFuture<?> schedule(Runnable command, long delay, TimeUnit unit) {
            throw new UnsupportedOperationException("no history schedules through the recorder");
        }

        @Override
        public <V> ScheduledFuture<V> schedule(Callable<V> callable, long delay, TimeUnit unit) {
            throw new UnsupportedOperationException("no history schedules through the recorder");
        }

        @Override
        public ScheduledFuture<?> scheduleAtFixedRate(Runnable command, long initialDelay, long period, TimeUnit unit) {
            throw new UnsupportedOperationException("no history schedules through the recorder");
        }

        @Override
        public ScheduledFuture<?> scheduleWithFixedDelay(Runnable command, long initialDelay, long delay, TimeUnit unit) {
            throw new UnsupportedOperationException("no history schedules through the recorder");
        }
    }

    /**
     * One fresh manager and cache: maximum 200 bytes and watermark 1.0, one entry of the given size inserted, and the
     * maximum then lowered to 100, which puts the strict trigger threshold at 98 and queues nothing.
     */
    static final class Fixture {
        final RecordingExecutor executor = new RecordingExecutor();
        final OrderedScheduler scheduler;
        final RangeEntryCacheManagerImpl manager;
        final EntryCache cache;
        private final AtomicLong nextEntry = new AtomicLong(2);

        Fixture(int primedBytes) throws Exception {
            ManagedLedgerFactoryConfig config = new ManagedLedgerFactoryConfig();
            config.setMaxCacheSize(200);
            config.setCacheEvictionWatermark(1.0);
            Factory factory = withoutConstructor(Factory.class);
            factory.config = config;
            factory.metrics = new ManagedLedgerFactoryMBeanImpl(factory);
            factory.executor = executor;
            // The periodic pass drops entries older than this. An hour keeps every entry of a history.
            factory.evictionAgeNanos = TimeUnit.HOURS.toNanos(1);
            scheduler = OrderedScheduler.newSchedulerBuilder().numThreads(1).name("t2-scheduler").build();
            manager = new RangeEntryCacheManagerImpl(factory, scheduler, OpenTelemetry.noop());
            cache = manager.getEntryCache(withoutConstructor(Ledger.class));
            boolean primed = cache.insert(EntryImpl.create(1, 1, new byte[primedBytes]));
            if (!primed || manager.getSize() != primedBytes || executor.hasPending()) {
                throw new IllegalStateException("fixture: primed=" + primed + " size=" + manager.getSize() + " jobs=" + executor.submitters());
            }
            manager.updateCacheSizeAndThreshold(100);
            if (executor.hasPending()) {
                throw new IllegalStateException("fixture: lowering the maximum queued " + executor.submitters());
            }
        }

        /** A public insert of one byte at a position no earlier insert used. */
        boolean insertOneByte() {
            return cache.insert(EntryImpl.create(1, nextEntry.getAndIncrement(), new byte[1]));
        }

        Optional<CompletableFuture<Void>> trigger() {
            return EvictionTrigger.call(manager);
        }

        void close() {
            executor.shutdownNow();
            scheduler.shutdownNow();
        }
    }

    /** One call on a thread of the given name, which is how the recorder labels what that call submits. */
    static <T> T on(String name, Callable<T> call) throws Exception {
        FutureTask<T> task = new FutureTask<>(call);
        Thread thread = new Thread(task, name);
        thread.setDaemon(true);
        thread.start();
        return task.get(LIMIT_SECONDS, TimeUnit.SECONDS);
    }

    static boolean normally(CompletableFuture<?> future) {
        return future.isDone() && !future.isCompletedExceptionally();
    }

    /** T2.3: at 97 bytes, below the threshold of 98, a trigger returns empty and queues nothing. */
    static String belowThreshold() throws Exception {
        Fixture fixture = new Fixture(97);
        try {
            Optional<CompletableFuture<Void>> returned = on("A", fixture::trigger);
            return "present=" + returned.isPresent() + "|size=" + fixture.manager.getSize() + "|jobs=" + fixture.executor.submitters();
        } finally {
            fixture.close();
        }
    }

    /** T2.4: once A's accepted work has run through its own cleanup, B's trigger owns a new pending future. */
    static String afterCleanup() throws Exception {
        Fixture fixture = new Fixture(99);
        try {
            Optional<CompletableFuture<Void>> first = on("A", fixture::trigger);
            if (first.isEmpty() || !fixture.executor.hasPending()) {
                return "unobserved(A's trigger at 99 bytes: present=" + first.isPresent() + " jobs=" + fixture.executor.submitters() + ")";
            }
            boolean firstPending = !first.get().isDone();
            fixture.executor.runNext();
            boolean firstCompletedNormally = normally(first.get());
            long sizeAfterWorker = fixture.manager.getSize();
            Optional<CompletableFuture<Void>> fresh = on("B", fixture::trigger);
            boolean freshPending = fresh.isPresent() && !fresh.get().isDone();
            boolean same = fresh.isPresent() && first.get() == fresh.get();
            return "firstPending=" + firstPending + "|firstCompletedNormally=" + firstCompletedNormally + "|sizeAfterWorker=" + sizeAfterWorker
                    + "|freshPending=" + freshPending + "|same=" + same + "|jobs=" + fixture.executor.submitters();
        } finally {
            fixture.close();
        }
    }

    /** T2.5: two public inserts of one byte from 97. Nothing is queued at 98, and Y's insert queues one job at 99. */
    static String strictThreshold() throws Exception {
        Fixture fixture = new Fixture(97);
        try {
            boolean x = on("X", fixture::insertOneByte);
            long sizeAfterX = fixture.manager.getSize();
            String jobsAfterX = fixture.executor.submitters();
            boolean y = on("Y", fixture::insertOneByte);
            return "inserted=[" + x + "," + y + "]|sizes=[" + sizeAfterX + "," + fixture.manager.getSize() + "]|jobsAt98=" + jobsAfterX
                    + "|jobsAt99=" + fixture.executor.submitters();
        } finally {
            fixture.close();
        }
    }

    /**
     * T2.7: the periodic pass is the first accepted work, A's public insert queues a threshold job behind it, and only
     * the pass is run. It is the manager's public doCacheEviction() on the worker thread, as the factory's timer runs
     * it. B then inserts publicly.
     */
    static String periodicPassBetweenInserts() throws Exception {
        Fixture fixture = new Fixture(99);
        try {
            fixture.executor.timer(fixture.manager::doCacheEviction);
            boolean a = on("A", fixture::insertOneByte);
            RecordingExecutor.Job ran = fixture.executor.runNext();
            if (!ran.timer || !ran.finished) {
                return "unobserved(the first accepted work was not the periodic pass, or it did not finish)";
            }
            long sizeAfterTimer = fixture.manager.getSize();
            boolean b = on("B", fixture::insertOneByte);
            return "inserted=[" + a + "," + b + "]|sizeAfterTimer=" + sizeAfterTimer + "|finalSize=" + fixture.manager.getSize()
                    + "|thresholdJobsStarted=" + fixture.executor.thresholdStarted() + "|thresholdJobsPending=" + fixture.executor.pendingThreshold();
        } finally {
            fixture.close();
        }
    }

    /** T2.8: A owns a pending job at 99 bytes, the maximum is raised to 200, and B triggers before A's job runs. */
    static String raisedThreshold() throws Exception {
        Fixture fixture = new Fixture(99);
        try {
            Optional<CompletableFuture<Void>> first = on("A", fixture::trigger);
            if (first.isEmpty()) {
                return "unobserved(A's trigger at 99 of 100 bytes returned empty)";
            }
            fixture.manager.updateCacheSizeAndThreshold(200);
            Optional<CompletableFuture<Void>> second = on("B", fixture::trigger);
            boolean firstStillPending = !first.get().isDone();
            String jobs = fixture.executor.submitters();
            while (fixture.executor.hasPending()) {
                fixture.executor.runNext();
            }
            return "secondPresent=" + second.isPresent() + "|firstStillPending=" + firstStillPending + "|jobs=" + jobs
                    + "|firstCompletedNormallyOnDrain=" + normally(first.get());
        } finally {
            fixture.close();
        }
    }
}
