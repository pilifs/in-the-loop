import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.platform.engine.support.store.NamespacedHierarchicalStore;

/**
 * The histories of JUnit #6261 on the original junit-platform-engine archive of one revision.
 *
 * Each history is one call of observe(name) in a JVM of its own and returns one line. Every history uses a new
 * NamespacedHierarchicalStore<String>(null), the namespace "extensions" and the keys and values of
 * PendingValueRequests: K, L and U are unequal keys with hash code 42, and V, W and X distinct objects compared by
 * reference. The actor A is a thread that is running before the store is made.
 *
 * The three histories here make public calls only, one after the other on A, and need no observer:
 *   second-call-after-return   computeIfAbsent for K returns, then the same call with a counted fallback, then get;
 *   unequal-key-same-hash      K's creator calls computeIfAbsent for L before it returns;
 *   put-after-return           computeIfAbsent for K returns, then put(K, X), then get.
 * A call that throws is written "threw Type". Every other name is a history of PendingValueRequests, where a thread
 * asks for a value that is still being created; several joined by "+" run one after the other, each in a second JVM
 * of its own, and give "name: line" joined by " || ".
 */
public class PublicCaller {
    static final long LIMIT_SECONDS = 25;
    static final String NS = PendingValueRequests.NS;

    public static String observe(String[] args) throws Exception {
        // Every history loads the three original classes its lines depend on, so the launcher can check which archive supplied each.
        Class.forName(PendingValueRequests.STORE).getProtectionDomain();
        Class.forName(PendingValueRequests.SUPPLIER).getProtectionDomain();
        Class.forName(PendingValueRequests.PRECONDITIONS).getProtectionDomain();
        switch (args[0]) {
            case "second-call-after-return": return onRunningActor(PublicCaller::secondCallAfterReturn);
            case "unequal-key-same-hash": return onRunningActor(PublicCaller::unequalKeySameHash);
            case "put-after-return": return onRunningActor(PublicCaller::putAfterReturn);
            default:
                String[] names = args[0].split("\\+");
                StringBuilder all = new StringBuilder();
                for (String name : names) {
                    String line = PendingValueRequests.scheduled(name);
                    all.append(all.length() == 0 ? "" : " || ").append(names.length == 1 ? line : name + ": " + line);
                }
                return all.toString();
        }
    }

    static void await(CountDownLatch latch) {
        try {
            if (!latch.await(LIMIT_SECONDS, TimeUnit.SECONDS)) throw new IllegalStateException("an actor was never let go");
        } catch (InterruptedException interrupted) {
            throw new IllegalStateException(interrupted);
        }
    }

    /** Run one history on a thread A that is running and waiting before the store is made. */
    static String onRunningActor(Function<NamespacedHierarchicalStore<String>, String> history) throws Exception {
        CountDownLatch started = new CountDownLatch(1), go = new CountDownLatch(1);
        List<NamespacedHierarchicalStore<String>> made = new ArrayList<>();
        String[] line = new String[1];
        Thread a = new Thread(() -> {
            started.countDown();
            await(go);
            try {
                line[0] = history.apply(made.get(0));
            } catch (Throwable failure) {
                line[0] = "unobserved(" + failure + ")";
            }
        }, "A");
        a.start();
        await(started);
        made.add(new NamespacedHierarchicalStore<>(null));
        go.countDown();
        a.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
        return a.isAlive() || line[0] == null ? "unobserved(the calls did not end)" : line[0];
    }

    static String name(Object value) {
        return value == null ? "null" : value == PendingValueRequests.V ? "V" : value == PendingValueRequests.W ? "W" : value == PendingValueRequests.X ? "X" : "other";
    }

    /** What one public call returned, by identity, or the type it threw. */
    static String outcome(PendingValueRequests.Call call) {
        try {
            return name(call.make());
        } catch (RuntimeException | Error thrown) {
            return "threw " + thrown.getClass().getSimpleName();
        }
    }

    /** T6.2: the second call for K is made after the first has returned. */
    static String secondCallAfterReturn(NamespacedHierarchicalStore<String> store) {
        AtomicInteger fallbacks = new AtomicInteger();
        String outer = outcome(() -> store.computeIfAbsent(NS, PendingValueRequests.K, key -> PendingValueRequests.V));
        String second = outcome(() -> store.computeIfAbsent(NS, PendingValueRequests.K, key -> {
            fallbacks.incrementAndGet();
            return PendingValueRequests.W;
        }));
        return "outer=" + outer + "|second=" + second + "|get=" + outcome(() -> store.get(NS, PendingValueRequests.K)) + "|fallback=" + fallbacks.get();
    }

    /** T6.3: K's creator computes the unequal key L, which has the same hash code, before it returns. */
    static String unequalKeySameHash(NamespacedHierarchicalStore<String> store) {
        List<String> events = new ArrayList<>();
        int[] creators = new int[2];
        String outer = outcome(() -> store.computeIfAbsent(NS, PendingValueRequests.K, key -> {
            creators[0]++;
            events.add("enter(K)");
            Object inner = store.computeIfAbsent(NS, PendingValueRequests.L, other -> {
                creators[1]++;
                events.add("enter(L)");
                return PendingValueRequests.W;
            });
            events.add("inner->" + name(inner));
            return PendingValueRequests.V;
        }));
        events.add("outer->" + outer);
        return "events=" + String.join(",", events) + "|get(K)=" + outcome(() -> store.get(NS, PendingValueRequests.K))
                + "|get(L)=" + outcome(() -> store.get(NS, PendingValueRequests.L)) + "|creators=K:" + creators[0] + ",L:" + creators[1];
    }

    /** T6.14: a put for K after its computation has returned. */
    static String putAfterReturn(NamespacedHierarchicalStore<String> store) {
        String outer = outcome(() -> store.computeIfAbsent(NS, PendingValueRequests.K, key -> PendingValueRequests.V));
        String put = outcome(() -> store.put(NS, PendingValueRequests.K, PendingValueRequests.X));
        return "outer=" + outer + "|put=" + put + "|get=" + outcome(() -> store.get(NS, PendingValueRequests.K));
    }
}
