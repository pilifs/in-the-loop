import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;

import org.springframework.batch.infrastructure.item.ExecutionContext;
import org.springframework.batch.infrastructure.item.json.GsonJsonObjectReader;
import org.springframework.batch.infrastructure.item.json.JacksonJsonObjectReader;
import org.springframework.batch.infrastructure.item.json.JsonItemReader;
import org.springframework.batch.infrastructure.item.json.JsonObjectReader;
import org.springframework.core.io.AbstractResource;

public class PublicCaller {
    private static final class Input extends AbstractResource {
        final IOException failure = new IOException("unavailable");
        final boolean fail;
        int attempts;
        boolean closed;

        Input(boolean fail) { this.fail = fail; }
        public String getDescription() { return "array"; }
        public boolean exists() { return true; }
        public boolean isReadable() { return true; }

        public InputStream getInputStream() throws IOException {
            attempts++;
            if (fail) throw failure;
            return new ByteArrayInputStream(new byte[]{'[', ']'}) {
                public void close() throws IOException {
                    closed = true;
                    super.close();
                }
            };
        }
    }

    private interface Action { void run() throws Exception; }

    private static String outcome(Action action, IOException original) {
        try {
            action.run();
            return "ok";
        } catch (Exception failure) {
            StringBuilder chain = new StringBuilder();
            for (Throwable t = failure; t != null; t = t.getCause()) {
                if (chain.length() != 0) chain.append(">");
                chain.append(t.getClass().getName());
                if (t == original) chain.append("=e");
            }
            return chain.toString();
        }
    }

    private static String run(boolean gson, String test) throws Exception {
        JsonObjectReader<Map> provider = gson ? new GsonJsonObjectReader<>(Map.class)
                : new JacksonJsonObjectReader<>(Map.class);
        Input input = new Input(!test.equals("empty"));
        String open;
        String read = "";
        String close;
        if (test.equals("wrapper")) {
            JsonItemReader<Map> reader = new JsonItemReader<>(input, provider);
            open = outcome(() -> reader.open(new ExecutionContext()), input.failure);
            close = outcome(reader::close, input.failure);
        } else {
            open = outcome(() -> provider.open(input), input.failure);
            if (!input.fail && open.equals("ok")) read = ", read=" + provider.read();
            close = outcome(provider::close, input.failure);
        }
        return (gson ? "Gson" : "Jackson") + "(open=" + open + read + ", close=" + close
                + ", attempts=" + input.attempts + ", closed=" + input.closed + ")";
    }

    public static String observe(String[] args) throws Exception {
        if (args[0].equals("gson")) return run(true, args[0]);
        if (args[0].equals("jackson")) return run(false, args[0]);
        return run(true, args[0]) + " / " + run(false, args[0]);
    }
}
