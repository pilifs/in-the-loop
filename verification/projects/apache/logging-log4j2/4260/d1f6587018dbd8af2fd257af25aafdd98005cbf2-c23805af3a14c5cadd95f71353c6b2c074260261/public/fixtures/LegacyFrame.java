import java.net.JarURLConnection;
import java.io.InputStream;
import java.security.MessageDigest;
import org.apache.logging.log4j.util.StackLocator;

public class LegacyFrame {
    public static void main(String[] args) throws Exception {
        Class<?> seen = StackLocator.getInstance().getCallerClass(1);
        JarURLConnection url = (JarURLConnection) StackLocator.class.getResource("StackLocator.class").openConnection();
        if (!url.getJarFileURL().toURI().equals(StackLocator.class.getProtectionDomain().getCodeSource().getLocation().toURI()))
            throw new IllegalStateException("selected class and resource have different providers");
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream bytes = url.getInputStream()) {
            byte[] block = new byte[4096];
            int size;
            while ((size = bytes.read(block)) != -1) digest.update(block, 0, size);
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : digest.digest()) hex.append(String.format("%02x", b & 255));
        System.out.print(System.getProperty("java.version") + "|" + url.getEntryName() + "|" + (seen == LegacyFrame.class)
            + "|baseSha256=" + hex);
    }
}
