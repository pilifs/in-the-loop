import java.util.HashMap;
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.SimpleField;

public class PublicCaller {
    private static final class CountedField extends SimpleField {
        int calls;

        CountedField(String name) { super(name); }

        @Override public int hashCode() {
            calls++;
            return super.hashCode();
        }
    }

    private static String repeated(int count) {
        var field = new CountedField("a");
        var criterion = new Criteria(field);
        field.calls = 0;
        int first = criterion.hashCode();
        boolean stable = true;
        for (int i = 1; i < count; i++) stable &= first == criterion.hashCode();
        return "reads=" + count + ", fieldCalls=" + field.calls + ", stable=" + stable;
    }

    private static String compare(Criteria a, Criteria b) {
        return "equals=" + a.equals(b) + "/" + b.equals(a) + ", equalHash=" + (a.hashCode() == b.hashCode());
    }

    private static String lookup(Criteria stored, Criteria probe) {
        var cache = new HashMap<Criteria, Integer>();
        cache.put(stored, 7);
        return compare(stored, probe) + ", self=" + cache.get(stored) + ", fresh=" + cache.get(probe);
    }

    private static String chained(boolean late) {
        var child = new Criteria("b");
        if (!late) child.not();
        var key = new Criteria("a").and(child);
        if (late) child.not();
        var probe = new Criteria("a").and(new Criteria("b").not());
        return "negated=" + key.getCriteriaChain().get(1).isNegating() + ", " + lookup(key, probe);
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "reads" -> repeated(Integer.parseInt(args[1]));
            case "keys" -> {
                var a = new Criteria("a");
                yield compare(a, new Criteria("a")) + ", other=" + a.equals(new Criteria("b"));
            }
            case "not" -> {
                var cache = new HashMap<Criteria, Integer>();
                cache.put(new Criteria("a").not(), 7);
                yield "negated=" + cache.get(new Criteria("a").not()) + ", plain=" + cache.get(new Criteria("a"));
            }
            case "rename" -> {
                var field = Fields.named("a");
                var key = new Criteria(field);
                field.setName("b");
                yield "field=" + key.getField().getName() + ", " + lookup(key, new Criteria("b"));
            }
            case "late-child" -> chained(true);
            case "early-child" -> chained(false);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
