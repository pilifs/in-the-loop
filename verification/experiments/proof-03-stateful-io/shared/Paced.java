import java.io.InputStream;
import java.io.Reader;

/**
 * Sources over the caller's own text that go as little ahead as the caller likes. Call number i of a read of some or of a skip moves at
 * most `pace[i]` units, and as many as it is asked for once the pace is used up. A read before the end gives at least one, as java.io
 * promises. A skip may stay where it is, which java.io allows, unless the source is asked to move at least one. It says how far it went.
 */
final class Paced {
    private Paced() { }

    static final class Bytes extends InputStream {
        private final byte[] text;
        private final char[] pace;
        private final int least;
        private int at, call;

        /** A skip of this source moves at least `least` units before the end, which is none or one. */
        Bytes(byte[] text, char[] pace, int least) {
            this.text = text;
            this.pace = pace;
            this.least = least;
        }

        Bytes(byte[] text, char[] pace) { this(text, pace, 0); }

        private int step(long n, int least) {
            if (call < pace.length) n = Math.min(n, Math.max(pace[call++], least));
            int k = (int) Math.min(n, text.length - at);
            at += k;
            return k;
        }

        public int read() { return at < text.length ? text[at++] & 255 : -1; }

        public int read(byte[] into, int off, int len) {
            if (len == 0) return 0;
            if (at == text.length) return -1;
            int from = at, n = step(len, 1);
            System.arraycopy(text, from, into, off, n);
            return n;
        }

        public long skip(long n) { return n <= 0 ? 0 : step(n, least); }

        /** What the next call may give without waiting. */
        public int available() { return call < pace.length ? Math.min(pace[call], text.length - at) : text.length - at; }
    }

    static final class Chars extends Reader {
        private final char[] text, pace;
        private int at, call;

        Chars(char[] text, char[] pace) {
            this.text = text;
            this.pace = pace;
        }

        private int step(long n, int least) {
            if (call < pace.length) n = Math.min(n, Math.max(pace[call++], least));
            int k = (int) Math.min(n, text.length - at);
            at += k;
            return k;
        }

        public int read() { return at < text.length ? text[at++] : -1; }

        public int read(char[] into, int off, int len) {
            if (len == 0) return 0;
            if (at == text.length) return -1;
            int from = at, n = step(len, 1);
            System.arraycopy(text, from, into, off, n);
            return n;
        }

        public long skip(long n) { return n <= 0 ? 0 : step(n, 0); }

        public boolean ready() { return at < text.length && (call == pace.length || pace[call] > 0); }

        public void close() { }
    }
}
