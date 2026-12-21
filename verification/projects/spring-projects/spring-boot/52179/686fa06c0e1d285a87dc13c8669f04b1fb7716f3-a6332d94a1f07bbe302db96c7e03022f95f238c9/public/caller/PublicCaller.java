import java.util.ArrayList;
import java.util.List;

import org.springframework.boot.json.BasicJsonParser;

public class PublicCaller {
    /** A new parser for every text, selected by its class and not by what the class path offers. */
    static List<Object> parse(String json) {
        return new BasicJsonParser().parseList(json);
    }

    /** The JDK's own reading of a flat list of decimal integers: the independent value of each token. */
    static List<Long> jdkLongs(String json) {
        List<Long> values = new ArrayList<>();
        String body = json.trim();
        for (String token : body.substring(1, body.length() - 1).split(",")) {
            values.add(Long.parseLong(token.trim()));
        }
        return values;
    }

    static String list(String json) {
        List<Object> parsed = parse(json);
        List<Object> compact = parse(json.replace(" ,", ","));
        List<Long> jdk = jdkLongs(json);
        boolean values = parsed.size() == jdk.size();
        boolean classes = parsed.size() == compact.size();
        for (int i = 0; i < parsed.size(); i++) {
            Object element = parsed.get(i);
            values = values && i < jdk.size() && element instanceof Number number && number.longValue() == jdk.get(i);
            classes = classes && i < compact.size() && element != null && compact.get(i) != null
                    && element.getClass() == compact.get(i).getClass();
        }
        return Recorder.list(parsed) + " / jdkLongs=" + jdk + " valuesMatch=" + values + " classesMatchCompact=" + classes;
    }

    /** Every integer from 2^53 - 1024 to 2^53 + 1023 in the first place of a list with a space before its comma. */
    static String window() {
        long edge = 1L << 53;
        long from = edge - 1024;
        long to = edge + 1023;
        int count = 0;
        int firstLong = 0;
        int firstDouble = 0;
        int exact = 0;
        int inexact = 0;
        int second = 0;
        String lowest = "none";
        for (long value = from; value <= to; value++) {
            List<Object> parsed = parse("[" + value + " ,2]");
            Object first = parsed.get(0);
            count++;
            if (first instanceof Long) {
                firstLong++;
            } else if (first instanceof Double) {
                firstDouble++;
            }
            if (first instanceof Number number && number.longValue() == value) {
                exact++;
            } else {
                inexact++;
                if (lowest.equals("none")) {
                    lowest = Long.toString(value);
                }
            }
            if (parsed.size() == 2 && Long.valueOf(2).equals(parsed.get(1))) {
                second++;
            }
        }
        return "window=[" + from + ".." + to + "] count=" + count + " / firstLong=" + firstLong + " firstDouble=" + firstDouble
                + " / exact=" + exact + " inexact=" + inexact + " lowestInexact=" + lowest + " / secondIsLong2=" + second;
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "list" -> list(args[1]);
            case "window" -> window();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
