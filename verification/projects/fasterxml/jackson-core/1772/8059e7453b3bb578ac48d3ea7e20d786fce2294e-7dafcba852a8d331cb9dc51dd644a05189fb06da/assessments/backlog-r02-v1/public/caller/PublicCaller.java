import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import tools.jackson.core.util.ByteArrayBuilder;

public final class PublicCaller {
    public static String observe(String[] args) {
        String history = args[0];
        byte[] source = switch (history) {
            case "reversed-negative-length" -> new byte[] {'c', 'b'};
            case "second-marker" -> new byte[] {17, 34};
            default -> new byte[] {'b', 'c'};
        };
        ByteArrayBuilder builder = new ByteArrayBuilder(2);
        String exit;
        try {
            switch (history) {
                case "negative-length", "reversed-negative-length", "append-after-negative-length" ->
                    builder.write(source, 0, -1);
                case "second-byte", "second-marker" -> builder.write(source, 1, 1);
                case "whole-array" -> builder.write(source);
                default -> throw new IllegalArgumentException(history);
            }
            exit = "ok";
        } catch (IndexOutOfBoundsException rejected) {
            exit = "bounds";
        }
        if (history.equals("append-after-negative-length")) {
            builder.write(source, 1, 1);
        }
        int size = builder.size();
        byte[] content = builder.toByteArray();
        String bytes = history.equals("second-marker")
                ? HexFormat.of().formatHex(content)
                : new String(content, StandardCharsets.ISO_8859_1);
        return exit + "/" + size + "/" + bytes;
    }
}
