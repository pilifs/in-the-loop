import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Formattable;
import java.util.Formatter;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Formats each pattern of a file with every argument that the file says its conversions take. The file has a line {@code kind class}
 * for a class that a kind takes, and then the patterns, each with a tab and the place and kind of its conversions. {@link #main}
 * prints how many patterns and calls there were, and then the number of each pattern where a call threw, gave no text, or gave
 * one String twice.
 */
public class Patterns {
    /** What a conversion may call, and what nothing may. */
    static class Own implements Formattable {
        public void formatTo(Formatter to, int flags, int width, int precision) { throw new IllegalStateException(); }
        public String toString() { throw new IllegalStateException(); }
        public int hashCode() { throw new IllegalStateException(); }
        public boolean equals(Object other) { throw new IllegalStateException(); }
    }

    private static final Object[] VALUES = {null, (byte) -1, (short) 300, Integer.MIN_VALUE, 0, 1234567, Long.MIN_VALUE, 5L, 'a', '\ud800', '\0', true, false,
        "", "text", Float.NaN, -0f, 1e30f, Double.NEGATIVE_INFINITY, 0.05, Double.MIN_VALUE, 12345.678, new BigInteger("-7"), new BigDecimal("1e5"), new Own()};
    private static final Locale[] LOCALES = {Locale.US, Locale.ROOT, Locale.GERMANY, Locale.forLanguageTag("ar-EG"), Locale.forLanguageTag("hi-IN-u-nu-deva")};

    public static void main(String[] args) throws Exception {
        Map<String, Set<String>> taken = new HashMap<>();
        List<Integer> wrong = new ArrayList<>();
        int patterns = 0, calls = 0;
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            int tab = line.indexOf('\t');
            if (tab < 0) {
                String[] words = line.split(" ");
                taken.computeIfAbsent(words[0], k -> new HashSet<>()).add(words[1]);
                continue;
            }
            String[] words = line.substring(tab + 1).isEmpty() ? new String[0] : line.substring(tab + 1).split(" ");
            int count = 1, most = 1;
            for (int i = 0; i < words.length; i += 2) count = Math.max(count, Integer.parseInt(words[i]) + 1);
            // What nothing asks for may be anything.
            List<List<Object>> choices = new ArrayList<>();
            for (int at = 0; at < count; at++) {
                List<Object> fit = new ArrayList<>();
                for (Object value : VALUES) {
                    boolean fits = true;
                    for (int i = 0; i < words.length; i += 2)
                        fits &= Integer.parseInt(words[i]) != at || value == null || taken.get(words[i + 1]).contains(value.getClass().getName());
                    if (fits) fit.add(value);
                }
                choices.add(fit);
                most = Math.max(most, fit.size());
            }
            boolean right = true;
            for (int round = 0; round < most; round++) {
                Object[] given = new Object[count];
                for (int at = 0; at < count; at++) given[at] = choices.get(at).get((round + at) % choices.get(at).size());
                Locale.setDefault(LOCALES[(round + patterns) % LOCALES.length]);
                calls++;
                try {
                    String pattern = line.substring(0, tab), one = String.format(pattern, given), other = String.format(Locale.getDefault(), pattern, given);
                    right &= !one.isEmpty() && one != other && one.equals(other);
                } catch (RuntimeException e) {
                    right = false;
                }
            }
            if (!right) wrong.add(patterns);
            patterns++;
        }
        System.out.println(patterns + " " + calls);
        for (int pattern : wrong) System.out.println(pattern);
    }
}
