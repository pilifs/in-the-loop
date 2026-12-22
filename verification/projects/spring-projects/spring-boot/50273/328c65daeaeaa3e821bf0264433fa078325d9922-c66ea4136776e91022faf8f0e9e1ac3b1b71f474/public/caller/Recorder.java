import java.util.List;

/**
 * Typed, ordered rendering shared by the U06 to U09 callers (EW-1 and EW-2 of the brief).
 * It uses the JDK alone, so no class of the module under review decides what is shown.
 */
public final class Recorder {
    private Recorder() {
    }

    /** Printable ASCII as it is, a backslash doubled, every other UTF-16 unit as its four hex digits. */
    static String text(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char unit = value.charAt(i);
            if (unit == 92) {
                out.append((char) 92).append((char) 92);
            } else if (unit < 0x20 || unit > 0x7e) {
                out.append((char) 92).append('u').append(String.format("%04X", (int) unit));
            } else {
                out.append(unit);
            }
        }
        return out.toString();
    }

    /** The runtime class before the value: a Double and a Long that print alike stay distinct. */
    static String scalar(Object value) {
        if (value == null) {
            return "null";
        }
        if (value instanceof String string) {
            return "String(" + string.length() + ")=" + text(string);
        }
        if (value instanceof Number number) {
            return value.getClass().getName() + "(" + value + ") longValue=" + number.longValue();
        }
        return value.getClass().getName() + "(" + text(String.valueOf(value)) + ")";
    }

    /** A list by index, in order. */
    static String list(List<?> values) {
        StringBuilder out = new StringBuilder("size=" + values.size());
        for (int i = 0; i < values.size(); i++) {
            out.append(" / [").append(i).append("]=").append(scalar(values.get(i)));
        }
        return out.toString();
    }

    /** Bytes as two upper-case hex digits each, with their count first. */
    static String bytes(byte[] data) {
        StringBuilder out = new StringBuilder("(" + data.length + ")=");
        for (int i = 0; i < data.length; i++) {
            out.append(i == 0 ? "" : " ").append(String.format("%02X", data[i] & 0xff));
        }
        return out.toString();
    }

    /** Unicode code points in order, so a supplementary character is one item and a lone surrogate is visible. */
    static String codePoints(String value) {
        StringBuilder out = new StringBuilder();
        value.codePoints().forEach((point) -> out.append(out.isEmpty() ? "" : " ").append(String.format("U+%04X", point)));
        return out.toString();
    }
}
