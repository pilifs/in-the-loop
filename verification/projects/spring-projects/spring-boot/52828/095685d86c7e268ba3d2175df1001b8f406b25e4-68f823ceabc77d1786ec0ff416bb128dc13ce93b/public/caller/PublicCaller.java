import java.io.File;
import java.util.function.Function;

/**
 * Hands one image name to the two parsers Spring Boot ships: the buildpack platform's and Docker Compose support's.
 * Both types are called ImageReference, so both are written with their packages throughout. Nothing contacts a
 * Docker daemon or a registry: parsing is local. The buildpack module on the class path is the wiring
 * examples/647-boot-buildpack-cache-selection started from; the Compose parser is a second, independent consumer.
 */
public class PublicCaller {

    /** A parsed reference as text: what it renders to and its four fields, or the exception type. */
    private static String buildpack(String value) {
        try {
            org.springframework.boot.buildpack.platform.docker.type.ImageReference reference = org.springframework.boot.buildpack.platform.docker.type.ImageReference
                .of(value);
            return rendered(reference.toString(), reference.getDomain(), reference.getName(), reference.getTag(), reference.getDigest());
        }
        catch (RuntimeException ex) {
            return thrown(ex);
        }
    }

    private static String compose(String value) {
        try {
            org.springframework.boot.docker.compose.core.ImageReference reference = org.springframework.boot.docker.compose.core.ImageReference
                .of(value);
            return rendered(reference.toString(), reference.getDomain(), reference.getName(), reference.getTag(), reference.getDigest());
        }
        catch (RuntimeException ex) {
            return thrown(ex);
        }
    }

    private static String rendered(String text, String domain, String name, String tag, String digest) {
        return Recorder.text(text) + " (domain " + domain + ", name " + name + ", tag " + tag + ", digest " + digest + ")";
    }

    private static String thrown(RuntimeException ex) {
        return "throws " + ex.getClass().getName();
    }

    /** The text a successful parse renders to, for the other parser to read; null when the parse threw. */
    private static String rendering(String parsed) {
        return parsed.startsWith("throws ") ? null : parsed.substring(0, parsed.indexOf(" (domain "));
    }

    private static String again(String rendering, Function<String, String> other) {
        return rendering == null ? "nothing to read" : other.apply(rendering);
    }

    public static String observe(String[] args) {
        String history = args[0];
        String value = args[1];
        switch (history) {
            case "parse":
                return "buildpack: " + buildpack(value) + "; compose: " + compose(value);
            case "round trip": {
                String first = buildpack(value);
                String second = compose(value);
                return "buildpack: " + first + "; compose: " + second + "; compose reading the buildpack rendering: "
                        + again(rendering(first), PublicCaller::compose) + "; buildpack reading the compose rendering: "
                        + again(rendering(second), PublicCaller::buildpack);
            }
            case "jar file":
                try {
                    org.springframework.boot.buildpack.platform.docker.type.ImageReference reference = org.springframework.boot.buildpack.platform.docker.type.ImageReference
                        .forJarFile(new File(value));
                    return "buildpack forJarFile: "
                            + rendered(reference.toString(), reference.getDomain(), reference.getName(), reference.getTag(), reference.getDigest());
                }
                catch (RuntimeException ex) {
                    return "buildpack forJarFile: " + thrown(ex);
                }
            default:
                throw new IllegalArgumentException(history);
        }
    }

}
