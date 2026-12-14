import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Stream;
import org.springframework.core.annotation.MergedAnnotation;
import org.springframework.core.annotation.MergedAnnotationCollectors;
import org.springframework.core.annotation.MergedAnnotations;
import org.springframework.util.MultiValueMap;

public class PublicCaller {
    @Retention(RetentionPolicy.RUNTIME)
    public @interface Tag { String value(); }

    @Tag("a") public static class A {}
    @Tag("b") public static class B {}

    private static MergedAnnotation<Tag> marker(Class<?> host) {
        return MergedAnnotations.from(host).get(Tag.class);
    }

    public static String observe(String[] args) {
        boolean sameIdentity = Function.identity() == Function.identity();
        var a = marker(A.class);
        var b = marker(B.class);
        var stream = args[0].equals("2") ? Stream.of(b, a) : Stream.of(a, b);
        Collector<MergedAnnotation<Tag>, ?, MultiValueMap<String, Object>> collector = switch (args[0]) {
            case "1", "2" -> MergedAnnotationCollectors.<Tag>toMultiValueMap();
            case "3" -> MergedAnnotationCollectors.<Tag>toMultiValueMap(map -> {
                map.add("done", true);
                return map;
            });
            case "4" -> MergedAnnotationCollectors.<Tag>toMultiValueMap(Function.identity());
            default -> throw new IllegalArgumentException(args[0]);
        };
        boolean flag = collector.characteristics().contains(Collector.Characteristics.IDENTITY_FINISH);
        var result = stream.collect(collector);
        return "flag=" + flag + " values=" + result.get("value") + " done=" + result.get("done")
                + " sameIdentity=" + sameIdentity;
    }
}
