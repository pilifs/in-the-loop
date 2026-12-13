import com.github.benmanes.caffeine.cache.simulator.policy.AccessEvent;
import com.github.benmanes.caffeine.cache.simulator.policy.Policy;
import com.github.benmanes.caffeine.cache.simulator.policy.greedy_dual.CampPolicy;
import com.github.benmanes.caffeine.cache.simulator.policy.greedy_dual.GDWheelPolicy;
import com.typesafe.config.Config;
import com.typesafe.config.ConfigFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class PublicCaller {
    private static String history(Policy policy, int question) {
        List<Long> counts = new ArrayList<>();
        for (int i = 0; i < 4; i++) {
            int key = question == 2 ? 3 - i : i;
            int weight = question == 3 ? 100 : 1_000_000_000;
            if (question == 5) {
                key = Math.min(i, 2);
                weight = i == 3 ? 3 : 1;
            }
            policy.record(AccessEvent.forKeyAndWeight(key, weight));
            counts.add(policy.stats().evictionCount());
        }
        if (question < 4) return counts.toString();
        try {
            policy.finished();
            return counts + " normal";
        } catch (RuntimeException problem) {
            return counts + " " + problem.getClass().getName();
        }
    }

    public static String observe(String[] args) {
        int q = Integer.parseInt(args[0]);
        Config config = ConfigFactory.parseMap(Map.of("maximum-size", q == 5 ? 3L : 3_000_000_000L))
                .withFallback(ConfigFactory.load().getConfig("caffeine.simulator"));
        String camp = history(new CampPolicy(config), q);
        return q == 5 ? camp : camp + " | " + history(new GDWheelPolicy(config), q);
    }
}
