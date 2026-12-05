import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.apache.commons.imaging.formats.png.PngImageParser;
import org.apache.commons.lang3.StringUtils;

public final class Consumer {
    private static String origin(Class<?> type) throws Exception {
        Path file = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (var input = new DigestInputStream(Files.newInputStream(file), digest)) {
            input.transferTo(java.io.OutputStream.nullOutputStream());
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    public static void main(String[] args) throws Exception {
        var parser = new PngImageParser();
        System.out.println("dependencyOrigin=" + origin(StringUtils.class));
        System.out.println("version=" + StringUtils.class.getPackage().getImplementationVersion());
        System.out.println("controlOrigin=" + origin(PngImageParser.class));
        System.out.println("png=" + parser.canAcceptExtension("sample.PnG"));
        System.out.println("text=" + parser.canAcceptExtension("sample.txt"));
    }
}
