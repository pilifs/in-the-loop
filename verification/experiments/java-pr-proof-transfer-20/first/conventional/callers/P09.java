import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;
import java.time.Duration;

public final class P09 {
    public static void main(String[] args) {
        ThreadPoolBulkheadConfig base = ThreadPoolBulkheadConfig.custom()
                .coreThreadPoolSize(1).maxThreadPoolSize(2)
                .queueCapacity(3).keepAliveDuration(Duration.ofSeconds(7)).build();
        ThreadPoolBulkheadConfig derived = ThreadPoolBulkheadConfig.from(base).queueCapacity(9).build();
        System.out.println("base_queue=" + base.getQueueCapacity());
        System.out.println("derived_queue=" + derived.getQueueCapacity());
        System.out.println("same_object=" + (base == derived));
        System.out.println("control_keep_alive_seconds=" + base.getKeepAliveDuration().getSeconds()
                + "," + derived.getKeepAliveDuration().getSeconds());
    }
}
