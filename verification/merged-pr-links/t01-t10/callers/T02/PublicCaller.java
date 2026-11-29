package campaign;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;
import org.springframework.boot.retry.RetryPolicySettings;
import org.springframework.core.retry.RetryPolicy;

public class PublicCaller {
    public static void observe(int id) {
        var values = new LinkedHashMap<String, String>();
        values.put("demo.max-retries", "3");
        if (id != 3) values.put("demo.timeout", id == 2 ? "750ms" : "250ms");
        var settings = new RetryPolicySettings();
        new Binder(new MapConfigurationPropertySource(values)).bind("demo", Bindable.ofInstance(settings)).get();
        var seen = new AtomicReference<Duration>();
        if (id == 4) settings.setFactory(builder -> {
            seen.set(builder.build().getTimeout());
            return builder.timeout(Duration.ofSeconds(2)).build();
        });
        Evidence.field("timeoutMs", settings.createRetryPolicy().getTimeout().toMillis());
        if (id == 3) Evidence.field("defaultMs", RetryPolicy.builder().build().getTimeout().toMillis());
        if (id == 4) Evidence.field("factoryMs", seen.get().toMillis());
    }
}
