import java.util.function.Consumer;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;

public class DefaultHeaders {
    public static void main(String[] args) {
        Consumer<HttpHeaders> addsOne = headers -> headers.add("Accept-Language", "fr");
        show("WebClient", () -> WebClient.builder().defaultHeader("Accept-Language", "en").defaultHeaders(addsOne));
        show("RestClient", () -> RestClient.builder().defaultHeader("Accept-Language", "en").defaultHeaders(addsOne));
    }

    static void show(String client, Runnable builds) {
        try {
            builds.run();
            System.out.println(client + ": added");
        } catch (RuntimeException e) {
            System.out.println(client + ": " + e);
        }
    }
}
