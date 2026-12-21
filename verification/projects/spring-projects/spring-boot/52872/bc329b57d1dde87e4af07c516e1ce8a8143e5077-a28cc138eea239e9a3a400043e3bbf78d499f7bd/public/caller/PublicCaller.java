import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

import org.springframework.context.support.ResourceBundleMessageSource;

public class PublicCaller {
    static final String LIST = "test/my messages, test/other";

    /** One new context over one new resource root and class loader. files holds name and content in turn. */
    static String context(String[] files, String basename, String... codes) throws Exception {
        Locale.setDefault(Locale.GERMANY);
        Path root = Recorder.root("resources");
        StringBuilder out = new StringBuilder("defaultLocale=" + Locale.getDefault() + " / files: ");
        for (int i = 0; i < files.length; i += 2) {
            out.append(i == 0 ? "" : "; ").append(Recorder.put(root, files[i], files[i + 1], StandardCharsets.ISO_8859_1));
        }
        try (URLClassLoader loader = Recorder.loader(root, PublicCaller.class.getClassLoader())) {
            MessageContexts.runner(loader, "spring.messages.basename=" + basename).run((context) -> {
                out.append(" / basename=").append(Recorder.text(basename)).append(" / ").append(MessageContexts.installed(context));
                for (String code : codes) {
                    out.append(" / ").append(MessageContexts.lookup(context, code, "missing", Locale.UK));
                }
            });
        }
        return out.toString();
    }

    /**
     * Every ASCII character that Character.isWhitespace accepts, a line break excepted, once and twice inside the name.
     * Each of them gets a resource root, a class loader and a context of its own.
     */
    static String everyAsciiWhitespace() throws Exception {
        Locale.setDefault(Locale.GERMANY);
        List<String> separators = new ArrayList<>();
        StringBuilder characters = new StringBuilder();
        for (char c = 0; c < 128; c++) {
            if (Character.isWhitespace(c) && c != '\n' && c != '\r') {
                characters.append(characters.isEmpty() ? "" : " ").append(String.format("U+%04X", (int) c));
                separators.add(String.valueOf(c));
                separators.add(String.valueOf(c) + c);
            }
        }
        int activated = 0;
        int bar = 0;
        int missing = 0;
        int other = 0;
        String firstNotRead = "none";
        for (int i = 0; i < separators.size(); i++) {
            String name = "test/my" + separators.get(i) + "messages";
            Path root = Recorder.root("resources-" + i);
            Recorder.put(root, name + ".properties", "foo=bar\n", StandardCharsets.ISO_8859_1);
            boolean[] bundleSource = new boolean[1];
            String[] value = new String[1];
            try (URLClassLoader loader = Recorder.loader(root, PublicCaller.class.getClassLoader())) {
                MessageContexts.runner(loader, "spring.messages.basename=" + name + ", test/other").run((context) -> {
                    bundleSource[0] = context.getBean("messageSource") instanceof ResourceBundleMessageSource;
                    value[0] = context.getMessage("foo", null, "missing", Locale.UK);
                });
            }
            activated += bundleSource[0] ? 1 : 0;
            if ("bar".equals(value[0])) {
                bar++;
            } else {
                if ("missing".equals(value[0])) {
                    missing++;
                } else {
                    other++;
                }
                if (firstNotRead.equals("none")) {
                    firstNotRead = Recorder.codePoints(separators.get(i));
                }
            }
        }
        return "defaultLocale=" + Locale.getDefault() + " / characters=" + characters + " separators=" + separators.size()
                + " / activated=" + activated + " bar=" + bar + " missing=" + missing + " other=" + other
                + " / firstNotRead=" + firstNotRead;
    }

    public static String observe(String[] args) throws Exception {
        String spaced = "test/my messages.properties";
        return switch (args[0]) {
            case "spaced-first" -> context(new String[] { spaced, "foo=bar\n" }, LIST, "foo");
            case "spaced-last" -> context(new String[] { spaced, "foo=bar\n" }, "test/other, test/my messages", "foo");
            case "plain" -> context(new String[] { "test/plain.properties", "foo=bar\n" }, "test/plain", "foo");
            case "both-bundles" -> context(new String[] { spaced, "foo=bar\n", "test/other.properties", "foo=other\nextra=second\n" },
                    LIST, "foo", "extra");
            case "alias-only" -> context(new String[] { "test/mymessages.properties", "foo=alias\n" }, LIST, "foo");
            case "ascii-whitespace" -> everyAsciiWhitespace();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
