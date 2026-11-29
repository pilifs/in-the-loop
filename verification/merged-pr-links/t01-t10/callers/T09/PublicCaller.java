package campaign;

import java.util.Collections;
import java.util.ArrayList;
import java.util.List;
import java.math.BigInteger;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.ConnectionMetaData;
import jakarta.jms.JMSException;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.convert.DurationStyle;
import org.springframework.boot.health.autoconfigure.contributor.HealthContributorAutoConfiguration;
import org.springframework.boot.jms.autoconfigure.health.JmsHealthContributorAutoConfiguration;
import org.springframework.boot.jms.health.JmsHealthIndicator;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import static org.mockito.Mockito.*;

public class PublicCaller {
    public static void observe(int id) throws Exception {
        var factory = mock(ConnectionFactory.class);
        var connection = mock(Connection.class);
        var metadata = mock(ConnectionMetaData.class);
        var closed = new CountDownLatch(1);
        var secondClose = new CountDownLatch(1);
        var closeCount = new AtomicInteger();
        var connections = new AtomicInteger();
        var entered = new AtomicLong();
        var resolvedMs = new AtomicLong();
        List<String> order = Collections.synchronizedList(new ArrayList<>());
        List<String> closeThreads = Collections.synchronizedList(new ArrayList<>());
        when(factory.createConnection()).thenAnswer(i -> { connections.incrementAndGet(); return connection; });
        when(connection.getMetaData()).thenAnswer(i -> { order.add("metadata"); return metadata; });
        when(metadata.getJMSProviderName()).thenReturn("probe");
        doAnswer(i -> {
            order.add("start");
            entered.set(System.nanoTime());
            if (id == 5) throw new JMSException("early");
            if (id != 2 && closed.await(1000, TimeUnit.MILLISECONDS)) {
                resolvedMs.set(TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - entered.get()));
                order.add("start-threw");
                throw new JMSException("Connection closed");
            }
            resolvedMs.set(TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - entered.get()));
            order.add("ready");
            return null;
        }).when(connection).start();
        doAnswer(i -> {
            order.add("close");
            closeThreads.add(Thread.currentThread().getName());
            if (closeCount.incrementAndGet() == 2) secondClose.countDown();
            closed.countDown();
            return null;
        }).when(connection).close();
        Logger log = (Logger) LoggerFactory.getLogger(JmsHealthIndicator.class);
        var warnings = new ListAppender<ILoggingEvent>();
        warnings.start();
        log.addAppender(warnings);
        try {
            var runner = new ApplicationContextRunner().withConfiguration(AutoConfigurations.of(
                    HealthContributorAutoConfiguration.class, JmsHealthContributorAutoConfiguration.class))
                    .withBean(ConnectionFactory.class, () -> factory);
            String duration = id == 6 ? "106752d" : id == 4 ? "0ms" : "100ms";
            if (id != 3) runner = runner.withPropertyValues("management.health.jms.start-timeout=" + duration);
            runner.run(ctx -> {
                if (id == 6) {
                    var configured = DurationStyle.detectAndParse(duration);
                    var nanos = BigInteger.valueOf(configured.getSeconds()).multiply(BigInteger.valueOf(1_000_000_000L))
                            .add(BigInteger.valueOf(configured.getNano()));
                    Evidence.field("indicatorCreated", ctx.getBean(JmsHealthIndicator.class) != null);
                    Evidence.field("fitsSignedNanos", nanos.compareTo(BigInteger.valueOf(Long.MAX_VALUE)) <= 0);
                    Evidence.field("connections", connections.get());
                    return;
                }
                if (id == 4) {
                    Throwable root = ctx.getStartupFailure();
                    if (root == null) Evidence.field("bean", ctx.getBean(JmsHealthIndicator.class) != null ? "present" : "absent");
                    else {
                        while (root.getCause() != null) root = root.getCause();
                        Evidence.field("bean", root.getClass().getSimpleName());
                        Evidence.field("positiveMessage", root.getMessage().contains("greater than 0"));
                    }
                    Evidence.field("connections", connections.get());
                    return;
                }
                var health = ctx.getBean(JmsHealthIndicator.class).health();
                Evidence.field("status", health.getStatus().getCode());
                Evidence.field("provider", health.getDetails().get("provider"));
                String error = String.valueOf(health.getDetails().get("error"));
                Evidence.field("error", error);
                if (id == 5) {
                    Evidence.field("earlyError", error.contains("early"));
                    Evidence.field("initialClose", closeCount.get());
                    secondClose.await(7, TimeUnit.SECONDS);
                    Evidence.field("totalClose", closeCount.get());
                    Evidence.field("laterCloseOnWatchdog", closeThreads.size() > 1 && "jms-health-indicator".equals(closeThreads.get(1)));
                    Evidence.field("timeoutWarnings", warnings.list.stream().filter(e -> e.getLevel() == Level.WARN
                            && e.getFormattedMessage().startsWith("Connection failed to start within")).count());
                }
                else {
                    long ms = resolvedMs.get();
                    // A scheduling overrun makes this sample inconclusive on either pin.
                    if (id == 2 ? ms >= 90 : order.contains("start-threw") ? ms < 25 || ms > 750 : ms < 900 || ms > 3000)
                        throw new IllegalStateException("Invalid start schedule at " + ms + "ms");
                    Evidence.field("startElapsedMs", ms);
                    Evidence.field("closedError", error.contains("Connection closed"));
                }
                Evidence.field("order", String.join(",", order));
            });
        }
        finally { closed.countDown(); log.detachAppender(warnings); warnings.stop(); }
    }
}
