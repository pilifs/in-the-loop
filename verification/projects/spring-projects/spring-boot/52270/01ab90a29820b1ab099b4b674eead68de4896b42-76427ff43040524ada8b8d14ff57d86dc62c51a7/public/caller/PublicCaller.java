import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Objects;
import java.util.Properties;

import org.springframework.boot.env.PropertiesPropertySourceLoader;
import org.springframework.core.env.PropertySource;
import org.springframework.core.io.ByteArrayResource;

public class PublicCaller {
    static final String BACKSLASH = String.valueOf((char) 92);

    static String value(Object value) {
        return (value == null || value instanceof String) ? Recorder.string((String) value) : value.getClass().getName();
    }

    /** The first source that holds the key answers, as an environment would read them. */
    static Object first(List<PropertySource<?>> sources, String key) {
        for (PropertySource<?> source : sources) {
            Object value = source.getProperty(key);
            if (value != null) {
                return value;
            }
        }
        return null;
    }

    /** LF-separated lines through the public loader, beside the JDK's own reading of the same bytes. */
    static String document(String[] lines, String... keys) throws IOException {
        byte[] bytes = String.join("\n", lines).getBytes(StandardCharsets.ISO_8859_1);
        Properties jdk = new Properties();
        jdk.load(new ByteArrayInputStream(bytes));
        StringBuilder reference = new StringBuilder("jdk:");
        for (String key : keys) {
            reference.append(" ").append(key).append("=").append(Recorder.string(jdk.getProperty(key)));
        }
        StringBuilder out = new StringBuilder("bytes" + Recorder.bytes(bytes));
        PropertiesPropertySourceLoader loader = new PropertiesPropertySourceLoader();
        List<PropertySource<?>> sources;
        try {
            sources = loader.load("case", new ByteArrayResource(bytes));
        } catch (RuntimeException ex) {
            byte[] plain = "#\nprobe=ok".getBytes(StandardCharsets.ISO_8859_1);
            return out + " / load " + Recorder.thrown(ex) + " message=" + Recorder.text(String.valueOf(ex.getMessage())) + " / "
                    + reference + " / afterwards, the same loader on a plain comment: probe="
                    + value(first(loader.load("after", new ByteArrayResource(plain)), "probe"));
        }
        out.append(" / sources=").append(sources.size());
        boolean equal = true;
        for (int i = 0; i < sources.size(); i++) {
            out.append(" / source[").append(i).append("](").append(sources.get(i).getName()).append("):");
            for (String key : keys) {
                out.append(" ").append(key).append("=").append(value(sources.get(i).getProperty(key)));
            }
        }
        for (String key : keys) {
            equal &= Objects.equals(first(sources, key), jdk.getProperty(key));
        }
        return out + " / " + reference + " / equalsJdk=" + equal;
    }

    /**
     * a=a, a comment line and b=b, for either comment prefix, every comment body of up to four characters over a backslash,
     * a hyphen and x, and each of the three line terminators.
     */
    static String family() throws IOException {
        char[] alphabet = { (char) 92, '-', 'x' };
        String[] terminators = { "\n", "\r\n", "\r" };
        int documents = 0;
        int one = 0;
        int two = 0;
        int otherCount = 0;
        int equalsJdk = 0;
        int bLost = 0;
        int otherDifference = 0;
        int threw = 0;
        int jdkBoth = 0;
        String firstLost = "none";
        for (char prefix : new char[] { '#', '!' }) {
            for (int length = 0; length <= 4; length++) {
                int count = (int) Math.pow(alphabet.length, length);
                char[] units = new char[length];
                for (int n = 0; n < count; n++) {
                    int rest = n;
                    for (int i = length - 1; i >= 0; i--) {
                        units[i] = alphabet[rest % alphabet.length];
                        rest /= alphabet.length;
                    }
                    String comment = prefix + new String(units);
                    for (String terminator : terminators) {
                        byte[] bytes = ("a=a" + terminator + comment + terminator + "b=b").getBytes(StandardCharsets.ISO_8859_1);
                        documents++;
                        Properties jdk = new Properties();
                        jdk.load(new ByteArrayInputStream(bytes));
                        jdkBoth += ("a".equals(jdk.getProperty("a")) && "b".equals(jdk.getProperty("b")) && jdk.size() == 2) ? 1 : 0;
                        List<PropertySource<?>> sources;
                        try {
                            sources = new PropertiesPropertySourceLoader().load("case", new ByteArrayResource(bytes));
                        } catch (RuntimeException ex) {
                            threw++;
                            continue;
                        }
                        if (sources.size() == 1) {
                            one++;
                        } else if (sources.size() == 2) {
                            two++;
                        } else {
                            otherCount++;
                        }
                        Object a = first(sources, "a");
                        Object b = first(sources, "b");
                        if (Objects.equals(a, jdk.getProperty("a")) && Objects.equals(b, jdk.getProperty("b"))) {
                            equalsJdk++;
                        } else if ("a".equals(a) && b == null) {
                            bLost++;
                            if (firstLost.equals("none")) {
                                firstLost = Recorder.string(comment) + " before " + Recorder.string(terminator);
                            }
                        } else {
                            otherDifference++;
                        }
                    }
                }
            }
        }
        return "documents=" + documents + " jdkReadsBoth=" + jdkBoth + " / sources: one=" + one + " two=" + two + " other="
                + otherCount + " / equalsJdk=" + equalsJdk + " bLost=" + bLost + " otherDifference=" + otherDifference + " threw="
                + threw + " / firstLost=" + firstLost;
    }

    public static String observe(String[] args) throws IOException {
        return switch (args[0]) {
            case "comment-backslash" -> document(new String[] { "#" + BACKSLASH, "key=value", "keep=ok" }, "key", "keep");
            case "reversed" -> document(new String[] { "#" + BACKSLASH, "keep=ok", "key=value" }, "key", "keep");
            case "plain-comment" -> document(new String[] { "#", "key=value", "keep=ok" }, "key", "keep");
            case "separator-like" -> document(new String[] { "a=a", "#---" + BACKSLASH, "b=b" }, "a", "b");
            case "escaped-marker" -> document(new String[] { "a=a", "#" + BACKSLASH + "---", "b=b" }, "a", "b");
            case "unicode-like" -> document(new String[] { "#" + BACKSLASH + "users", "key=value", "keep=ok" }, "key", "keep");
            case "family" -> family();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
