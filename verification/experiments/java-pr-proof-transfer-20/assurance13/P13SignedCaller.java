import java.io.InputStream;
import java.security.MessageDigest;
import org.apache.commons.lang3.StringUtils;

public final class P13SignedCaller {
    public static String observe(int offset) {
        return StringUtils.abbreviate("abcdefghijklmnop", offset, 10);
    }

    private static String classDigest(Class<?> type) throws Exception {
        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        try (InputStream input = type.getResourceAsStream("/" + type.getName().replace('.', '/') + ".class")) {
            byte[] block = new byte[16384];
            int size;
            while ((size = input.read(block)) != -1) {
                hash.update(block, 0, size);
            }
        }
        StringBuilder result = new StringBuilder();
        for (byte v : hash.digest()) {
            result.append(Character.forDigit((v & 255) >>> 4, 16));
            result.append(Character.forDigit(v & 15, 16));
        }
        return result.toString();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3 || !(args[0].equals("witness") || args[0].equals("control"))
                || !(args[1].equals("parent") || args[1].equals("fix"))) {
            throw new IllegalArgumentException("witness|control parent|fix offset");
        }
        int x = Integer.parseInt(args[2]);
        if (x > 0) {
            throw new IllegalArgumentException("offset outside registered domain");
        }
        String observed = observe(x);
        boolean correct = "abcdefg...".equals(observed);
        boolean negativeControl = args[0].equals("control");
        if (negativeControl && x != 0) {
            throw new IllegalArgumentException("the independent negated control is registered at offset zero");
        }
        String expected = !negativeControl && args[1].equals("parent") && x <= Integer.MIN_VALUE + 16
                ? "...jklmnop" : "abcdefg...";
        boolean asRegistered = expected.equals(observed) && (!negativeControl || correct);
        System.out.println("{\"mode\":\"" + args[0] + "\",\"side\":\"" + args[1] + "\",\"offset\":" + x
                + ",\"returned\":\"" + observed + "\",\"positiveEquality\":" + correct
                + (negativeControl ? ",\"postCallNegatedEquality\":" + !correct : "")
                + ",\"classSha256\":\"" + classDigest(StringUtils.class) + "\",\"callerSha256\":\"" + classDigest(P13SignedCaller.class)
                + "\",\"runtime\":\"" + System.getProperty("java.runtime.version") + "\",\"asRegistered\":" + asRegistered + "}");
        if (!asRegistered) {
            throw new AssertionError("Caller result differed from the registered interpretation");
        }
    }
}
