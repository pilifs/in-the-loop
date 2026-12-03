import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.apache.commons.codec.net.QuotedPrintableCodec;

public final class EncodingControl {
    private static String origin(Class<?> type) throws Exception {
        Path jar = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(jar)));
    }

    private static String encode(boolean strict, byte... bytes) {
        byte[] result = QuotedPrintableCodec.encodeQuotedPrintable(null, bytes, strict);
        return result == null ? "null" : "\"" + HexFormat.of().formatHex(result) + "\"";
    }

    private static byte[] input(int index) {
        return switch (index) {
            case 0 -> new byte[0];
            case 10 -> new byte[]{9};
            case 62 -> new byte[]{'='};
            case 25121 -> new byte[]{'a', ' '};
            case 65792 -> new byte[]{-1, -1};
            default -> throw new IllegalArgumentException("unregistered input");
        };
    }

    public static void main(String[] args) throws Exception {
        String caller = origin(PublicCaller.class);
        String codec = origin(QuotedPrintableCodec.class);
        for (String arg : args) {
            int index = Integer.parseInt(arg);
            boolean predicate = PublicCaller.conforms(index);
            System.out.println("{\"input\":" + index + ",\"predicate\":" + predicate
                + ",\"encoded\":" + encode(true, input(index))
                + ",\"lenient\":" + encode(false, (byte) 'a', (byte) ' ')
                + ",\"three\":" + encode(true, (byte) 'a', (byte) 'b', (byte) 'c')
                + ",\"origins\":{\"PublicCaller\":\"" + caller
                + "\",\"org.apache.commons.codec.net.QuotedPrintableCodec\":\"" + codec + "\"}}");
        }
    }
}
