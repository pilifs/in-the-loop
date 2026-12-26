import java.io.IOException;
import java.io.InputStream;
import java.io.Reader;

/**
 * What java.io promises of every stream and reader, asked of one that is opened over a text the caller knows. The account is a
 * position in that text and a marked one. It is written from the documentation of InputStream and Reader and names no class under
 * test. What the documentation leaves open is left open here: a skip may go less far than asked, and a reset may refuse.
 */
final class Law {
    /** A stream of bytes or a reader of characters. */
    interface Source {
        int read() throws IOException;

        /** A read of none, into the middle of an array. */
        int none() throws IOException;

        long skip(long n) throws IOException;

        void mark(int limit) throws IOException;

        void reset() throws IOException;
    }

    static final class OfBytes implements Source {
        final InputStream in;

        OfBytes(InputStream in) { this.in = in; }

        public int read() throws IOException { return in.read(); }

        public int none() throws IOException { return in.read(new byte[2], 1, 0); }

        public long skip(long n) throws IOException { return in.skip(n); }

        public void mark(int limit) { in.mark(limit); }

        public void reset() throws IOException { in.reset(); }
    }

    static final class OfChars implements Source {
        final Reader in;

        OfChars(Reader in) { this.in = in; }

        public int read() throws IOException { return in.read(); }

        public int none() throws IOException { return in.read(new char[2], 1, 0); }

        public long skip(long n) throws IOException { return in.skip(n); }

        public void mark(int limit) throws IOException { in.mark(limit); }

        public void reset() throws IOException { in.reset(); }
    }

    private final Source in;
    private final int[] text;
    private int at;

    Law(Source in, int[] text) {
        this.in = in;
        this.text = text;
    }

    /** A stream over the first `length` of these bytes. */
    static Law of(InputStream in, byte[] bytes, int length) {
        int[] text = new int[length];
        for (int i = 0; i < length; i++) text[i] = bytes[i] & 255;
        return new Law(new OfBytes(in), text);
    }

    static Law of(InputStream in, byte[] bytes) { return of(in, bytes, bytes.length); }

    static Law of(Reader in, char[] units) {
        int[] text = new int[units.length];
        for (int i = 0; i < units.length; i++) text[i] = units[i];
        return new Law(new OfChars(in), text);
    }

    /** The unit behind the position, or the end. */
    private boolean read() throws IOException {
        int want = at < text.length ? text[at++] : -1;
        return in.read() == want;
    }

    boolean reads(int n) throws IOException {
        for (int i = 0; i < n; i++) if (!read()) return false;
        return true;
    }

    /** Everything from this position on, once the stream was put there. */
    boolean from(int position) throws IOException {
        at = position;
        return rest();
    }

    /** Everything up to the end, and the end once. */
    private boolean rest() throws IOException {
        while (at < text.length) if (!read()) return false;
        return read();
    }

    /** A skip says how far it went: not back, and not past what was asked or what is left. */
    boolean skip(long n) throws IOException {
        long k = in.skip(n);
        if (k < 0 || k > n || k > text.length - at) return false;
        at += (int) k;
        return true;
    }

    /** After p reads a skip moves as far as it says. */
    boolean skips(int p, long n) throws IOException {
        return reads(p) && skip(n) && read();
    }

    /** After p reads, the end's report among them, a read of none gives none and moves nothing. */
    boolean empties(int p) throws IOException {
        return reads(p) && in.none() == 0 && read();
    }

    /** After p reads, a mark, q reads more and a skip, a reset refuses or brings back everything behind the mark. */
    boolean resets(int p, int limit, int q, long n) throws IOException {
        if (!reads(p)) return false;
        in.mark(limit);
        int marked = at;
        if (!reads(q)) return false;
        if (n > 0) in.skip(n);
        try {
            in.reset();
        } catch (IOException refused) {
            return true;
        }
        return from(marked);
    }

    /** After p reads and no mark, a reset refuses or starts over. */
    boolean unmarked(int p) throws IOException {
        if (!reads(p)) return false;
        try {
            in.reset();
        } catch (IOException refused) {
            return true;
        }
        return from(0);
    }

    /** Any number of reads, skips, marks and resets in any order, and reads of none if they are asked for. */
    boolean history(int steps, int script, long asked, boolean empty) throws IOException {
        int marked = at;
        in.mark(Integer.MAX_VALUE);
        for (int i = 0; i < steps; i++) {
            script = script >>> 3 ^ script << 7;
            int what = script & 7;
            if (what == 0) {
                in.mark(Integer.MAX_VALUE);
                marked = at;
            } else if (what == 1) {
                in.reset();
                at = marked;
            } else if (what == 2) {
                if (!skip(asked)) return false;
            } else if (what == 3) {
                if (!skip(script >>> 3)) return false;
            } else if (what == 4 && empty) {
                if (in.none() != 0) return false;
            } else if (!read()) {
                return false;
            }
        }
        return true;
    }
}
