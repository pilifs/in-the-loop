import com.github.benmanes.caffeine.cache.simulator.policy.AccessEvent;
import com.github.benmanes.caffeine.cache.simulator.policy.greedy_dual.CampPolicy;
import com.typesafe.config.ConfigFactory;
import java.util.Map;

public class WeightedHit {
    public static void main(String[] args) {
        CampPolicy policy = new CampPolicy(ConfigFactory.parseMap(Map.of("maximum-size", 3L))
                .withFallback(ConfigFactory.load().getConfig("caffeine.simulator")));
        for (long key = 1; key <= 3; key++) {
            policy.record(AccessEvent.forKeyAndWeight(key, 1));
        }
        policy.record(AccessEvent.forKeyAndWeight(3, 3));
        System.out.println("evicted: " + policy.stats().evictionCount());
        policy.finished();
    }
}
