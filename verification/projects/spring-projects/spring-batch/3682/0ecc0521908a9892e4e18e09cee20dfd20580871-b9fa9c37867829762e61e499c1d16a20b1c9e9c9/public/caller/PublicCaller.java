import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.json.JacksonJsonObjectReader;
import org.springframework.batch.item.json.JsonItemReader;
import org.springframework.core.io.ByteArrayResource;

public class PublicCaller {
    private static JsonItemReader<Map> reader(ByteArrayResource data) {
        return new JsonItemReader<>(data, new JacksonJsonObjectReader<>(Map.class));
    }

    private static String checkpoint(ExecutionContext context, String name) {
        return context.containsKey(name) ? Integer.toString(context.getInt(name)) : "absent";
    }

    private static String state(ExecutionContext context) {
        return "size=" + context.size() + ", JsonItemReader.read.count="
                + checkpoint(context, "JsonItemReader.read.count") + ", importA.read.count="
                + checkpoint(context, "importA.read.count");
    }

    private static Object id(Map item) {
        return item == null ? "EOF" : item.get("id");
    }

    public static String observe(String[] args) throws Exception {
        String json = "reverse".equals(args[0]) ? "[{\"id\":2},{\"id\":1}]" : "[{\"id\":1},{\"id\":2}]";
        ByteArrayResource data = new ByteArrayResource(json.getBytes(StandardCharsets.UTF_8));
        ExecutionContext saved = new ExecutionContext();
        JsonItemReader<Map> first = reader(data);
        if ("named".equals(args[0])) first.setName("importA");
        StringBuilder trace = new StringBuilder();
        boolean opened = false;
        try {
            first.open(saved);
            opened = true;
            trace.append("first=").append(id(first.read()));
            first.update(saved);
        } catch (IllegalArgumentException failure) {
            trace.append(opened ? "after open=" : "open=").append(failure.getClass().getName())
                    .append("(").append(failure.getMessage()).append("), cause=").append(failure.getCause());
        } finally {
            first.close();
            trace.append(" / close=ok / ").append(state(saved));
        }
        if (opened && "restart".equals(args[0])) {
            JsonItemReader<Map> next = reader(data);
            try {
                next.open(saved);
                trace.append(" / restart=").append(id(next.read())).append(",").append(id(next.read()));
            } finally {
                next.close();
                trace.append(" / close=ok");
            }
        }
        return trace.toString();
    }
}
