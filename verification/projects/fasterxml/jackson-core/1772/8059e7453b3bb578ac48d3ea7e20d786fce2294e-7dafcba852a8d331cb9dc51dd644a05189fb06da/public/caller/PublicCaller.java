import java.nio.charset.StandardCharsets;
import tools.jackson.core.util.ByteArrayBuilder;

public final class PublicCaller {
    public static String observe(String[] args) {
        String history = args[0];
        byte[] source = (history.equals("reversed-overlong") ? "cb" : "bc")
                .getBytes(StandardCharsets.US_ASCII);
        ByteArrayBuilder builder = new ByteArrayBuilder(2);
        builder.write('A');
        String outcome;
        try {
            switch (history) {
                case "overlong":
                case "reversed-overlong":
                case "append-after-rejection":
                    builder.write(source, 0, 3);
                    break;
                case "last-source-byte":
                    builder.write(source, 1, 1);
                    break;
                case "whole-array":
                    builder.write(source);
                    break;
                case "negative-length":
                    builder.write(source, 0, -1);
                    break;
                case "empty-beyond-end":
                    builder.write(source, 3, 0);
                    break;
                case "empty-at-end":
                    builder.write(source, 2, 0);
                    break;
                default:
                    throw new IllegalArgumentException(history);
            }
            outcome = "ok";
        } catch (IndexOutOfBoundsException rejected) {
            outcome = "bounds";
        }
        if (history.equals("append-after-rejection")) {
            builder.write('Z');
        }
        int size = builder.size();
        byte[] content = builder.toByteArray();
        // Latin-1 preserves every byte one-to-one, including an unexpected high byte.
        return outcome + "/" + size + "/" + new String(content, StandardCharsets.ISO_8859_1);
    }
}
