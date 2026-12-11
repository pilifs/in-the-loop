import java.util.Collections;
import org.json.JSONObject;
import org.json.JSONPointer;

public final class PublicCaller {
    private static JSONObject document() {
        return new JSONObject().put("~1", "literal").put("/", "slash")
                .put("/0", "slash-zero").put("stable", "ordinary")
                .put("a+b", "plus").put("a b", "space");
    }

    public static boolean selectsLiteral(int history) {
        JSONObject doc = document();
        return history == 0 && doc.getString("~1").equals(doc.query("/~01"));
    }

    private static String leaf(JSONObject doc, Object value, String... keys) {
        for (String key : keys) {
            if (doc.getString(key).equals(value)) {
                return (String) value;
            }
        }
        throw new AssertionError("Query did not return a registered member value");
    }

    public static String observe(String[] args) {
        JSONObject doc = document();
        switch (args[0]) {
        case "intent":
            return leaf(doc, doc.query("/~01"), "~1", "/");
        case "reverse":
            return leaf(doc, doc.query("/~10"), "/0");
        case "ordinary":
            if (doc.query("") != doc) {
                throw new AssertionError("Empty pointer did not return the root");
            }
            return leaf(doc, doc.query("/stable"), "stable");
        case "representations":
            String fragment = leaf(doc, doc.query("#/~01"), "~1", "/");
            String builder = leaf(doc, JSONPointer.builder().append("~1").build().queryFrom(doc), "~1", "/");
            String list = leaf(doc, new JSONPointer(Collections.singletonList("~1")).queryFrom(doc), "~1", "/");
            return fragment + " / " + builder + " / " + list;
        case "fragment-roundtrip":
            String emitted = JSONPointer.builder().append("~1").build().toURIFragment();
            return emitted + " \u2192 " + leaf(doc, doc.query(emitted), "~1", "/");
        case "fragment-plus":
            return leaf(doc, doc.query("#/a+b"), "a+b", "a b");
        default:
            throw new IllegalArgumentException(args[0]);
        }
    }

    public static void main(String[] args) {
        System.out.println(selectsLiteral(Integer.parseInt(args[0])));
    }
}
