package claims;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.io.StringReader;
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.StandardCharsets;

/** A reader already contains characters. An origin of bytes must decode them. */
public final class CharsetTransport {
    static class Origin {
        int calls;
        public Charset pass(Charset charset) { return charset; }
        public Reader reader(Charset charset) {
            calls++;
            return new InputStreamReader(new ByteArrayInputStream(new byte[]{(byte) 0xc3, (byte) 0xa9}), charset);
        }
    }

    static class Text extends Origin {
        final Reader input = new StringReader("a");
        @Override public Reader reader(Charset charset) {
            calls++;
            return input;
        }
    }

    static final class Inspect extends Text {
        @Override public Reader reader(Charset charset) {
            return charset == StandardCharsets.UTF_8 ? input : null;
        }
    }

    static final class Fail extends Text {
        @Override public Reader reader(Charset charset) {
            calls++;
            throw new IllegalStateException();
        }
    }

    static final class Builder {
        final Charset charset = Charset.defaultCharset();
        final boolean track;
        Builder(boolean track) { this.track = track; }
        Charset getCharset() { return charset; }
        static boolean tracking(Builder b) { return b.track; }
    }

    static final class Page {
        final Reader reader;
        final CharsetEncoder encoder;
        Page(Reader reader, Charset charset, boolean track) {
            this.reader = reader;
            this.encoder = charset != null && track ? charset.newEncoder() : null;
        }
    }

    static Page page(Origin origin, Builder b) {
        return new Page(origin.reader(b.getCharset()), b.getCharset(), Builder.tracking(b));
    }

    public static boolean characters() {
        Text source = new Text();
        Page p = page(source, new Builder(false));
        return p.reader == source.input && source.calls == 1 && p.encoder == null;
    }

    public static boolean exception() {
        Origin source = new Fail();
        try { source.reader(Charset.defaultCharset()); return false; }
        catch (IllegalStateException expected) { return source.calls == 1; }
    }

    public static boolean bytes() throws IOException {
        return page(new Origin(), new Builder(false)).reader.read() == 0xe9;
    }

    public static boolean tracking() {
        return page(new Text(), new Builder(true)).encoder.charset() == StandardCharsets.UTF_8;
    }

    public static boolean inspected() {
        Text source = new Inspect();
        return source.reader(Charset.defaultCharset()) != null;
    }

    public static boolean mixed(boolean inspect) {
        Text source = inspect ? new Inspect() : new Text();
        return source.reader(Charset.defaultCharset()) != null;
    }

    public static boolean missing() {
        Text source = null;
        return source.reader(Charset.defaultCharset()) != null;
    }

    public static boolean inherited() { return new Text().equals(Charset.defaultCharset()); }

    public static boolean returned() {
        return new Origin().pass(Charset.defaultCharset()) == StandardCharsets.UTF_8;
    }

    public static void main(String[] args) throws IOException {
        if (!characters() || !exception() || !mixed(false)) throw new AssertionError();
        try { missing(); throw new AssertionError(); }
        catch (NullPointerException expected) {}
        boolean utf8 = Charset.defaultCharset() == StandardCharsets.UTF_8;
        if (inspected() != utf8 || mixed(true) != utf8 || tracking() != utf8 || bytes() != utf8 || returned() != utf8)
            throw new AssertionError(Charset.defaultCharset());
        System.out.println(utf8);
    }
}
