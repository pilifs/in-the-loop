package campaign;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;

public final class Evidence {
    private Evidence() {}

    public static void field(String name, Object value) {
        String encoded = Base64.getEncoder().encodeToString(String.valueOf(value).getBytes(StandardCharsets.UTF_8));
        System.out.println("T-FIELD\t" + name + "\t" + encoded);
    }

    public static void bind(Class<?> type) throws Exception {
        String name = type.getName().replace('.', '/') + ".class";
        try (var stream = type.getResourceAsStream("/" + name)) {
            String digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(stream.readAllBytes()));
            System.out.println("T-CLASS\t" + type.getName() + "\t" + digest);
        }
    }

    public static void main(String[] args) throws Exception {
        for (int i = 1; i < args.length; i++)
            bind(Class.forName(args[i], false, Evidence.class.getClassLoader()));
        PublicCaller.observe(Integer.parseInt(args[0]));
    }
}
