import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.data.elasticsearch.annotations.ScriptedField;
import org.springframework.data.elasticsearch.core.document.Document;
import org.springframework.data.elasticsearch.core.document.SearchDocumentAdapter;

public class PublicCaller {
    public static class Bean {
        @ScriptedField(name = "rating-score") private String score = "";
        @ScriptedField private String plain = "";

        public String getScore() { return score; }
        public void setScore(String score) { this.score = score; }
        public String getPlain() { return plain; }
        public void setPlain(String plain) { this.plain = plain; }
    }

    private static String show(String value) {
        return value == null ? "null" : "\"" + value + "\"";
    }

    public static String observe(String[] args) throws Exception {
        var converter = MappingFixture.converter();
        var fields = new LinkedHashMap<String, List<Object>>();
        if (!args[0].equals("absent")) fields.put("rating-score", List.of(args[0]));
        fields.put("plain", List.of("ok"));
        if (args.length == 2) fields.put("score", List.of(args[1]));
        var document = new SearchDocumentAdapter(Document.create(), 0.0f, new Object[0],
                fields, Map.of(), Map.of(), null, null, null, null);
        var bean = converter.read(Bean.class, document);
        return "[" + show(bean.getScore()) + ", " + show(bean.getPlain()) + "]";
    }
}
