package campaign;

import java.util.ArrayList;
import java.util.List;
import java.math.BigInteger;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.ConnectionMetaData;
import jakarta.jms.JMSException;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.AppenderBase;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.convert.DurationStyle;
import org.springframework.boot.health.autoconfigure.contributor.HealthContributorAutoConfiguration;
import org.springframework.boot.jms.autoconfigure.health.JmsHealthContributorAutoConfiguration;
import org.springframework.boot.jms.health.JmsHealthIndicator;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import static org.mockito.Mockito.*;

public class PublicCaller {
    record Event(String name, long time, String thread) {}

    static class Timeline {
        private final List<Event> events = new ArrayList<>();

        synchronized void add(String name) {
            events.add(new Event(name, System.nanoTime(), Thread.currentThread().getName()));
        }

        synchronized List<Event> snapshot() { return List.copyOf(events); }
    }

    static boolean providerEvent(Event e) {
        return !e.name().equals("timeout-warning") && !e.name().equals("health-returned");
    }

    public static void observe(int id) throws Exception {
        var factory = mock(ConnectionFactory.class);
        var connection = mock(Connection.class);
        var metadata = mock(ConnectionMetaData.class);
        var closed = new CountDownLatch(1);
        var secondClose = new CountDownLatch(1);
        var closeCount = new AtomicInteger();
        var connections = new AtomicInteger();
        var timeline = new Timeline();
        when(factory.createConnection()).thenAnswer(i -> { connections.incrementAndGet(); return connection; });
        when(connection.getMetaData()).thenAnswer(i -> { timeline.add("metadata"); return metadata; });
        when(metadata.getJMSProviderName()).thenReturn("probe");
        doAnswer(i -> {
            timeline.add("start");
            if (id == 5) throw new JMSException("early");
            if (id != 2 && closed.await(1000, TimeUnit.MILLISECONDS)) {
                timeline.add("start-threw");
                throw new JMSException("Connection closed");
            }
            timeline.add("ready");
            return null;
        }).when(connection).start();
        doAnswer(i -> {
            timeline.add("close");
            if (closeCount.incrementAndGet() == 2) secondClose.countDown();
            closed.countDown();
            return null;
        }).when(connection).close();
        Logger log = (Logger) LoggerFactory.getLogger(JmsHealthIndicator.class);
        var warnings = new AppenderBase<ILoggingEvent>() {
            @Override protected void append(ILoggingEvent e) {
                if (e.getLevel() == Level.WARN && e.getFormattedMessage().startsWith("Connection failed to start within"))
                    timeline.add("timeout-warning");
            }
        };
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
                timeline.add("health-returned");
                Evidence.field("status", health.getStatus().getCode());
                Evidence.field("provider", health.getDetails().get("provider"));
                String error = String.valueOf(health.getDetails().get("error"));
                Evidence.field("error", error);
                if (id == 5) {
                    Evidence.field("earlyError", error.contains("early"));
                    secondClose.await(7, TimeUnit.SECONDS);
                }
                var events = timeline.snapshot();
                long start = events.stream().filter(e -> e.name().equals("start")).findFirst().orElseThrow().time();
                Evidence.field("eventCount", events.size());
                for (int i = 0; i < events.size(); i++) {
                    var event = events.get(i);
                    Evidence.field("event." + i, event.name() + "\t" + (event.time() - start) + "\t" + event.thread());
                }
                var order = events.stream().filter(PublicCaller::providerEvent).map(Event::name).toList();
                if (id == 5) {
                    var closes = events.stream().filter(e -> e.name().equals("close")).toList();
                    Evidence.field("initialClose", events.stream().takeWhile(e -> !e.name().equals("health-returned"))
                            .filter(e -> e.name().equals("close")).count());
                    Evidence.field("totalClose", closes.size());
                    Evidence.field("laterCloseOnWatchdog", closes.size() > 1 && "jms-health-indicator".equals(closes.get(1).thread()));
                    Evidence.field("timeoutWarnings", events.stream().filter(e -> e.name().equals("timeout-warning")).count());
                }
                else {
                    long end = events.stream().filter(e -> e.name().equals("ready") || e.name().equals("start-threw"))
                            .findFirst().orElseThrow().time();
                    long ms = TimeUnit.NANOSECONDS.toMillis(end - start);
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
