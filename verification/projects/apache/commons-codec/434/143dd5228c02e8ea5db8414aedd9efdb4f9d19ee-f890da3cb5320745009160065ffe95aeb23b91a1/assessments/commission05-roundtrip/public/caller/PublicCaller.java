import java.nio.charset.StandardCharsets;
import org.apache.commons.codec.binary.Base16;

public final class PublicCaller {
    private static Base16 configured() {
        byte[] alphabet = {'1', '0', '2', '3', '4', '5', '6', '7',
                           '8', '9', 'A', 'B', 'C', 'D', 'E', 'F'};
        return Base16.builder().setEncodeTable(alphabet).get();
    }

    // Positional oracle independent of the array installed in the builder.
    private static int expectedSymbol(int digit) {
        if (digit < 2) {
            return '1' - digit;
        }
        return digit < 10 ? '0' + digit : 'A' + digit - 10;
    }

    public static boolean roundTrips(int u) {
        Base16 codec = configured();
        byte[] wire = codec.encode(new byte[] {(byte) u});
        boolean spelling = wire.length == 2 && wire[0] == expectedSymbol(u / 16)
                && wire[1] == expectedSymbol(u % 16);
        byte[] decoded = codec.decode(wire);
        return spelling && decoded.length == 1 && (decoded[0] & 255) == u;
    }

    private static String readback(byte[] decoded) {
        return decoded.length == 1 ? Integer.toString(decoded[0] & 255) : "length=" + decoded.length;
    }

    private static String spelling(byte[] wire) {
        return wire.length == 2 ? new String(wire, StandardCharsets.US_ASCII) : "length=" + wire.length;
    }

    private static String single(int u, boolean standard, boolean freshReader) {
        Base16 writer = standard ? Base16.builder().get() : configured();
        byte[] wire = writer.encode(new byte[] {(byte) u});
        String text = spelling(wire);
        Base16 reader = freshReader ? configured() : writer;
        return text + "/" + readback(reader.decode(wire));
    }

    private static boolean allRoundTrip() {
        boolean all = true;
        for (int u = 0; u <= 255; u++) {
            all &= roundTrips(u);
        }
        return all;
    }

    private static String keyedReadbacks() {
        StringBuilder rows = new StringBuilder();
        for (int u = 0; u <= 255; u++) {
            String wireText = "unavailable";
            String value;
            try {
                Base16 codec = configured();
                byte[] wire = codec.encode(new byte[] {(byte) u});
                wireText = spelling(wire);
                value = readback(codec.decode(wire));
            } catch (RuntimeException ex) {
                value = "throws=" + ex.getClass().getName();
            }
            rows.append(u).append('\t').append(wireText).append('\t').append(value).append('\n');
        }
        return rows.toString();
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "same" -> single(Integer.parseInt(args[1]), false, false);
            case "standard" -> single(1, true, false);
            case "newReader" -> single(1, false, true);
            case "literal" -> readback(Base16.builder().get().decode(new byte[] {'2', 'F'}));
            case "roundTrips" -> Boolean.toString(roundTrips(Integer.parseInt(args[1])));
            case "allRoundTrip" -> Boolean.toString(allRoundTrip());
            case "keyedReadbacks" -> keyedReadbacks();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
