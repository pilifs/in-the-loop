import java.net.URI;
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.boot.actuate.web.exchanges.HttpExchange;
import org.springframework.boot.actuate.web.exchanges.InMemoryHttpExchangeRepository;

public class PublicCaller {
    private static HttpExchange exchange(String method) {
        var request = new HttpExchange.Request(URI.create("https://example.test/"), "127.0.0.1", method, Map.of());
        var response = new HttpExchange.Response(200, Map.of());
        return new HttpExchange(Instant.EPOCH, request, response, null, null, null);
    }

    private static String methods(List<HttpExchange> entries) {
        return entries.stream().map(row -> row.getRequest().getMethod()).toList().toString();
    }

    public static String observe(String[] args) {
        var repository = new InMemoryHttpExchangeRepository();
        repository.setCapacity(2);
        var a = exchange("GET");
        var b = exchange("POST");
        var c = exchange("DELETE");
        boolean swapped = args[0].equals("BA");
        repository.add(swapped ? b : a);
        repository.add(swapped ? a : b);
        boolean retain = args[0].equals("snapshot");
        List<HttpExchange> earlier = retain ? repository.findAll() : List.of();
        String before = retain ? methods(earlier) : "";
        if (!args[0].equals("default")) repository.setReverse(false);
        String first = methods(repository.findAll());
        repository.add(c);
        String second = methods(repository.findAll());
        if (!retain) return first + " / " + second;

        repository.setReverse(true);
        String once = methods(repository.findAll());
        repository.setReverse(true);
        String twice = methods(repository.findAll());
        return "before=" + before + " / switched=" + first + " / added=" + second
                + " / reversed=" + once + " / repeated=" + twice + " / retained=" + methods(earlier);
    }
}
