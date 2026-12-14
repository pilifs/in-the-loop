import java.time.Duration;
import org.jspecify.annotations.Nullable;

import org.springframework.core.ResolvableType;
import org.springframework.http.MediaType;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.bind.support.WebExchangeDataBinder;

public class PublicCaller {
    public record Subscription(@Nullable Boolean newsletter) {}

    public static String observe(String[] args) {
        var binder = new WebExchangeDataBinder(null);
        binder.setTargetType(ResolvableType.forClass(Subscription.class));
        String form = switch (args[0]) {
            case "1" -> "_newsletter=visible";
            case "2" -> "_newsletter=visible&!newsletter=on";
            case "3" -> "_newsletter=visible&!newsletter=on&newsletter=off";
            case "4" -> {
                binder.setFieldMarkerPrefix("__");
                yield "_newsletter=visible";
            }
            default -> throw new IllegalArgumentException();
        };
        var request = MockServerHttpRequest.post("/")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED).body(form);
        binder.construct(MockServerWebExchange.from(request)).block(Duration.ofSeconds(5));
        var errors = binder.getBindingResult().getAllErrors();
        var target = (Subscription) binder.getTarget();
        return "errors=" + errors + " newsletter=" + (target == null ? "no-target" : target.newsletter());
    }
}
