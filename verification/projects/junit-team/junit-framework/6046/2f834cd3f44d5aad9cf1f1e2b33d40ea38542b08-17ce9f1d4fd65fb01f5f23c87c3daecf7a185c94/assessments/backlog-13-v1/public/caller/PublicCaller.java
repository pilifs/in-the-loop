import java.nio.file.Files;
import java.nio.file.Path;
import java.security.*;
import org.junit.platform.launcher.LauncherConstants;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;

public class PublicCaller {
    public static class Draws extends SecureRandomSpi {
        static long[] sequence;
        static int bytes;
        private final SecureRandom normal;

        public Draws() throws Exception {
            normal = SecureRandom.getInstance("SHA1PRNG", "SUN");
        }
        protected void engineSetSeed(byte[] seed) { normal.setSeed(seed); }
        protected byte[] engineGenerateSeed(int size) { return normal.generateSeed(size); }
        protected void engineNextBytes(byte[] result) {
            boolean expanding = StackWalker.getInstance().walk(frames -> frames.anyMatch(f ->
                    f.getClassName().equals("org.junit.platform.launcher.listeners.OutputDir")
                    && f.getMethodName().equals("positiveLong")));
            if (!expanding) {
                normal.nextBytes(result);
                return;
            }
            for (int i = 0; i < result.length; i++) {
                long draw = sequence[bytes / 8];
                result[i] = (byte) (draw >>> ((7 - bytes % 8) * 8));
                bytes++;
            }
        }
    }

    private static Path request(Path template) {
        return LauncherDiscoveryRequestBuilder.request()
                .configurationParameter(LauncherConstants.OUTPUT_DIR_PROPERTY_NAME, template.toString())
                .build().getOutputDirectoryCreator().getRootDirectory();
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Path root = Files.createTempDirectory("junit-output");
        Provider provider = new Provider("FixtureDraws", "1.0", "Isolated formatting fixture") {};
        provider.put("SecureRandom.FixtureDraws", Draws.class.getName());
        Draws.sequence = new long[]{17, q == 5 ? 17 : 29};
        Draws.bytes = 0;
        if (Security.insertProviderAt(provider, 1) != 1) throw new AssertionError();
        try {
            if (q == 3) {
                Path literal = request(root.resolve("left/right-$literal"));
                return root.relativize(literal) + "," + Files.isDirectory(literal) + "," + Draws.bytes;
            }
            Path template = root.resolve("owned-{uniqueNumber}");
            Path first = request(template);
            int firstBytes = Draws.bytes;
            Files.writeString(first.resolve("own-marker"), "local fixture");
            Path second = request(template);
            Path marker = second.resolve("own-marker");
            String read = Files.exists(marker) ? Files.readString(marker) : "absent";
            return root.relativize(first) + "," + root.relativize(second) + ","
                    + Files.isDirectory(second) + "," + read + ",drawBytes=" + firstBytes + "/" + Draws.bytes;
        } finally {
            Security.removeProvider(provider.getName());
        }
    }
}
