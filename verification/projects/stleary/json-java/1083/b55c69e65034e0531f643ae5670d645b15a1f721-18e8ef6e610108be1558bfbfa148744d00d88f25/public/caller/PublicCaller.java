import java.net.URI;
import org.json.JSONObject;
import org.json.JSONPointer;

/** Compare fragment spelling and member selection on literal keys with distinct leaves. */
public final class PublicCaller {
    private static JSONObject members() {
        return new JSONObject()
            .put("~1", new JSONObject().put("~0", "forward"))
            .put("/", new JSONObject().put("~", "forward alias"))
            .put("~0", new JSONObject().put("~1", "reverse"))
            .put("~", new JSONObject().put("/", "reverse alias"))
            .put("stable", new JSONObject().put("id", "control"))
            .put("a+b", "plus").put("a b", "space");
    }

    private static String fragment(String outer, String inner) {
        return JSONPointer.builder().append(outer).append(inner).build().toURIFragment();
    }

    private static String leaf(JSONObject doc, String pointer) {
        Object selected = doc.query(pointer);
        if (!(selected instanceof String)) {
            throw new AssertionError("Expected a String leaf");
        }
        return (String) selected;
    }

    private static String readback(JSONObject doc, String fragment) {
        return fragment + " \u2192 " + leaf(doc, fragment);
    }

    private static void requireEqual(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError("Direct member control expected " + expected + ", got " + actual);
        }
    }

    private static void controls(JSONObject doc) {
        if (doc.query("") != doc) {
            throw new AssertionError("Empty pointer must return this object");
        }
        requireEqual("control", doc.getJSONObject("stable").getString("id"));
        requireEqual(doc.getJSONObject("stable").getString("id"), leaf(doc, "/stable/id"));
        requireEqual("forward", doc.getJSONObject("~1").getString("~0"));
        requireEqual("forward alias", doc.getJSONObject("/").getString("~"));
        requireEqual("reverse", doc.getJSONObject("~0").getString("~1"));
        requireEqual("reverse alias", doc.getJSONObject("~").getString("/"));
        requireEqual("space", doc.getString("a b"));
        requireEqual("plus", doc.getString("a+b"));
    }

    public static String observe(String[] args) {
        JSONObject doc = members();
        controls(doc);
        switch (args[0]) {
            case "intent":
                return readback(doc, fragment("~1", "~0"));
            case "reverse":
                return readback(doc, fragment("~0", "~1"));
            case "ordinary":
                return readback(doc, fragment("stable", "id"));
            case "slash":
                JSONObject separate = new JSONObject().put("/", "slash")
                    .put("", new JSONObject().put("", "split"));
                requireEqual("slash", separate.getString("/"));
                requireEqual("split", separate.getJSONObject("").getString(""));
                return readback(separate, JSONPointer.builder().append("/").build().toURIFragment());
            case "space":
                String emitted = JSONPointer.builder().append("a b").build().toURIFragment();
                return emitted + " \u2192 " + leaf(doc, URI.create(emitted).getFragment());
            case "plus":
                return leaf(doc, "#/a+b");
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    public static boolean roundTripsForward(int history) {
        if (history != 0) {
            throw new IllegalArgumentException();
        }
        JSONObject doc = members();
        String emitted = fragment("~1", "~0");
        String selected = leaf(doc, emitted);
        return doc.getJSONObject("~1").getString("~0").equals(selected)
            && "#/%7E01/%7E00".equals(emitted);
    }

    public static void main(String[] args) {
        System.out.println(roundTripsForward(Integer.parseInt(args[0])));
    }
}
