import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

import org.springframework.http.HttpMethod;
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import reactor.core.publisher.Mono;

public class PublicCaller {
    private static final class Probe {
        int callbacks;
        HttpRequest nativeRequest;
        String deadline;

        String read(JdkClientHttpConnector connector) {
            String result = "returned";
            try {
                // The callback is synchronous. Never subscribe to the deferred send.
                connector.connect(HttpMethod.GET, URI.create("https://example.invalid/"), request -> {
                    callbacks++;
                    nativeRequest = request.getNativeRequest();
                    deadline = nativeRequest.timeout().toString();
                    return Mono.empty();
                });
            } catch (IllegalArgumentException failure) {
                result = failure.getClass().getName() + " cause=" + failure.getCause();
            }
            return result + " callbacks=" + callbacks + " timeout=" + deadline;
        }
    }

    public static String observe(String[] args) {
        var connector = new JdkClientHttpConnector();
        var first = new Probe();
        switch (args[0]) {
            case "1" -> connector.setReadTimeout(Duration.ZERO);
            case "2" -> connector.setReadTimeout(Duration.ofMillis(1));
            case "3" -> { }
            case "4" -> {
                connector.setReadTimeout(Duration.ofSeconds(3));
                String prior = first.read(connector);
                connector.setReadTimeout(Duration.ZERO);
                String next = new Probe().read(connector);
                return prior + " / " + next + " / retained=" + first.nativeRequest.timeout();
            }
            default -> throw new IllegalArgumentException();
        }
        return first.read(connector);
    }
}
