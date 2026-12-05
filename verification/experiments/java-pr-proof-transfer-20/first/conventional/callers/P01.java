import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.http.client.JdkClientHttpRequestFactory;

public final class P01 {
    private static String get(JdkClientHttpRequestFactory factory, URI endpoint) {
        try (ClientHttpResponse response = factory.createRequest(endpoint, HttpMethod.GET).execute()) {
            String body = new String(response.getBody().readAllBytes(), StandardCharsets.UTF_8);
            return "status=" + response.getStatusCode().value() + ",body=" + body;
        } catch (IOException | RuntimeException failure) {
            return "error=" + failure.getClass().getName();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/delayed", exchange -> {
            try {
                Thread.sleep(200);
                byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, body.length);
                exchange.getResponseBody().write(body);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } finally {
                exchange.close();
            }
        });
        server.start();
        try {
            URI endpoint = URI.create("http://127.0.0.1:" + server.getAddress().getPort() + "/delayed");
            HttpClient client = HttpClient.newBuilder()
                    .proxy(ProxySelector.of(null))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();
            JdkClientHttpRequestFactory positive = new JdkClientHttpRequestFactory(client);
            positive.setReadTimeout(Duration.ofSeconds(5));
            System.out.println("control_positive=" + get(positive, endpoint));

            JdkClientHttpRequestFactory integerZero = new JdkClientHttpRequestFactory(client);
            integerZero.setReadTimeout(0);
            System.out.println("zero_int=" + get(integerZero, endpoint));

            JdkClientHttpRequestFactory durationZero = new JdkClientHttpRequestFactory(client);
            durationZero.setReadTimeout(Duration.ZERO);
            System.out.println("zero_duration=" + get(durationZero, endpoint));
        } finally {
            server.stop(0);
        }
    }
}
