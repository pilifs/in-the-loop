import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

/**
 * X4.6's state of Resilience4j #2506 as public calls alone make it, with nothing shaped: the bulkhead queues W1's
 * and W2's timeouts on its own shared scheduler, whose first `schedule` starts a worker thread that then waits, in a
 * timed park, for the one-day deadline.
 *
 * The same two actors as X4.6: actor 0 is H's `releasePermission()`, actor 1 is `W1.cancel(false)`. It is no claim
 * of its own. It records what the explorer answers to the positive-wait state when the scenario gates no timer: the
 * worker is a live thread that is no registered actor.
 */
public final class OnePermitOwnedOnceOnTheBulkheadsOwnScheduler {
    static Bulkhead bulkhead;
    static CompletableFuture<Void> w1, w2;
    static volatile String release = "not-ended";
    static volatile String cancel = "not-ended";

    static void setup() {
        bulkhead = Bulkhead.of("one", BulkheadConfig.custom().maxConcurrentCalls(1).maxWaitDuration(Duration.ofDays(1))
                .fairCallHandlingStrategyEnabled(true).build());
        bulkhead.acquirePermission();                                                       // H
        w1 = bulkhead.acquirePermissionAsync();
        w2 = bulkhead.acquirePermissionAsync();
        if (w1 == w2 || w1.isDone() || w2.isDone() || bulkhead.getMetrics().getAvailableConcurrentCalls() != 0) {
            throw new IllegalStateException("not the registered state");
        }
    }

    static void actor0() {
        bulkhead.releasePermission();
        release = "returned";
    }

    static void actor1() {
        cancel = w1.cancel(false) ? "true" : "false";
    }

    static String observe() {
        return "cancel=" + cancel + " release=" + release + " W1-done=" + w1.isDone() + " W1-cancelled=" + w1.isCancelled() + " W2-done=" + w2.isDone()
                + " available=" + bulkhead.getMetrics().getAvailableConcurrentCalls();
    }
}
