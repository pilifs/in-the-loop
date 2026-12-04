import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;
import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig.Builder;
import io.github.resilience4j.core.ContextPropagator;

import java.time.Duration;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.function.Consumer;
import java.util.function.Supplier;

import static io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig.from;

public final class PublicCaller {
    private static final Duration KEEP_ALIVE = Duration.ofSeconds(30);

    private static final class Propagator implements ContextPropagator<Object> {
        public Supplier<Optional<Object>> retrieve() { return Optional::empty; }
        public Consumer<Optional<Object>> copy() { return ignored -> {}; }
        public Consumer<Optional<Object>> clear() { return ignored -> {}; }
    }

    private final Propagator a = new Propagator();
    private final Propagator b = new Propagator();
    private final Propagator c = new Propagator();
    private final Propagator d = new Propagator();
    private final ThreadPoolExecutor.DiscardPolicy handler = new ThreadPoolExecutor.DiscardPolicy();
    private final ThreadPoolBulkheadConfig base = custom(2, 10, a).build();

    private Builder custom(int core, int queue, Propagator... propagators) {
        return ThreadPoolBulkheadConfig.custom().maxThreadPoolSize(4).coreThreadPoolSize(core)
                .queueCapacity(queue).keepAliveDuration(KEEP_ALIVE).writableStackTraceEnabled(false)
                .rejectedExecutionHandler(handler).contextPropagator(propagators);
    }

    private boolean strategiesIntact(ThreadPoolBulkheadConfig config) {
        return KEEP_ALIVE.equals(config.getKeepAliveDuration()) && !config.isWritableStackTraceEnabled()
                && config.getRejectedExecutionHandler() == handler;
    }

    private char label(Object element) {
        if (element == a) return 'A';
        if (element == b) return 'B';
        if (element == c) return 'C';
        if (element == d) return 'D';
        return '?';
    }

    private record Snapshot(int max, int core, String queueAndOrder) {
        String sizes() {
            return max + "/" + core;
        }

        String ordinary() {
            if (max != 4 || core != 2) throw new IllegalStateException("Observed max/core " + sizes());
            return queueAndOrder;
        }
    }

    private Snapshot snapshot(ThreadPoolBulkheadConfig config) {
        if (!strategiesIntact(config)) throw new IllegalStateException("Duration, stack flag or handler changed");
        List<?> live = config.getContextPropagator();
        StringBuilder order = new StringBuilder();
        for (int index = 0; index < live.size(); index++) order.append(label(live.get(index)));
        return new Snapshot(config.getMaxThreadPoolSize(), config.getCoreThreadPoolSize(),
                config.getQueueCapacity() + "[" + order + "]");
    }

    private record Built(ThreadPoolBulkheadConfig child, String observation) {}

    private Built buildAndRead(Builder builder) {
        String pre = snapshot(base).ordinary();
        ThreadPoolBulkheadConfig child = builder.build();
        String after = snapshot(base).ordinary();
        String result = snapshot(child).ordinary();
        return new Built(child, "pre=" + pre + " base=" + after + " child=" + result + " same=" + (base == child));
    }

    private String siblings() {
        ThreadPoolBulkheadConfig first = buildAndRead(from(base).queueCapacity(50).contextPropagator(b, c)).child();
        ThreadPoolBulkheadConfig sibling = from(base).contextPropagator(d).build();
        String snapshots = "base=" + snapshot(base).ordinary() + " first=" + snapshot(first).ordinary()
                + " sibling=" + snapshot(sibling).ordinary();
        if (base == first && first == sibling) return snapshots + " allSame=true";
        return snapshots + " allDistinct=" + (base != first && first != sibling && base != sibling);
    }

    private static String exceptionName(IllegalArgumentException error) {
        return error.getClass() == IllegalArgumentException.class ? "IAE" : error.getClass().getName();
    }

    private static String buildOutcome(Builder builder) {
        try {
            builder.build();
            return "returned";
        } catch (IllegalArgumentException error) {
            return exceptionName(error);
        }
    }

    private String invalid(boolean independent) {
        // A setter exception escapes to the observer. Only build() can produce the recorded IAE.
        Builder invalid = independent ? custom(5, 10, a) : from(base).coreThreadPoolSize(5);
        String outcome = buildOutcome(invalid);
        Snapshot after = snapshot(base);
        String baseState = " baseMaxCore=" + after.sizes() + " base=" + after.queueAndOrder();
        if (independent) return "setters=ok build=" + outcome + baseState;

        String prefix = "first=" + outcome + baseState + " retry=";
        Builder next = from(base);
        ThreadPoolBulkheadConfig recovered;
        try {
            recovered = next.build();
        } catch (IllegalArgumentException error) {
            return prefix + exceptionName(error);
        }
        Snapshot retry = snapshot(recovered);
        return prefix + retry.sizes() + "," + retry.queueAndOrder() + (recovered == base ? ",same" : ",distinct");
    }

    private String reuse() {
        Builder builder = from(base).contextPropagator(b);
        ThreadPoolBulkheadConfig first = builder.build();
        String once = snapshot(first).ordinary();
        ThreadPoolBulkheadConfig second = builder.build();
        return "once=" + once + " base=" + snapshot(base).ordinary() + " first=" + snapshot(first).ordinary()
                + " second=" + snapshot(second).ordinary() + " firstIsSecond=" + (first == second);
    }

    public static String observe(String[] args) {
        PublicCaller f = new PublicCaller();
        return switch (args[0]) {
            case "q1" -> f.buildAndRead(from(f.base).queueCapacity(50).contextPropagator(f.b, f.c)).observation();
            case "q2" -> f.buildAndRead(from(f.base).queueCapacity(50).contextPropagator(f.c, f.b)).observation();
            case "q3" -> f.buildAndRead(f.custom(2, 50, f.a, f.b, f.c)).observation();
            case "q4" -> f.siblings();
            case "q5" -> f.invalid(false);
            case "q6" -> f.invalid(true);
            case "q7" -> f.reuse();
            default -> throw new IllegalArgumentException("Unknown history " + args[0]);
        };
    }

    private boolean baseIntact() {
        List<?> list = base.getContextPropagator();
        return base.getQueueCapacity() == 10 && base.getMaxThreadPoolSize() == 4
                && base.getCoreThreadPoolSize() == 2 && strategiesIntact(base)
                && list.size() == 1 && list.get(0) == a;
    }

    public static boolean isolatesQueue(int capacity) {
        PublicCaller f = new PublicCaller();
        Builder builder = from(f.base).queueCapacity(capacity).contextPropagator(f.b, f.c);
        boolean pre = f.baseIntact();
        ThreadPoolBulkheadConfig child = builder.build();
        List<?> list = child.getContextPropagator();
        return pre && f.baseIntact() && child != f.base && child.getQueueCapacity() == capacity
                && child.getMaxThreadPoolSize() == 4 && child.getCoreThreadPoolSize() == 2
                && f.strategiesIntact(child) && list.size() == 3
                && list.get(0) == f.a && list.get(1) == f.b && list.get(2) == f.c;
    }

    public static void main(String[] args) {
        System.out.println(isolatesQueue(Integer.parseInt(args[0])));
    }
}
