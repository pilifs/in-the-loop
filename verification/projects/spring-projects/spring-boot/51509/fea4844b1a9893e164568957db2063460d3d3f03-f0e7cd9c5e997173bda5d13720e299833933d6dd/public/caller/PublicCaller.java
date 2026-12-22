import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.function.Consumer;

import org.springframework.boot.http.client.ClientHttpRequestFactoryBuilder;
import org.springframework.boot.http.client.JdkClientHttpRequestFactoryBuilder;
import org.springframework.boot.http.client.reactive.ClientHttpConnectorBuilder;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.http.client.reactive.JdkClientHttpConnector;

/**
 * Spring Boot #51509: a null callback handed to withCustomizer on the HTTP client builders.
 *
 * Every history keeps the builder it starts from, registers on it, and follows the saved builder separately
 * afterwards. Construction is kept apart from HTTP traffic, as in examples/603-boot-webflux-milestone-codecs:
 * factories and connectors are built and compared by identity, and no request is sent.
 */
public class PublicCaller {

    /** A named customizer of the JDK request factory that records each factory it is called with, and its turn. */
    static final class FactoryRecording implements Consumer<JdkClientHttpRequestFactory> {

        private final String label;

        private final List<String> order;

        private final List<Object> received = new ArrayList<>();

        FactoryRecording(String label, List<String> order) {
            this.label = label;
            this.order = order;
        }

        @Override
        public void accept(JdkClientHttpRequestFactory factory) {
            this.received.add(factory);
            this.order.add(this.label);
        }

        List<Object> received() {
            return this.received;
        }

    }

    /**
     * What a registration did: the builder it returned, or the type and message of what it threw, its cause, and the
     * first frame of the stack that is in Boot's own code, which is where the call was refused.
     */
    static String registration(Callable<Object> call) {
        Object returned;
        try {
            returned = call.call();
        }
        catch (Throwable ex) {
            String where = "no frame in Boot";
            for (StackTraceElement frame : ex.getStackTrace()) {
                if (frame.getClassName().startsWith("org.springframework.boot.")) {
                    String type = frame.getClassName();
                    where = type.substring(type.lastIndexOf('.') + 1) + "." + frame.getMethodName();
                    break;
                }
            }
            return "throws " + ex.getClass().getName() + "(" + ((ex.getMessage() == null) ? "no message" : Recorder.text(ex.getMessage())) + ")"
                    + ((ex.getCause() == null) ? ", no cause" : ", cause " + ex.getCause().getClass().getName()) + ", refused in " + where;
        }
        return "returns " + ((returned == null) ? "null" : "a builder");
    }

    private static String type(Object built) {
        return (built == null) ? "null" : built.getClass().getName();
    }

    private static String nullOnSingle() {
        JdkClientHttpRequestFactoryBuilder saved = ClientHttpRequestFactoryBuilder.jdk();
        String refused = registration(() -> saved.withCustomizer(null));
        return "ClientHttpRequestFactoryBuilder.jdk().withCustomizer(null) " + refused + "; nothing was built before that; the saved builder then builds "
                + type(saved.build());
    }

    private static String recordingConsumer() {
        List<String> order = new ArrayList<>();
        FactoryRecording consumer = new FactoryRecording("consumer", order);
        JdkClientHttpRequestFactoryBuilder original = ClientHttpRequestFactoryBuilder.jdk();
        JdkClientHttpRequestFactoryBuilder returned = original.withCustomizer(consumer);
        int duringRegistration = consumer.received().size();
        JdkClientHttpRequestFactory first = returned.build();
        int afterFirst = consumer.received().size();
        boolean same = afterFirst == 1 && consumer.received().get(0) == first;
        JdkClientHttpRequestFactory second = original.build();
        return "withCustomizer(consumer) returns another builder: " + (returned != original) + "; callbacks during registration " + duringRegistration
                + "; the returned builder builds " + type(first) + " and the consumer has been called " + afterFirst
                + " time(s), with that factory: " + same + "; the original builder then builds another factory: " + (second != null && second != first)
                + ", and the consumer has been called " + consumer.received().size() + " time(s)";
    }

    private static String nullInCollection() {
        JdkClientHttpRequestFactoryBuilder saved = ClientHttpRequestFactoryBuilder.jdk();
        List<Consumer<JdkClientHttpRequestFactory>> customizers = Collections.singletonList(null);
        String refused = registration(() -> saved.withCustomizers(customizers));
        return "ClientHttpRequestFactoryBuilder.jdk().withCustomizers(singletonList(null)) " + refused + "; the saved builder then builds "
                + type(saved.build());
    }

    private static String otherPaths() {
        int[] built = new int[2];
        ClientHttpRequestFactoryBuilder<JdkClientHttpRequestFactory> factoryLambda = (settings) -> {
            built[0]++;
            return new JdkClientHttpRequestFactory();
        };
        ClientHttpConnectorBuilder<JdkClientHttpConnector> connectorLambda = (settings) -> {
            built[1]++;
            return new JdkClientHttpConnector();
        };
        String connector = registration(() -> ClientHttpConnectorBuilder.jdk().withCustomizer(null));
        String factoryDefault = registration(() -> factoryLambda.withCustomizer(null));
        String connectorDefault = registration(() -> connectorLambda.withCustomizer(null));
        return "ClientHttpConnectorBuilder.jdk().withCustomizer(null) " + connector + " | a lambda ClientHttpRequestFactoryBuilder.withCustomizer(null) "
                + factoryDefault + ", and its build(settings) ran " + built[0] + " time(s) | a lambda ClientHttpConnectorBuilder.withCustomizer(null) "
                + connectorDefault + ", and its build(settings) ran " + built[1] + " time(s)";
    }

    private static String otherBuilders() {
        List<String> out = new ArrayList<>();
        out.add("request factory httpComponents() " + registration(() -> ClientHttpRequestFactoryBuilder.httpComponents().withCustomizer(null)));
        out.add("request factory jetty() " + registration(() -> ClientHttpRequestFactoryBuilder.jetty().withCustomizer(null)));
        out.add("request factory reactor() " + registration(() -> ClientHttpRequestFactoryBuilder.reactor().withCustomizer(null)));
        out.add("request factory simple() " + registration(() -> ClientHttpRequestFactoryBuilder.simple().withCustomizer(null)));
        out.add("connector httpComponents() " + registration(() -> ClientHttpConnectorBuilder.httpComponents().withCustomizer(null)));
        out.add("connector jetty() " + registration(() -> ClientHttpConnectorBuilder.jetty().withCustomizer(null)));
        out.add("connector reactor() " + registration(() -> ClientHttpConnectorBuilder.reactor().withCustomizer(null)));
        return String.join(" | ", out);
    }

    private static String nullBetweenTwo() {
        List<String> order = new ArrayList<>();
        FactoryRecording first = new FactoryRecording("first", order);
        FactoryRecording second = new FactoryRecording("second", order);
        JdkClientHttpRequestFactoryBuilder one = ClientHttpRequestFactoryBuilder.jdk().withCustomizer(first);
        String refused = registration(() -> one.withCustomizer(null));
        JdkClientHttpRequestFactoryBuilder two = one.withCustomizer(second);
        JdkClientHttpRequestFactory built = two.build();
        List<String> fromTwo = new ArrayList<>(order);
        boolean sameFactory = first.received().size() == 1 && second.received().size() == 1 && first.received().get(0) == built
                && second.received().get(0) == built;
        order.clear();
        JdkClientHttpRequestFactory again = one.build();
        return "on a builder that holds the customizer first, withCustomizer(null) " + refused + "; withCustomizer(second) on the same builder, then build: callbacks "
                + fromTwo + ", each with the built factory: " + sameFactory + "; the builder that holds first alone then builds another factory: "
                + (again != built) + ", with callbacks " + order;
    }

    public static String observe(String[] args) {
        switch (args[0]) {
            case "null on the JDK request factory builder":
                return nullOnSingle();
            case "recording consumer":
                return recordingConsumer();
            case "collection with one null element":
                return nullInCollection();
            case "null on the JDK connector builder and on two lambda builders":
                return otherPaths();
            case "null on every other builder":
                return otherBuilders();
            case "null between two customizers":
                return nullBetweenTwo();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
