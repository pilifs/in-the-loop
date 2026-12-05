import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.http.client.JdkClientHttpRequestFactory;

public final class P01 {
    private static void respond(HttpExchange exchange) throws IOException {
        try {
            Thread.sleep(200);
            byte[] body = "ok".getBytes(StandardCharsets.US_ASCII);
            exchange.sendResponseHeaders(200, body.length);
            exchange.getResponseBody().write(body);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            exchange.close();
        }
    }

    private static String get(URI url, int variant) throws IOException {
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory();
        factory.setReadTimeout(15000);
        if (variant == 1) {
            factory.setReadTimeout(0);
        } else if (variant == 2) {
            factory.setReadTimeout(Duration.ZERO);
        }
        try (ClientHttpResponse response = factory.createRequest(url, HttpMethod.GET).execute()) {
            String body = new String(response.getBody().readAllBytes(), StandardCharsets.US_ASCII);
            return response.getStatusCode().value() + "/" + body;
        } catch (IOException | RuntimeException failure) {
            return failure.getClass().getName();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService workers = Executors.newFixedThreadPool(2);
        server.setExecutor(workers);
        server.createContext("/read", P01::respond);
        server.start();
        try {
            URI url = URI.create("http://127.0.0.1:" + server.getAddress().getPort() + "/read");
            System.out.println("positive_timeout_control=" + get(url, 0));
            System.out.println("int_zero=" + get(url, 1));
            System.out.println("duration_zero=" + get(url, 2));
        } finally {
            server.stop(0);
            workers.shutdownNow();
        }
    }
}
