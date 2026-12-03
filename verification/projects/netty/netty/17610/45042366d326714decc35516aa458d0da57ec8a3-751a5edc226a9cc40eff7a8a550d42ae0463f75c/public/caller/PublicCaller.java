import io.netty.util.HashedWheelTimer;
import io.netty.util.Timeout;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PublicCaller {
    public static String observe(String[] args) {
        HashedWheelTimer timer = new HashedWheelTimer();
        AtomicInteger fired = new AtomicInteger();
        try {
            if (args[0].equals("empty")) {
                timer.start();
                return "unprocessed=" + timer.stop().size() + "|fired=" + fired.get();
            }
            Timeout timeout = timer.newTimeout(t -> fired.incrementAndGet(), 1, TimeUnit.DAYS);
            long pending = timer.pendingTimeouts();
            Set<Timeout> unprocessed = timer.stop();
            return "pendingBeforeStop=" + pending + "|returned=" + unprocessed.contains(timeout)
                + "|size=" + unprocessed.size() + "|fired=" + fired.get();
        } finally {
            timer.stop();
        }
    }
}
