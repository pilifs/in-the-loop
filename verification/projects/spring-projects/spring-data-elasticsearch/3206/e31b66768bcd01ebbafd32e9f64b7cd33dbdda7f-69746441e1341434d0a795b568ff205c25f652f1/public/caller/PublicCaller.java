import java.util.Map;
import org.springframework.data.elasticsearch.core.query.UpdateQuery;

public class PublicCaller {
    public static String observe(String[] args) {
        var builder = UpdateQuery.builder("doc-7");
        if (!args[0].equals("id-only")) builder.withScriptName(args[1]);
        if (args[0].equals("params")) builder.withParams(Map.of("step", 2));
        UpdateQuery update;
        try {
            update = builder.build();
        } catch (IllegalArgumentException rejected) {
            return "build threw " + rejected.getClass().getName() + ", cause=" + rejected.getCause();
        }
        String result = "[" + update.getId() + ", " + update.getScriptName() + ", "
                + update.getScript() + ", " + update.getDocument() + "]";
        if (!args[0].equals("params")) return result;
        var name = update.getScriptData().scriptName();
        var params = update.getParams();
        var step = params.get("step");
        return result + ", nested=" + name + ", size=" + params.size()
                + ", step=" + step + ", integer=" + (step instanceof Integer);
    }
}
