import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.util.Map;

import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;

import static org.springframework.boot.context.properties.bind.Bindable.BindRestriction.NO_DIRECT_PROPERTY;

public class PublicCaller {
    @Retention(RetentionPolicy.RUNTIME)
    @interface Marker {}

    @Marker
    static class Annotated {}

    private static final Marker MARKER = Annotated.class.getAnnotation(Marker.class);

    private static String state(Bindable<String> value) {
        return "restricted=" + value.hasBindRestriction(NO_DIRECT_PROPERTY)
                + " marker=" + MARKER.equals(value.getAnnotation(Marker.class));
    }

    private static String bind(Bindable<String> value) {
        var source = new MapConfigurationPropertySource(Map.of("x", "blue"));
        var result = new Binder(source).bind("x", value);
        return result.isBound() ? "bound=" + result.get() : "unbound";
    }

    public static String observe(String[] args) {
        var start = Bindable.of(String.class);
        return switch (args[0]) {
            case "RA", "bind" -> {
                var restricted = start.withBindRestrictions(NO_DIRECT_PROPERTY);
                var updated = restricted.withAnnotations(MARKER);
                String history = "RA " + state(updated) + " / R " + state(restricted);
                if (args[0].equals("bind")) {
                    var annotated = start.withAnnotations(MARKER);
                    history += " / RA " + bind(updated) + " / A " + bind(annotated);
                }
                yield history + " / start " + state(start);
            }
            case "AR" -> {
                var annotated = start.withAnnotations(MARKER);
                var updated = annotated.withBindRestrictions(NO_DIRECT_PROPERTY);
                yield "AR " + state(updated) + " / A " + state(annotated) + " / start " + state(start);
            }
            case "A" -> {
                var annotated = start.withAnnotations(MARKER);
                yield "A " + state(annotated) + " / start " + state(start);
            }
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
