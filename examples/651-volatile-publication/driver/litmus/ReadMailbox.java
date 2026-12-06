package litmus;

import java.io.InputStream;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class ReadMailbox {
    public static void main(String[] args) throws Exception {
        String digest;
        try (InputStream bytes = Mailbox.class.getResourceAsStream("Mailbox.class")) {
            digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes.readAllBytes()));
        }
        for (String argument : args) {
            int selector = Integer.parseInt(argument);
            System.out.println("{\"selector\":" + selector + ",\"result\":" + Mailbox.serial(selector)
                    + ",\"classSha256\":\"" + digest + "\"}");
        }
    }
}
