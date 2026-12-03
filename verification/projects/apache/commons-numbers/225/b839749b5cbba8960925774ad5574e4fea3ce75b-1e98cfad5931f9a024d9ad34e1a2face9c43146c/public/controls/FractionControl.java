import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.apache.commons.numbers.core.DD;

public class FractionControl {
    private static String origin(Class<?> type) throws Exception {
        Path file = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(file)));
    }
    public static void main(String[] args) throws Exception {
        String caller = origin(PublicCaller.class);
        String library = origin(DD.class);
        for (String arg : args) {
            int exponent = Integer.parseInt(arg);
            double low = Math.scalb(1.0, -exponent);
            long negative = DD.ofSum(-1.0, low).longValue();
            long mirror = DD.ofSum(1.0, -low).longValue();
            long integer = DD.of(-1.0).longValue();
            System.out.printf("{\"input\":%d,\"predicate\":%b,\"negative\":%d,\"mirror\":%d,\"integer\":%d,"
                + "\"origins\":{\"PublicCaller\":\"%s\",\"org.apache.commons.numbers.core.DD\":\"%s\"}}%n",
                exponent, PublicCaller.conforms(exponent), negative, mirror, integer, caller, library);
        }
    }
}
