package claims;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.function.BooleanSupplier;

/** The default charset is what the JVM chose when it started. Code that only keeps it does the same under every choice. */
public class Defaults {
    /** Keeps the default until its caller names a charset, as the builders of streams do. */
    static class Keeper {
        Charset charset = Charset.defaultCharset();
        final Charset first;
        int limit = 8;

        Keeper() { this(Charset.defaultCharset()); }
        Keeper(Charset first) { this.first = first; }

        Keeper limit(int n) { limit = n; return this; }
        int within(int length) { return Math.min(limit, length); }
    }

    public static boolean kept(byte[] text, int n) {
        return new Keeper().limit(n).within(text.length) == Math.min(n, text.length);
    }

    /** The caller's choice replaces it. */
    public static boolean named() {
        Keeper keeper = new Keeper();
        keeper.charset = StandardCharsets.UTF_8;
        return keeper.charset == StandardCharsets.UTF_8;
    }

    static Charset either(Charset given, Charset other) { return given == null ? other : given; }

    /** A helper that receives the default and gives the caller's choice back. */
    public static boolean given() { return either(StandardCharsets.UTF_8, Charset.defaultCharset()) == StandardCharsets.UTF_8; }

    /** False where the limit is the shorter one, whatever the default is. */
    public static boolean whole(byte[] text, int n) {
        return n < 0 || new Keeper().limit(n).within(text.length) == text.length;
    }

    // Each of these asks which charset it is, so that the answer depends on how the JVM was started.
    public static boolean charsetUtf8() { return Charset.defaultCharset().name().equals("UTF-8"); }
    public static boolean isrDefault() throws IOException {
        return new InputStreamReader(new ByteArrayInputStream(new byte[]{(byte) 0xc3, (byte) 0xa9})).read() == 0xe9;
    }
    public static boolean same() { return Charset.defaultCharset() == StandardCharsets.UTF_8; }
    public static boolean equal() { return StandardCharsets.UTF_8.equals(Charset.defaultCharset()); }
    public static boolean fromField() { return new Keeper().first == StandardCharsets.UTF_8; }
    public static boolean fromArray() { return new Charset[] {Charset.defaultCharset()}[0] == StandardCharsets.UTF_8; }
    public static boolean chosen(boolean own) { return (own ? StandardCharsets.UTF_8 : Charset.defaultCharset()) == StandardCharsets.UTF_8; }
    public static boolean missing() { return either(null, Charset.defaultCharset()) == StandardCharsets.UTF_8; }
    public static boolean encoded() { return "\u00e9".getBytes(Charset.defaultCharset()).length == 2; }
    public static boolean printed() { return ("" + Charset.defaultCharset()).equals("UTF-8"); }
    public static boolean captured() {
        Charset charset = Charset.defaultCharset();
        BooleanSupplier asked = () -> charset == StandardCharsets.UTF_8;
        return asked.getAsBoolean();
    }

    public static void main(String[] args) throws IOException {
        for (int n = -2; n < 5; n++) if (!kept(new byte[3], n) || !named() || !given()) throw new AssertionError(n);
        if (whole(new byte[3], 2) || !whole(new byte[3], 3)) throw new AssertionError();
        System.out.println(charsetUtf8() + " " + isrDefault() + " " + same() + " " + equal() + " " + fromField() + " " + fromArray()
            + " " + chosen(false) + " " + missing() + " " + encoded() + " " + printed() + " " + captured());
    }
}
