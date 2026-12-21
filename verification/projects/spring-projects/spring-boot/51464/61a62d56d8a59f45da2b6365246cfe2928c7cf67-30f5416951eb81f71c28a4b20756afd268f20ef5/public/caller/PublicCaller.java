import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.boot.json.JsonWriter;
import org.springframework.boot.json.WritableJson;

public class PublicCaller {
    static final int FACE = 0x1F600;

    static final char QUOTE = '"';

    /** The JDK encodes the whole string in one pass: the oracle for every row. */
    static byte[] jdk(String whole) {
        return whole.getBytes(StandardCharsets.UTF_8);
    }

    static String compare(byte[] actual, String whole) {
        byte[] expected = jdk(whole);
        return "bytes" + Recorder.bytes(actual) + " / decoded=" + Recorder.codePoints(new String(actual, StandardCharsets.UTF_8))
                + " / jdk" + Recorder.bytes(expected) + " / equalsJdk=" + java.util.Arrays.equals(actual, expected);
    }

    /** A quote, two UTF-16 units in separate appends, a quote. */
    static byte[] split(char first, char second) {
        WritableJson json = (out) -> {
            out.append(QUOTE);
            out.append(first);
            out.append(second);
            out.append(QUOTE);
        };
        return json.toByteArray(StandardCharsets.UTF_8);
    }

    static String standardWriter() throws IOException {
        Map<String, Object> map = new LinkedHashMap<>();
        map.put("msg", new String(Character.toChars(FACE)));
        WritableJson json = JsonWriter.standard().write(map);
        byte[] array = json.toByteArray();
        byte[] text = json.toJsonString().getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream stream = new ByteArrayOutputStream();
        json.toOutputStream(stream);
        byte[] streamed = stream.toByteArray();
        boolean face = new String(array, StandardCharsets.UTF_8).codePoints().anyMatch((point) -> point == FACE);
        return "array" + Recorder.bytes(array) + " / text" + Recorder.bytes(text) + " / stream" + Recorder.bytes(streamed)
                + " / arrayEqualsText=" + java.util.Arrays.equals(array, text) + " streamEqualsText="
                + java.util.Arrays.equals(streamed, text) + " arrayHasFace=" + face;
    }

    /** Two calls on one thread, which share the encoder the module caches for that thread. */
    static String successive(char high, char low) {
        WritableJson first = (out) -> {
            out.append(QUOTE);
            out.append(high);
        };
        WritableJson second = (out) -> {
            out.append(low);
            out.append(QUOTE);
        };
        byte[] one = first.toByteArray(StandardCharsets.UTF_8);
        byte[] two = second.toByteArray(StandardCharsets.UTF_8);
        boolean carried = new String(two, StandardCharsets.UTF_8).codePoints().anyMatch((point) -> point == FACE);
        return "first" + Recorder.bytes(one) + " equalsJdk=" + java.util.Arrays.equals(one, jdk("" + QUOTE + high))
                + " / second" + Recorder.bytes(two) + " equalsJdk=" + java.util.Arrays.equals(two, jdk("" + low + QUOTE))
                + " / carried=" + carried;
    }

    /** Every supplementary code point, its two units in separate appends between quotes. */
    static String everyPair() {
        int count = 0;
        int equal = 0;
        int question = 0;
        String firstDifferent = "none";
        byte[] mark = { 0x22, 0x3F, 0x22 };
        for (int point = Character.MIN_SUPPLEMENTARY_CODE_POINT; point <= Character.MAX_CODE_POINT; point++) {
            char[] pair = Character.toChars(point);
            byte[] actual = split(pair[0], pair[1]);
            count++;
            if (java.util.Arrays.equals(actual, jdk("" + QUOTE + new String(pair) + QUOTE))) {
                equal++;
            } else if (firstDifferent.equals("none")) {
                firstDifferent = String.format("U+%04X", point);
            }
            if (java.util.Arrays.equals(actual, mark)) {
                question++;
            }
        }
        return "codePoints=" + count + " equalsJdk=" + equal + " questionMark=" + question + " firstDifferent=" + firstDifferent;
    }

    public static String observe(String[] args) throws IOException {
        char[] pair = Character.toChars(FACE);
        String face = new String(pair);
        switch (args[0]) {
            case "high-low":
                return compare(split(pair[0], pair[1]), QUOTE + face + QUOTE);
            case "low-high":
                return compare(split(pair[1], pair[0]), "" + QUOTE + pair[1] + pair[0] + QUOTE);
            case "one-string": {
                WritableJson json = (out) -> {
                    out.append(QUOTE);
                    out.append(face);
                    out.append(QUOTE);
                };
                return compare(json.toByteArray(StandardCharsets.UTF_8), QUOTE + face + QUOTE);
            }
            case "standard-writer":
                return standardWriter();
            case "trailing-high": {
                WritableJson json = (out) -> {
                    out.append(QUOTE);
                    out.append(pair[0]);
                };
                return compare(json.toByteArray(StandardCharsets.UTF_8), "" + QUOTE + pair[0]);
            }
            case "successive":
                return successive(pair[0], pair[1]);
            case "every-pair":
                return everyPair();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }
}
