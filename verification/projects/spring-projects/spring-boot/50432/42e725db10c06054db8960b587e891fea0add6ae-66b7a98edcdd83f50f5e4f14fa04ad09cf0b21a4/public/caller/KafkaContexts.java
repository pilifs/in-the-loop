import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.ssl.SslAutoConfiguration;
import org.springframework.boot.kafka.autoconfigure.KafkaAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

/**
 * The Kafka context runner the brief asks U26 and U30 to share (EW-1): Boot's Kafka auto-configuration with its SSL
 * bundles, a new narrow context for every history, and nothing started. The admin creates no topics, listener
 * containers and Kafka Streams are told not to start, and no row sends, polls or connects.
 */
public final class KafkaContexts {
    private KafkaContexts() {
    }

    static ApplicationContextRunner runner() {
        return new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(KafkaAutoConfiguration.class, SslAutoConfiguration.class))
            .withPropertyValues("spring.kafka.admin.auto-create=false", "spring.kafka.listener.auto-startup=false",
                    "spring.kafka.streams.auto-startup=false");
    }
}
