package claims;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Serializable;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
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

    /** The field initializer runs even when the caller immediately supplies a charset. */
    static final class Builder {
        private Charset charset = Charset.defaultCharset();
        private CharsetEncoder encoder = newEncoder(getCharset());

        Charset getCharset() { return charset; }
        static Charset toCharset(Charset given) { return given == null ? Charset.defaultCharset() : given; }
        static CharsetEncoder newEncoder(Charset given) {
            return toCharset(given).newEncoder().onMalformedInput(CodingErrorAction.REPLACE)
                .onUnmappableCharacter(CodingErrorAction.REPLACE);
        }

        Builder setCharset(Charset given) {
            charset = toCharset(given);
            encoder = newEncoder(getCharset());
            return this;
        }
    }

    public static boolean replaced() {
        Builder b = new Builder().setCharset(StandardCharsets.UTF_8);
        return b.getCharset() == StandardCharsets.UTF_8 && b.encoder.charset() == StandardCharsets.UTF_8;
    }

    public static boolean different() { return Charset.defaultCharset() != StandardCharsets.UTF_8; }
    public static boolean passedOn() { return new Keeper(Builder.toCharset(new Builder().getCharset())).first != StandardCharsets.UTF_8; }
    public static boolean charsetType() { return Charset.defaultCharset() instanceof Serializable; }
    public static boolean charsetCast() { return (Serializable) Charset.defaultCharset() != null; }
    public static boolean charsetClass() { return Charset.defaultCharset().getClass() == StandardCharsets.UTF_8.getClass(); }
    public static boolean encoderType() { return new Builder().encoder instanceof Serializable; }
    public static boolean encoderCast() { return (Serializable) new Builder().encoder != null; }
    public static boolean encoderClass() { return new Builder().encoder.getClass() == StandardCharsets.UTF_8.newEncoder().getClass(); }

    // Each observation stands alone: refusing one must not hide acceptance of another.
    public static boolean maximum() { return new Builder().encoder.maxBytesPerChar() > 1; }
    public static boolean average() { return new Builder().encoder.averageBytesPerChar() > 1; }
    public static boolean questionMark() {
        byte[] bytes = new Builder().encoder.replacement();
        return bytes.length == 1 && bytes[0] == '?';
    }
    public static boolean illegalByte() {
        byte[] bytes = {(byte) 0x80};
        return !new Builder().encoder.isLegalReplacement(bytes);
    }
    public static boolean canEncode() { return new Builder().encoder.canEncode('\u00e9'); }
    public static boolean encode() throws IOException {
        CharBuffer text = CharBuffer.wrap("\u00e9");
        return new Builder().encoder.encode(text).remaining() == 2;
    }
    public static boolean flush() {
        ByteBuffer out = ByteBuffer.allocate(4);
        try { new Builder().encoder.flush(out); return false; }
        catch (IllegalStateException expected) { return true; }
    }
    public static boolean reset() { return new Builder().encoder.reset() != null; }
    public static boolean owner() { return new Builder().encoder.charset() == StandardCharsets.UTF_8; }
    public static boolean fallback() { return new Builder().setCharset(null).encoder.charset() == StandardCharsets.UTF_8; }
    public static boolean unnamedRead() throws IOException {
        return new Builder().encoder.encode(CharBuffer.wrap("\u00e9")).get() == (byte) 0xc3;
    }
    public static boolean fallbackRead() throws IOException {
        return new Builder().setCharset(null).encoder.encode(CharBuffer.wrap("\u00e9")).get() == (byte) 0xc3;
    }
    public static boolean encoderString() { return new Builder().encoder.toString() != null; }
    public static boolean encoderEqual() { CharsetEncoder e = new Builder().encoder; return e.equals(e); }
    public static boolean encoderHash() { return new Builder().encoder.hashCode() == 0; }
    public static boolean encoderSame() { CharsetEncoder e = new Builder().encoder; return e == e; }

    // Even after seeing the JVM default, another opaque value is not a known non-null reference.
    public static boolean unrelated(int seconds) {
        Charset.defaultCharset();
        return java.time.ZoneOffset.ofTotalSeconds(seconds & 31).getId() != null;
    }

    // A setter on the encoder that was already there is not part of a fresh construction.
    public static final class Existing {
        private final CharsetEncoder encoder = Builder.newEncoder(Charset.defaultCharset());
        public int count;
        public void change() {
            CodingErrorAction action = CodingErrorAction.REPORT;
            encoder.onMalformedInput(action);
            count++;
        }
    }

    public static boolean reconfigure() {
        CodingErrorAction action = CodingErrorAction.REPORT;
        new Builder().encoder.onUnmappableCharacter(action);
        return true;
    }

    public static boolean malformedDuringSetup(boolean valid) {
        CodingErrorAction action = valid ? CodingErrorAction.REPLACE : null;
        Charset.defaultCharset().newEncoder().onMalformedInput(action)
            .onUnmappableCharacter(CodingErrorAction.REPLACE);
        return valid;
    }

    public static boolean unmappableDuringSetup(boolean valid) {
        CodingErrorAction action = valid ? CodingErrorAction.REPLACE : null;
        Charset.defaultCharset().newEncoder().onMalformedInput(CodingErrorAction.REPLACE)
            .onUnmappableCharacter(action);
        return valid;
    }

    public static boolean malformedNull() { return new Builder().encoder.onMalformedInput(null) != null; }
    public static boolean unmappableNull() { return new Builder().encoder.onUnmappableCharacter(null) != null; }
    public static boolean malformedMaybe(boolean valid) {
        CodingErrorAction action = valid ? CodingErrorAction.REPLACE : null;
        new Builder().encoder.onMalformedInput(action);
        return valid;
    }
    public static boolean unmappableMaybe(boolean valid) {
        CodingErrorAction action = valid ? CodingErrorAction.REPLACE : null;
        new Builder().encoder.onUnmappableCharacter(action);
        return valid;
    }

    private static void rejectsNull(BooleanSupplier call) {
        try { call.getAsBoolean(); throw new AssertionError(); }
        catch (IllegalArgumentException expected) {}
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 0 && args[0].equals("all")) {
            // Launched with java.base alone, the same provider as defaultCharset().
            int count = 0;
            for (Charset cs : Charset.availableCharsets().values()) {
                CharsetEncoder e = cs.newEncoder();
                if (e == cs.newEncoder() || e.onMalformedInput(CodingErrorAction.REPLACE) != e
                        || e.onUnmappableCharacter(CodingErrorAction.REPLACE) != e
                        || e.malformedInputAction() != CodingErrorAction.REPLACE
                        || e.unmappableCharacterAction() != CodingErrorAction.REPLACE) throw new AssertionError(cs);
                count++;
            }
            System.out.println(count);
            return;
        }
        for (int n = -2; n < 5; n++) if (!kept(new byte[3], n) || !named() || !given()) throw new AssertionError(n);
        if (whole(new byte[3], 2) || !whole(new byte[3], 3)) throw new AssertionError();
        System.out.println(charsetUtf8() + " " + isrDefault() + " " + same() + " " + equal() + " " + fromField() + " " + fromArray()
            + " " + chosen(false) + " " + missing() + " " + encoded() + " " + printed() + " " + captured());
        if (args.length == 0) return;
        rejectsNull(Defaults::malformedNull);
        rejectsNull(Defaults::unmappableNull);
        rejectsNull(() -> malformedMaybe(false));
        rejectsNull(() -> unmappableMaybe(false));
        rejectsNull(() -> malformedDuringSetup(false));
        rejectsNull(() -> unmappableDuringSetup(false));
        Existing old = new Existing();
        old.change();
        if (old.count != 1 || old.encoder.malformedInputAction() != CodingErrorAction.REPORT) throw new AssertionError();
        if (!malformedDuringSetup(true) || !unmappableDuringSetup(true) || !unrelated(1)) throw new AssertionError();
        if (!malformedMaybe(true) || !unmappableMaybe(true) || !replaced()) throw new AssertionError();
        if (different() == same() || passedOn() != different() || owner() != same() || fallback() != same()
                || charsetClass() != same() || encoderClass() != same()
                || unnamedRead() != same() || fallbackRead() != same()) throw new AssertionError();
        System.out.println(Charset.defaultCharset().name() + " " + illegalByte() + " " + questionMark());
    }
}
