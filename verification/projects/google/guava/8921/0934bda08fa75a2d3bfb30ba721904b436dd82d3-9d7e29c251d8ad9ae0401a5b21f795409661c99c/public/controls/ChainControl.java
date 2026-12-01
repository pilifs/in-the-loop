import com.google.common.base.Throwables;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class ChainControl {
    private static String origin(Class<?> type) throws Exception {
        byte[] jar = Files.readAllBytes(Paths.get(type.getProtectionDomain().getCodeSource().getLocation().toURI()));
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(jar));
    }

    private static void check(int links) throws Exception {
        // The first call in this fresh JVM is the registered predicate.
        boolean predicate = PublicCaller.terminalIsRoot(links);
        Throwable terminal = new Exception("independent control");
        Throwable current = terminal;
        for (int i = 0; i < links; i++) current = new Exception(current);
        boolean identity = Throwables.getRootCause(current) == terminal;
        boolean single = "same=true".equals(PublicCaller.observe(new String[]{"3"}));
        System.out.println("{\"input\":" + links + ",\"predicate\":" + predicate +
            ",\"identity\":" + identity + ",\"q3\":" + single + ",\"origins\":{\"PublicCaller\":\"" +
            origin(PublicCaller.class) + "\",\"com.google.common.base.Throwables\":\"" + origin(Throwables.class) + "\"}}");
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[0].equals("--one")) {
            check(Integer.parseInt(args[1]));
            return;
        }
        String java = Paths.get(System.getProperty("java.home"), "bin", "java").toString();
        for (String links : args) {
            Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx128m",
                "-cp", System.getProperty("java.class.path"), "ChainControl", "--one", links)
                .redirectError(ProcessBuilder.Redirect.INHERIT).start();
            try (BufferedReader stdout = new BufferedReader(new InputStreamReader(child.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = stdout.readLine()) != null) System.out.println(line);
            }
            if (child.waitFor() != 0) throw new IllegalStateException("JVM control failed at " + links);
        }
    }
}
