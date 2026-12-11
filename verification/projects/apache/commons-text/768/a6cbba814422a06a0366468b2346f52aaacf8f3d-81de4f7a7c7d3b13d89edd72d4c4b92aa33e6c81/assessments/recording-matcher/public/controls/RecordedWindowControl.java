import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.apache.commons.lang3.CharSequenceUtils;
import org.apache.commons.text.matcher.StringMatcher;

public final class RecordedWindowControl {
    private static String origin(Class<?> type) throws Exception {
        Path archive = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(archive)));
    }

    private static String classDigest(Class<?> type) throws Exception {
        String member = "/" + type.getName().replace('.', '/') + ".class";
        try (java.io.InputStream stream = type.getResourceAsStream(member)) {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(stream.readAllBytes()));
        }
    }

    public static void main(String[] args) throws Exception {
        for (String arg : args) {
            int selector = Integer.parseInt(arg);
            boolean predicate = PublicCaller.recordedWindow(selector);
            String sequence = PublicCaller.observe(new String[] {"recorded-window"});
            String array = PublicCaller.observe(new String[] {"array-c"});
            String arrayMiss = PublicCaller.observe(new String[] {"array-d"});
            System.out.printf("{\"input\":%d,\"predicate\":%b,\"sequence\":\"%s\",\"array\":\"%s\","
                    + "\"arrayMiss\":\"%s\",\"matcherClass\":\"%s\",\"langClass\":\"%s\","
                    + "\"origins\":{\"PublicCaller\":\"%s\","
                    + "\"org.apache.commons.text.matcher.StringMatcher\":\"%s\","
                    + "\"org.apache.commons.lang3.CharSequenceUtils\":\"%s\"}}%n",
                    selector, predicate, sequence, array, arrayMiss, classDigest(StringMatcher.class),
                    classDigest(CharSequenceUtils.class), origin(PublicCaller.class),
                    origin(StringMatcher.class), origin(CharSequenceUtils.class));
        }
    }
}
