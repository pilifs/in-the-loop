import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.data.elasticsearch.annotations.ScriptedField;
import org.springframework.data.elasticsearch.core.document.Document;
import org.springframework.data.elasticsearch.core.document.SearchDocumentAdapter;

public class PublicCaller {
    public static class Script {
        @ScriptedField(name = "rating-score") private String score = "";
        @ScriptedField private String plain = "";

        public String getScore() { return score; }
        public void setScore(String score) { this.score = score; }
        public String getPlain() { return plain; }
        public void setPlain(String plain) { this.plain = plain; }
    }

    public static class Ordinary {
        private String score = "";

        public String getScore() { return score; }
        public void setScore(String score) { this.score = score; }
    }

    private static SearchDocumentAdapter document(String[] args) {
        var source = Document.create();
        if (!args[2].equals("-")) source.put("score", args[2]);
        var fields = new LinkedHashMap<String, List<Object>>();
        if (!args[0].equals("-")) fields.put("score", List.of(args[0]));
        if (!args[1].equals("-")) fields.put("rating-score", List.of(args[1]));
        fields.put("plain", List.of("ok"));
        return new SearchDocumentAdapter(source, 0.0f, new Object[0], fields,
                Map.of(), Map.of(), null, null, null, null);
    }

    private static String show(String value) {
        return value == null ? "null" : "\"" + value + "\"";
    }

    public static String observe(String[] args) throws Exception {
        var doc = document(args);
        String lookup = "contains=" + doc.containsKey("score") + ", get=" + doc.get("score");
        var ordinary = MappingFixture.converter().read(Ordinary.class, document(args));
        var script = MappingFixture.converter().read(Script.class, document(args));
        return lookup + ", ordinary=" + show(ordinary.getScore()) + ", scripted=" + show(script.getScore())
                + ", plain=" + show(script.getPlain());
    }
}
