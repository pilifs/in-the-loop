import java.util.ArrayList;
import io.micrometer.common.KeyValues;
import org.springframework.http.server.observation.DefaultServerRequestObservationConvention;

public class PublicCaller {
    private static String tags(KeyValues values) {
        var pairs = new ArrayList<String>();
        for (var tag : values) pairs.add(tag.getKey() + "=" + tag.getValue());
        return pairs.toString();
    }

    public static String observe(String[] args) {
        var f = new ServletFixture();
        f.context.setPathPattern("/orders/{id}");
        var convention = new DefaultServerRequestObservationConvention();
        f.response.setStatus(switch (args[0]) {
            case "1", "4" -> 503;
            case "2" -> 599;
            case "3" -> 200;
            default -> throw new IllegalArgumentException();
        });
        var prior = convention.getLowCardinalityKeyValues(f.context);
        String before = tags(prior);
        if (!args[0].equals("4")) return before;

        f.request.setMethod("SPRING");
        f.response.setStatus(302);
        String next = tags(convention.getLowCardinalityKeyValues(f.context));
        return before + " / " + next + " / retained=" + tags(prior);
    }
}
