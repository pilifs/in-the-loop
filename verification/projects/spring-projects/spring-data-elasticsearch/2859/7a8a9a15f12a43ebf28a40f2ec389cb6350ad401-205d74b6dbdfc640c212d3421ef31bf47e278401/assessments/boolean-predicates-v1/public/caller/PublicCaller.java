import java.util.HashMap;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.query.SimpleField;

public class PublicCaller {
    private static SimpleField key(String path) {
        SimpleField field = Fields.named("name");
        field.setFieldType(FieldType.Keyword);
        field.setPath(path);
        return field;
    }

    public static String observe(String[] args) {
        var a = key("authors");
        var b = key(args[1]);
        if (args[0].equals("self")) {
            return a.equals(a) + "/" + a.equals(null) + ", " + b.equals(b) + "/" + b.equals(null);
        }
        boolean ab = a.equals(b);
        boolean ba = b.equals(a);
        int first = a.hashCode();
        int second = b.hashCode();
        // Identity hashes and unequal-key collisions are unconstrained.
        String relation = "equals=" + ab + "/" + ba + ", equalHashIfEqual="
                + (ab || ba ? Boolean.toString(first == second) : "n/a");
        return switch (args[0]) {
            case "compare" -> relation;
            case "map" -> {
                var cache = new HashMap<SimpleField, Integer>();
                cache.put(a, 7);
                Integer value = cache.get(b);
                cache.put(b, 9);
                yield relation + ", get=" + value + ", size=" + cache.size() + ", first=" + cache.get(a);
            }
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
