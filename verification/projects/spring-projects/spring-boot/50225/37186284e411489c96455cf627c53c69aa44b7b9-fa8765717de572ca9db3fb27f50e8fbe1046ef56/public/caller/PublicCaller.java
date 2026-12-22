import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;

import org.springframework.boot.task.ThreadPoolTaskExecutorBuilder;
import org.springframework.boot.task.ThreadPoolTaskSchedulerBuilder;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

/**
 * Spring Boot #50225: the shutdown wait period a task scheduler receives from the builder.
 *
 * The receiver is a ThreadPoolTaskScheduler subclass that records what its two public setters are given, as an
 * effective duration in milliseconds, and what its executor is asked to wait for when the scheduler shuts down.
 * The duration is compared at a boundary, as in examples/639-boot-retry-policy-budget, and no elapsed time is
 * measured: no task is submitted, so the executor has no thread and terminates at once.
 */
public class PublicCaller {

    /** Records the setter calls and the executor's awaitTermination calls. Each setter also keeps its usual effect. */
    static final class Recorded extends ThreadPoolTaskScheduler {

        private static final long serialVersionUID = 1L;

        /** No setter was called. Zero is a value a setter can be given. */
        static final long UNSET = Long.MIN_VALUE;

        private long effectiveMillis = UNSET;

        private int setterCalls;

        private final List<String> awaited = new ArrayList<>();

        @Override
        public void setAwaitTerminationSeconds(int seconds) {
            this.setterCalls++;
            this.effectiveMillis = seconds * 1000L;
            super.setAwaitTerminationSeconds(seconds);
        }

        @Override
        public void setAwaitTerminationMillis(long millis) {
            this.setterCalls++;
            this.effectiveMillis = millis;
            super.setAwaitTerminationMillis(millis);
        }

        @Override
        protected ScheduledExecutorService createExecutor(int poolSize, ThreadFactory threadFactory, RejectedExecutionHandler rejected) {
            List<String> calls = this.awaited;
            return new ScheduledThreadPoolExecutor(poolSize, threadFactory, rejected) {

                @Override
                public boolean awaitTermination(long timeout, TimeUnit unit) throws InterruptedException {
                    calls.add("awaitTermination(" + timeout + ", " + unit + ") = " + unit.toMillis(timeout) + " ms");
                    return super.awaitTermination(timeout, unit);
                }

            };
        }

        String limit() {
            return (this.effectiveMillis == UNSET) ? "unset" : this.effectiveMillis + " ms";
        }

        String received() {
            return this.setterCalls + " setter call(s), an effective limit of " + limit();
        }

        /** Starts the executor and shuts the scheduler down, and says what the executor was asked to wait for. */
        String shutDown() {
            initialize();
            shutdown();
            return this.awaited.isEmpty() ? "the executor is not asked to wait" : "the executor is asked " + this.awaited;
        }

    }

    /** The same record for the task executor, which the neighbouring builder of the module configures. */
    static final class RecordedExecutor extends ThreadPoolTaskExecutor {

        private static final long serialVersionUID = 1L;

        private long effectiveMillis = Recorded.UNSET;

        private int setterCalls;

        @Override
        public void setAwaitTerminationSeconds(int seconds) {
            this.setterCalls++;
            this.effectiveMillis = seconds * 1000L;
            super.setAwaitTerminationSeconds(seconds);
        }

        @Override
        public void setAwaitTerminationMillis(long millis) {
            this.setterCalls++;
            this.effectiveMillis = millis;
            super.setAwaitTerminationMillis(millis);
        }

        String received() {
            return this.setterCalls + " setter call(s), an effective limit of "
                    + ((this.effectiveMillis == Recorded.UNSET) ? "unset" : this.effectiveMillis + " ms");
        }

    }

    private static String bothBuilders(long millis) {
        Duration period = Duration.ofMillis(millis);
        RecordedExecutor executor = new RecordedExecutor();
        new ThreadPoolTaskExecutorBuilder().awaitTerminationPeriod(period).configure(executor);
        Recorded scheduler = new Recorded();
        new ThreadPoolTaskSchedulerBuilder().awaitTerminationPeriod(period).configure(scheduler);
        return "awaitTerminationPeriod " + millis + " ms on both builders: ThreadPoolTaskExecutorBuilder gave its executor " + executor.received()
                + "; ThreadPoolTaskSchedulerBuilder gave its scheduler " + scheduler.received();
    }

    private static String configured(Duration period) {
        Recorded recorder = new Recorded();
        ThreadPoolTaskScheduler returned = new ThreadPoolTaskSchedulerBuilder().awaitTerminationPeriod(period).configure(recorder);
        return "the scheduler received " + recorder.received() + "; configure returned the supplied scheduler: " + (returned == recorder);
    }

    private static String derived(long first, long second) {
        ThreadPoolTaskSchedulerBuilder kept = new ThreadPoolTaskSchedulerBuilder().awaitTerminationPeriod(Duration.ofMillis(first));
        ThreadPoolTaskSchedulerBuilder changed = kept.awaitTerminationPeriod(Duration.ofMillis(second));
        Recorded fromChanged = new Recorded();
        Recorded fromKept = new Recorded();
        changed.configure(fromChanged);
        kept.configure(fromKept);
        return "awaitTerminationPeriod returned another builder: " + (changed != kept) + "; configured from the derived builder (" + second
                + " ms) and then from the kept one (" + first + " ms): effective limits [" + fromChanged.limit() + ", " + fromKept.limit() + "]";
    }

    private static String shutDown(String[] periods) {
        List<String> out = new ArrayList<>();
        for (int i = 1; i < periods.length; i++) {
            Recorded recorder = new Recorded();
            new ThreadPoolTaskSchedulerBuilder().awaitTerminationPeriod(Duration.ofMillis(Long.parseLong(periods[i]))).configure(recorder);
            out.add(periods[i] + " ms: " + recorder.shutDown());
        }
        return "on shutdown, by configured period: " + String.join(" | ", out);
    }

    private static String belowOneMillisecond(long nanos) {
        Recorded recorder = new Recorded();
        Duration period = Duration.ofNanos(nanos);
        new ThreadPoolTaskSchedulerBuilder().awaitTerminationPeriod(period).configure(recorder);
        return "a period of " + period.toNanos() + " ns: the scheduler received " + recorder.received() + "; on shutdown " + recorder.shutDown();
    }

    public static String observe(String[] args) {
        switch (args[0]) {
            case "configure":
                return "awaitTerminationPeriod " + args[1] + " ms: " + configured(Duration.ofMillis(Long.parseLong(args[1])));
            case "derive":
                return derived(Long.parseLong(args[1]), Long.parseLong(args[2]));
            case "shut down":
                return shutDown(args);
            case "executor builder and scheduler builder":
                return bothBuilders(Long.parseLong(args[1]));
            case "configure and shut down, nanoseconds":
                return belowOneMillisecond(Long.parseLong(args[1]));
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
