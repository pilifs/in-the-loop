import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;

public final class P02 {
    private static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder();
        for (byte b : bytes) {
            result.append(String.format("%02x", b & 255));
        }
        return result.toString();
    }

    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args.length == 0 ? "." : args[0]);
        Path source = root.resolve("spring-webmvc/src/test/java/org/springframework/web/servlet/mvc/method/"
                + "annotation/ExceptionHandlerExceptionResolverTests.java");
        String text = new String(Files.readAllBytes(source), StandardCharsets.UTF_8);
        String line = "\t//TODO\n\n";
        String remainder = text.replace(line, "");
        System.out.println("isolated_todo_count=" + (text.length() - remainder.length()) / line.length());
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(remainder.getBytes(StandardCharsets.UTF_8));
        System.out.println("remaining_test_sha256=" + hex(digest));
    }
}
