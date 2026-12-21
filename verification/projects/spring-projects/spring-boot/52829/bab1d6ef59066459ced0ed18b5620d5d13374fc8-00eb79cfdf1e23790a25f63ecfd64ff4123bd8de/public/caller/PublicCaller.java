import java.io.ByteArrayInputStream;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Properties;

import org.springframework.boot.autoconfigure.context.MessageSourceProperties;
import org.springframework.boot.autoconfigure.context.ResourceBasedMessageSourceConfigurer;
import org.springframework.context.support.ResourceBundleMessageSource;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.Resource;

public class PublicCaller {
    /** Tried in this order: the first one a charset carries unchanged is the value written for it. */
    static final int[] PROBES = { 0x00E9, 0x20AC, 0x0436, 0x3042, 0x4E2D, 0x05D0, 0x0E01, 0xAC00, 0x0041 };

    /** No basenames, so that nothing but the common messages can answer. */
    static MessageSourceProperties properties(Charset encoding, List<Resource> common) {
        MessageSourceProperties properties = new MessageSourceProperties();
        properties.setBasename(List.of());
        properties.setEncoding(encoding);
        properties.setCommonMessages(common);
        return properties;
    }

    static String read(ResourceBundleMessageSource source, Locale locale) {
        String value = source.getMessage("k", null, "missing", locale);
        return "k[" + locale + "]=" + Recorder.string(value) + " codePoints=" + Recorder.codePoints(value);
    }

    /** Common message files in the given order, each holding k with one character of its own. */
    static String ordered(Charset encoding, String order) {
        StringBuilder out = new StringBuilder("encoding=" + encoding.name());
        List<Resource> common = new ArrayList<>();
        for (String name : order.split(",")) {
            byte[] data = ("k=" + (name.equals("A") ? "\u00e9" : "\u00f6")).getBytes(encoding);
            out.append(" / ").append(name).append(Recorder.bytes(data));
            common.add(new ByteArrayResource(data));
        }
        ResourceBundleMessageSource source = new ResourceBundleMessageSource();
        new ResourceBasedMessageSourceConfigurer(properties(encoding, common)).configure(source);
        return out + " / order=[" + order.replace(",", ", ") + "] / " + read(source, Locale.UK);
    }

    /** One resource written and configured in the same charset, read for each locale in turn. */
    static String single(Charset encoding, String character, Locale... locales) {
        byte[] data = ("k=" + character).getBytes(encoding);
        StringBuilder out = new StringBuilder("encoding=" + encoding.name() + " / resource" + Recorder.bytes(data));
        ResourceBundleMessageSource source = new ResourceBundleMessageSource();
        new ResourceBasedMessageSourceConfigurer(properties(encoding, List.of(new ByteArrayResource(data)))).configure(source);
        for (Locale locale : locales) {
            out.append(" / ").append(read(source, locale));
        }
        return out.toString();
    }

    /** Configure, read, take the common messages away and configure the same source again. */
    static String reconfigured(boolean withNull) {
        byte[] data = "k=old".getBytes(StandardCharsets.US_ASCII);
        MessageSourceProperties properties = properties(StandardCharsets.UTF_8, List.of(new ByteArrayResource(data)));
        ResourceBasedMessageSourceConfigurer configurer = new ResourceBasedMessageSourceConfigurer(properties);
        ResourceBundleMessageSource source = new ResourceBundleMessageSource();
        configurer.configure(source);
        String first = read(source, Locale.UK);
        properties.setCommonMessages(withNull ? null : List.of());
        configurer.configure(source);
        return "encoding=UTF-8 / resource" + Recorder.bytes(data) + " / first: " + first + " / commonMessages="
                + (withNull ? "null" : "empty list") + ", same source configured again / second: " + read(source, Locale.UK);
    }

    /**
     * Every charset of this JDK that carries k, the delimiter and one probe character unchanged through its own encoder and
     * decoder. Two references come from the JDK alone: the probe itself, and what Properties.load reads from the same bytes
     * as ISO-8859-1.
     */
    static String everyCharset() {
        int all = 0;
        int cannotEncode = 0;
        int noProbe = 0;
        int swept = 0;
        int asSelected = 0;
        int asLatin1 = 0;
        int neither = 0;
        String firstNotSelected = "none";
        for (Charset charset : Charset.availableCharsets().values()) {
            all++;
            if (!charset.canEncode()) {
                cannotEncode++;
                continue;
            }
            String probe = null;
            for (int point : PROBES) {
                String candidate = new String(Character.toChars(point));
                String line = "k=" + candidate;
                if (new String(line.getBytes(charset), charset).equals(line)) {
                    probe = candidate;
                    break;
                }
            }
            if (probe == null) {
                noProbe++;
                continue;
            }
            swept++;
            byte[] data = ("k=" + probe).getBytes(charset);
            String latin1;
            try {
                Properties reference = new Properties();
                reference.load(new ByteArrayInputStream(data));
                latin1 = reference.getProperty("k", "missing");
            } catch (RuntimeException | java.io.IOException ex) {
                latin1 = "threw " + ex.getClass().getName();
            }
            String got;
            try {
                ResourceBundleMessageSource source = new ResourceBundleMessageSource();
                new ResourceBasedMessageSourceConfigurer(properties(charset, List.of(new ByteArrayResource(data)))).configure(source);
                got = source.getMessage("k", null, "missing", Locale.UK);
            } catch (RuntimeException ex) {
                got = "threw " + ex.getClass().getName();
            }
            boolean selected = got.equals(probe);
            asSelected += selected ? 1 : 0;
            asLatin1 += got.equals(latin1) ? 1 : 0;
            neither += (!selected && !got.equals(latin1)) ? 1 : 0;
            if (!selected && firstNotSelected.equals("none")) {
                firstNotSelected = charset.name();
            }
        }
        return "charsets=" + all + " cannotEncode=" + cannotEncode + " noProbe=" + noProbe + " swept=" + swept
                + " / readAsSelectedCharset=" + asSelected + " readAsLatin1=" + asLatin1 + " neither=" + neither
                + " / firstNotSelected=" + firstNotSelected;
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "ordered" -> ordered(Charset.forName(args[1]), args[2]);
            case "latin1-single" -> single(StandardCharsets.ISO_8859_1, "\u00f6", Locale.UK);
            case "cp1252-euro" -> single(Charset.forName("windows-1252"), "\u20ac", Locale.UK, Locale.JAPAN);
            case "reconfigure-null" -> reconfigured(true);
            case "reconfigure-empty" -> reconfigured(false);
            case "every-charset" -> everyCharset();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
