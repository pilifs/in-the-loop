import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.kafka.annotation.EnableKafkaStreams;
import org.springframework.kafka.config.StreamsBuilderFactoryBean;
import org.springframework.kafka.config.StreamsBuilderFactoryBeanConfigurer;

/**
 * U30: what a Kafka Streams factory receives from the configurer Boot contributes, and from the ordered configurers of
 * a context the way Spring for Apache Kafka applies them. Nothing is started and no topology is built.
 */
public class PublicCaller {
    static final String BOOT = "kafkaPropertiesStreamsBuilderFactoryBeanConfigurer";

    /** The Streams configuration of the brief's scenario. */
    @Configuration(proxyBeanMethods = false)
    @EnableKafkaStreams
    public static class Streams {
    }

    /** A Streams factory that records the two setters the brief names and keeps the flag it was last given. */
    public static final class Recipient extends StreamsBuilderFactoryBean {
        final List<String> leaveGroupCalls = new ArrayList<>();

        final List<String> autoStartupCalls = new ArrayList<>();

        boolean leaveGroupOnClose;

        @Override
        public void setLeaveGroupOnClose(boolean leaveGroupOnClose) {
            this.leaveGroupCalls.add(String.valueOf(leaveGroupOnClose));
            this.leaveGroupOnClose = leaveGroupOnClose;
            super.setLeaveGroupOnClose(leaveGroupOnClose);
        }

        @Override
        public void setAutoStartup(boolean autoStartup) {
            this.autoStartupCalls.add(String.valueOf(autoStartup));
            super.setAutoStartup(autoStartup);
        }

        String flags() {
            return "leaveGroupOnClose=" + this.leaveGroupOnClose + " / autoStartup=" + isAutoStartup();
        }

        String read() {
            return "leave-group calls=" + this.leaveGroupCalls + " / " + flags() + " / auto-startup calls=" + this.autoStartupCalls;
        }
    }

    /** U30.6 and U30.7: a configurer of the application's own that asks to leave the group, at a given order. */
    public static final class OwnConfigurer implements StreamsBuilderFactoryBeanConfigurer {
        private final int order;

        public OwnConfigurer(int order) {
            this.order = order;
        }

        @Override
        public void configure(StreamsBuilderFactoryBean factoryBean) {
            factoryBean.setLeaveGroupOnClose(true);
        }

        @Override
        public int getOrder() {
            return this.order;
        }
    }

    @Configuration(proxyBeanMethods = false)
    public static class DefaultOrder {
        @Bean
        OwnConfigurer ordersConfigurer() {
            return new OwnConfigurer(0);
        }
    }

    @Configuration(proxyBeanMethods = false)
    public static class FirstOrder {
        @Bean
        OwnConfigurer ordersConfigurer() {
            return new OwnConfigurer(Ordered.HIGHEST_PRECEDENCE);
        }
    }

    public static String observe(String[] args) {
        String history = args[0];
        ApplicationContextRunner runner = KafkaContexts.runner().withPropertyValues("spring.application.name=demo");
        switch (history) {
            case "property", "twice" -> runner = runner.withUserConfiguration(Streams.class)
                .withPropertyValues("spring.kafka.streams.leave-group-on-close=" + args[1]);
            case "omitted", "preset" -> runner = runner.withUserConfiguration(Streams.class);
            case "own-default" -> runner = runner.withUserConfiguration(DefaultOrder.class, Streams.class);
            case "own-first" -> runner = runner.withUserConfiguration(FirstOrder.class, Streams.class);
            default -> throw new IllegalArgumentException(history);
        }
        String[] result = new String[1];
        runner.run((context) -> result[0] = (context.getStartupFailure() != null)
                ? Starts.failure(context.getStartupFailure()) : read(history, context));
        return result[0];
    }

    private static String read(String history, AssertableApplicationContext context) {
        String[] names = context.getBeanNamesForType(StreamsBuilderFactoryBeanConfigurer.class);
        if (history.startsWith("own-")) {
            List<String> order = new ArrayList<>();
            Recipient recipient = new Recipient();
            context.getBeanProvider(StreamsBuilderFactoryBeanConfigurer.class).orderedStream().forEach((configurer) -> {
                order.add((configurer instanceof OwnConfigurer) ? "the application's" : "Boot's");
                configurer.configure(recipient);
            });
            return "configurers in the order Spring applies them=" + order + " / " + recipient.read();
        }
        if (names.length != 1 || !names[0].equals(BOOT)) {
            return "StreamsBuilderFactoryBeanConfigurer beans=" + Arrays.toString(names);
        }
        StreamsBuilderFactoryBeanConfigurer configurer = context.getBean(StreamsBuilderFactoryBeanConfigurer.class);
        Recipient first = new Recipient();
        switch (history) {
            case "omitted":
                configurer.configure(first);
                return first.flags() + " / auto-startup calls=" + first.autoStartupCalls;
            case "preset":
                first.setLeaveGroupOnClose(true);
                first.leaveGroupCalls.clear();
                configurer.configure(first);
                return "set to true by the application, then configured: configurer's " + first.read();
            case "twice":
                Recipient second = new Recipient();
                first.setLeaveGroupOnClose(false);
                second.setLeaveGroupOnClose(false);
                first.leaveGroupCalls.clear();
                second.leaveGroupCalls.clear();
                configurer.configure(first);
                String afterFirst = first.flags();
                configurer.configure(second);
                return "first: " + afterFirst + " / second: " + second.flags() + " / first after the second: " + first.flags();
            default:
                configurer.configure(first);
                return first.read();
        }
    }
}
