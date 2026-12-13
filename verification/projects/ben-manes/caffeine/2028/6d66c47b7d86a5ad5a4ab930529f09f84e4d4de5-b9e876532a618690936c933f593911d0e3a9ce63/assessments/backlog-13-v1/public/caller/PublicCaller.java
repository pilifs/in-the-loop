import com.github.benmanes.caffeine.jcache.configuration.TypesafeConfigurator;
import com.typesafe.config.Config;
import com.typesafe.config.ConfigFactory;
import javax.cache.CacheException;
import javax.cache.event.CacheEntryListener;

public class PublicCaller {
    public static final class Audit implements CacheEntryListener<Object, Object> {
        public Audit() {}
    }

    public static String observe(String[] args) {
        int q = Integer.parseInt(args[0]);
        String[] flags = {"", "", "synchronous=true", "old-value-required=true, synchronous=true",
                "old-value-required=true, synchronous=[1]", "old-value-required=null, synchronous=true"};
        String path = "caffeine.jcache.listeners.audit";
        Config config = ConfigFactory.parseString(
                "caffeine.jcache.orders.listeners=[" + path + "]\n"
                + path + " { class=\"" + Audit.class.getName() + "\"\n" + flags[q] + "\n}")
                .withFallback(ConfigFactory.load()).resolve();
        String oldValue = path + ".old-value-required";
        if (q == 5 && !(config.hasPathOrNull(oldValue) && config.getIsNull(oldValue)))
            throw new AssertionError("explicit null required");
        String prefix = q == 5 ? "explicit null | " : "";
        try {
            var cache = TypesafeConfigurator.from(config, "orders").orElseThrow();
            var listeners = cache.getCacheEntryListenerConfigurations().iterator();
            var listener = listeners.next();
            if (listeners.hasNext()) throw new AssertionError("extra listener");
            return prefix + listener.isOldValueRequired() + "," + listener.isSynchronous();
        } catch (CacheException problem) {
            Throwable cause = problem.getCause();
            return prefix + problem.getClass().getName() + " <- " + cause.getClass().getName()
                    + " " + cause.getMessage();
        }
    }
}
