import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import ch.randelshofer.fastdoubleparser.JavaDoubleParser;
import tools.jackson.core.util.ByteArrayBuilder;

public final class EmptyBuilderControl {
    private static String origin(Class<?> type) throws Exception {
        Path jar = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(jar)));
    }

    public static void main(String[] args) throws Exception {
        for (String arg : args) {
            int offset = Integer.parseInt(arg);
            byte[] source = {'b', 'c'};
            ByteArrayBuilder builder = new ByteArrayBuilder(2);
            String exit;
            try {
                builder.write(source, offset, -1);
                exit = "ok";
            } catch (IndexOutOfBoundsException rejected) {
                exit = "bounds";
            }
            int size = builder.size();
            int length = builder.toByteArray().length;
            String valid = PublicCaller.observe(new String[] {"second-byte"});
            boolean predicate = EmptyBuilderRejectsNegativeLength.rejects(offset);
            System.out.printf("{\"input\":%d,\"exit\":\"%s\",\"size\":%d,\"length\":%d,"
                    + "\"valid\":\"%s\",\"predicate\":%b,\"origins\":{"
                    + "\"EmptyBuilderRejectsNegativeLength\":\"%s\","
                    + "\"tools.jackson.core.util.ByteArrayBuilder\":\"%s\","
                    + "\"ch.randelshofer.fastdoubleparser.JavaDoubleParser\":\"%s\"}}%n",
                    offset, exit, size, length, valid, predicate, origin(EmptyBuilderRejectsNegativeLength.class),
                    origin(ByteArrayBuilder.class), origin(JavaDoubleParser.class));
        }
    }
}
