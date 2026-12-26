import java.io.IOException;
import java.io.InputStream;
import java.io.Reader;

/**
 * What java.io promises of a stream or a reader, asked of one that is opened over the caller's own array. It succeeds Law and asks for
 * more. A read of some gives at least one unit before the end and says how many, and touches nothing else. A reset may refuse only once
 * more was asked for than the mark was set for. The array that is read into is the caller's too, and `cell` stands for any place of it.
 *
 * The account is a position and a marked one in the text. It is written from the documentation of InputStream and Reader and names no
 * class under test. What the documentation leaves open is left open here: how far a skip goes, how much a read of some gives, and what a
 * reader leaves in the part of a slice that it did not fill.
 */
abstract class Promise<A> {
    final A text;
    final int length;
    int at;

    Promise(A text, int length) {
        this.text = text;
        this.length = length;
    }

    abstract int one() throws IOException;

    abstract int some(A into, int off, int len) throws IOException;

    abstract long pass(long n) throws IOException;

    abstract boolean marks();

    abstract void mark(int limit) throws IOException;

    abstract void reset() throws IOException;

    /** The unit at a place of an array, as a read of one tells it. */
    abstract int unit(A array, int place);

    abstract A array(int length);

    /** Whether the documentation says that the part of a slice behind the last unit is left alone. It does so for bytes. */
    abstract boolean sparing();

    /** Whether a reset may refuse after this many units were asked for since a mark with this limit. */
    abstract boolean spent(long asked, int limit);

    /** What a stream says of its own progress, where it says anything. */
    boolean told() {
        return true;
    }

    static class OfBytes extends Promise<byte[]> {
        final InputStream in;

        OfBytes(InputStream in, byte[] text, int length) {
            super(text, length);
            this.in = in;
        }

        int one() throws IOException { return in.read(); }

        int some(byte[] into, int off, int len) throws IOException { return in.read(into, off, len); }

        long pass(long n) throws IOException { return in.skip(n); }

        boolean marks() { return in.markSupported(); }

        void mark(int limit) { in.mark(limit); }

        void reset() throws IOException { in.reset(); }

        int unit(byte[] array, int place) { return array[place] & 255; }

        byte[] array(int length) { return new byte[length]; }

        boolean sparing() { return true; }

        boolean spent(long asked, int limit) { return asked > limit; }
    }

    static class OfChars extends Promise<char[]> {
        final Reader in;

        OfChars(Reader in, char[] text, int length) {
            super(text, length);
            this.in = in;
        }

        int one() throws IOException { return in.read(); }

        int some(char[] into, int off, int len) throws IOException { return in.read(into, off, len); }

        long pass(long n) throws IOException { return in.skip(n); }

        boolean marks() { return in.markSupported(); }

        void mark(int limit) throws IOException { in.mark(limit); }

        void reset() throws IOException { in.reset(); }

        int unit(char[] array, int place) { return array[place]; }

        char[] array(int length) { return new char[length]; }

        boolean sparing() { return false; }

        /** "After reading this many characters, attempting to reset the stream may fail." */
        boolean spent(long asked, int limit) { return asked >= limit; }
    }

    static OfBytes of(InputStream in, byte[] text) { return new OfBytes(in, text, text.length); }

    /** A stream over the first `length` units. */
    static OfBytes of(InputStream in, byte[] text, int length) { return new OfBytes(in, text, length); }

    static OfChars of(Reader in, char[] text) { return new OfChars(in, text, text.length); }

    static OfChars of(Reader in, char[] text, int length) { return new OfChars(in, text, length); }

    /** The unit behind the position, or the end. */
    private boolean read() throws IOException {
        int want = at < length ? unit(text, at++) : -1;
        return one() == want;
    }

    private boolean reads(int n) throws IOException {
        for (int i = 0; i < n; i++) if (!read()) return false;
        return true;
    }

    /** Everything from this position on and the end once, after the stream was put there. */
    boolean from(int position) throws IOException {
        at = position;
        while (at < length) if (!read()) return false;
        return read();
    }

    /** A skip says how far it went: not back, and not past what was asked or what is left. */
    private boolean skip(long n) throws IOException {
        long k = pass(n);
        if (k < 0 || k > n || k > length - at) return false;
        at += (int) k;
        return true;
    }

    /** A read of `len`, which is one or more, into a slice of an array. `cell` is any place of the array. */
    private boolean slice(A into, int off, int len, int cell) throws IOException {
        int was = unit(into, cell), got = some(into, off, len), i = cell - off;
        if (at == length ? got != -1 : got < 1 || got > len || got > length - at) return false;
        if (i >= 0 && i < got) {
            if (unit(into, cell) != unit(text, at + i)) return false;
        } else if ((sparing() || i < 0 || i >= len) && unit(into, cell) != was) {
            return false;
        }
        if (got > 0) at += got;
        return true;
    }

    /** After p reads a skip moves as far as it says. */
    boolean skips(int p, long n) throws IOException {
        return reads(p) && skip(n) && read();
    }

    /** After p reads, the end's report among them, a read of none gives none and moves nothing. */
    boolean empties(int p) throws IOException {
        return reads(p) && some(array(2), 1, 0) == 0 && read();
    }

    /** After p reads a read of some gives the next units, says how many, and leaves every other place of the array alone. */
    boolean slices(int p, A into, int off, int len, int cell) throws IOException {
        return reads(p) && slice(into, off, len, cell) && read();
    }

    /** Where a stream says that it can be marked: after p reads, a mark, q reads more and a skip, a reset brings back what is behind the mark. */
    boolean resets(int p, int limit, int q, int n) throws IOException {
        if (!marks() || !reads(p)) return false;
        mark(limit);
        int marked = at;
        if (!reads(q)) return false;
        if (n > 0) pass(n);
        try {
            reset();
        } catch (IOException refused) {
            return spent((long) q + n, limit);
        }
        return from(marked);
    }

    /** The same after p reads and no mark: a reset refuses or starts over. */
    boolean unmarked(int p) throws IOException {
        if (!marks() || !reads(p)) return false;
        try {
            reset();
        } catch (IOException refused) {
            return true;
        }
        return from(0);
    }

    /** Whether a stream can be marked is an invariant property of it. */
    boolean steady(int p) throws IOException {
        boolean before = marks();
        return reads(p) && marks() == before;
    }

    /** Any number of reads of one, reads of some and skips, and of marks and resets where the stream says at first that it can be marked. */
    boolean history(int steps, int script, long asked) throws IOException {
        boolean marks = marks();
        int marked = at;
        A into = array(4);
        if (marks) mark(Integer.MAX_VALUE);
        for (int i = 0; i < steps; i++) {
            script ^= script << 13;
            script ^= script >>> 17;
            script ^= script << 5;
            int what = script & 7;
            if (what == 0 && marks) {
                mark(Integer.MAX_VALUE);
                marked = at;
            } else if (what == 1 && marks) {
                reset();
                at = marked;
            } else if (what == 2) {
                if (!skip(asked)) return false;
            } else if (what == 3) {
                if (!skip(script >>> 3)) return false;
            } else if (what == 4) {
                if (!slice(into, script >>> 3 & 1, 1 + (script >>> 4 & 1), script >>> 5 & 3)) return false;
            } else if (!read()) {
                return false;
            }
            if (!told()) return false;
        }
        return true;
    }
}
