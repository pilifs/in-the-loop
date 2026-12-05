import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;
import java.time.Duration;
import java.util.concurrent.RejectedExecutionHandler;

public final class M09 {
    public static boolean property(int q) {
        if (q != 1 && q != 5) {
            return true; // Outside the registered input domain.
        }
        Duration keepAlive = Duration.ofMillis(1200);
        ThreadPoolBulkheadConfig base = ThreadPoolBulkheadConfig.custom().maxThreadPoolSize(4)
                .coreThreadPoolSize(2).queueCapacity(3).keepAliveDuration(keepAlive)
                .writableStackTraceEnabled(false).build();
        RejectedExecutionHandler handler = base.getRejectedExecutionHandler();
        ThreadPoolBulkheadConfig.Builder builder = ThreadPoolBulkheadConfig.from(base).queueCapacity(q);
        int baseBeforeBuild = base.getQueueCapacity();
        ThreadPoolBulkheadConfig derived = builder.build();
        return baseBeforeBuild == 3 && base.getQueueCapacity() == 3 && derived.getQueueCapacity() == q
                && derived != base && derived.getContextPropagator() != base.getContextPropagator()
                && derived.getContextPropagator().equals(base.getContextPropagator())
                && base.getMaxThreadPoolSize() == 4 && derived.getMaxThreadPoolSize() == 4
                && base.getCoreThreadPoolSize() == 2 && derived.getCoreThreadPoolSize() == 2
                && keepAlive.equals(base.getKeepAliveDuration()) && keepAlive.equals(derived.getKeepAliveDuration())
                && !base.isWritableStackTraceEnabled() && !derived.isWritableStackTraceEnabled()
                && base.getRejectedExecutionHandler() == handler && derived.getRejectedExecutionHandler() == handler;
    }

    public static void check(int q) {
        if (!(q == 1 || q == 5)) {
            return;
        }
        boolean result = property(q);
        assert result;
    }

    public static void falseControl(int q) {
        if (!(q == 1 || q == 5)) {
            return;
        }
        property(q);
        assert false;
    }

    public static void main(String[] args) {
        for (int q : new int[] {1, 5}) {
            System.out.println("q=" + q + " independentCopy=" + property(q));
        }
    }
}
