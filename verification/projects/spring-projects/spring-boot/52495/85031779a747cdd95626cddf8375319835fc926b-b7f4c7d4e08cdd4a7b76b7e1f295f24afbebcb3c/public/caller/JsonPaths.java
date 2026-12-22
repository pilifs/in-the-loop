import java.util.Map;

import tools.jackson.core.JacksonException;
import tools.jackson.core.StreamReadFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * An independent reading of one JSON document, shared by the U23 and U24 callers. The strict Jackson reader that
 * fails on trailing tokens is the one of examples/626-boot-ecs-nonfinite-values; here it also refuses a repeated
 * member name and keeps a decimal number as written. Spring Boot's own JSON writer takes no part in it.
 */
final class JsonPaths {
    static final JsonMapper READER = JsonMapper.builder().enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS).enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

    private JsonPaths() {
    }

    /**
     * Every path of the document in the order written: an object as {member count}, an array as [length], a string
     * in quotes, a number as number:literal, and a JSON null as the bare word null. A path that is not listed is
     * missing. A string that carries stack frames is shown as its text before the first frame.
     */
    static String read(String json) {
        JsonNode root;
        try {
            root = READER.readTree(json);
        }
        catch (JacksonException malformed) {
            return "invalid-json";
        }
        StringBuilder out = new StringBuilder();
        walk("$", root, out);
        return out.substring(3);
    }

    private static void walk(String path, JsonNode node, StringBuilder out) {
        out.append(" / ").append(path).append('=');
        if (node.isObject()) {
            out.append('{').append(node.size()).append('}');
            for (Map.Entry<String, JsonNode> member : node.properties()) {
                walk(path + "." + Recorder.text(member.getKey()), member.getValue(), out);
            }
        }
        else if (node.isArray()) {
            out.append('[').append(node.size()).append(']');
            for (int i = 0; i < node.size(); i++) {
                walk(path + "[" + i + "]", node.get(i), out);
            }
        }
        else if (node.isString()) {
            out.append(string(node.asString()));
        }
        else if (node.isNumber()) {
            out.append("number:").append(node);
        }
        else if (node.isBoolean()) {
            out.append("boolean:").append(node.asBoolean());
        }
        else if (node.isNull()) {
            out.append("null");
        }
        else {
            out.append("other:").append(node.getNodeType());
        }
    }

    private static String string(String value) {
        int frame = value.indexOf("\n\tat ");
        if (frame < 0) {
            return '"' + Recorder.text(value) + '"';
        }
        boolean caller = value.startsWith("PublicCaller.", frame + 5);
        return "trace[before the first frame=\"" + Recorder.text(value.substring(0, frame)) + "\" first frame in the caller="
                + caller + "]";
    }
}
