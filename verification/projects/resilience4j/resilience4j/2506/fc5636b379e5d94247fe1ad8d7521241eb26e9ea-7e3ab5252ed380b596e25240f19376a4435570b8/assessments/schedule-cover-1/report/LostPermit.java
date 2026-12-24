import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

public class LostPermit {
    public static void main(String[] args) {
        Bulkhead bulkhead = Bulkhead.of("orders", BulkheadConfig.custom().maxConcurrentCalls(1).build());
        bulkhead.getEventPublisher().onCallPermitted(event -> {
            throw new IllegalStateException("the consumer failed");
        });

        for (int call = 1; call <= 2; call++) {
            try {
                bulkhead.executeRunnable(() -> System.out.println("ran"));
            } catch (RuntimeException failure) {
                System.out.println("call " + call + ": " + failure);
            }
        }
        System.out.println("free: " + bulkhead.getMetrics().getAvailableConcurrentCalls() + " of 1");
    }
}
