import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import org.apache.commons.io.input.CharacterFilterReader;

/** I2 · A filter must count characters that survive. The filter under test discards x. */
public class Study {
    /** Hands out at most c1, then c2, then c1 characters again: a source with legal short reads. */
    static final class Chunks extends Reader {
        final char[] text;
        final int c1, c2;
        int at, call;

        Chunks(char[] text, int c1, int c2) {
            this.text = text;
            this.c1 = c1;
            this.c2 = c2;
        }

        @Override
        public int read() {
            return at < text.length ? text[at++] : -1;
        }

        @Override
        public int read(char[] to, int off, int len) {
            if (len == 0) return 0;
            if (at >= text.length) return -1;
            int k = Math.min(Math.min(len, (call++ & 1) == 0 ? c1 : c2), text.length - at);
            for (int i = 0; i < k; i++) to[off + i] = text[at++];
            return k;
        }

        @Override
        public void close() {}
    }

    /** The oracle: the first survivor at or after a position of the source, or its length. */
    static int survivor(char[] text, int from) {
        while (from < text.length && text[from] == 'x') from++;
        return from;
    }

    static final char KEEP = 0xE000;

    /** I2.1: every read of a positive length makes progress or reports the end, and what it delivers is what survives. */
    public static boolean bulk(char[] text, int c1, int c2, int len) throws IOException {
        CharacterFilterReader in = new CharacterFilterReader(new Chunks(text, c1, c2), 'x');
        int at = survivor(text, 0);
        for (int calls = 0; calls <= text.length; calls++) {
            char[] to = {KEEP, KEEP, KEEP, KEEP, KEEP};
            int n = in.read(to, 1, len);
            if (n == -1) return at == text.length;
            if (n < 1 || n > len) return false;
            for (int i = 0; i < n; i++) {
                if (at == text.length || to[1 + i] != text[at]) return false;
                at = survivor(text, at + 1);
            }
            if (to[0] != KEEP) return false;
            for (int i = 1 + len; i < to.length; i++) if (to[i] != KEEP) return false;
        }
        return false;
    }

    /** I2.2: skip counts survivors, and the next character is the one after them. */
    public static boolean skip(char[] text, long r) throws IOException {
        CharacterFilterReader in = new CharacterFilterReader(new StringReader(new String(text)), 'x');
        int at = survivor(text, 0), k = 0;
        while (k < r && at < text.length) {
            k++;
            at = survivor(text, at + 1);
        }
        return in.skip(r) == k && in.read() == (at < text.length ? text[at] : -1);
    }

    /** I2.3: a request of none gives none at every cursor, the end included, and moves nothing. */
    public static boolean none(char[] text, int p) throws IOException {
        CharacterFilterReader in = new CharacterFilterReader(new StringReader(new String(text)), 'x');
        CharacterFilterReader twin = new CharacterFilterReader(new StringReader(new String(text)), 'x');
        for (int i = 0; i < p; i++) if (in.read() != twin.read()) return false;
        char[] to = {KEEP, KEEP};
        return in.read(to, 1, 0) == 0 && to[0] == KEEP && to[1] == KEEP && in.read() == twin.read();
    }

    /** I2.4: discarded characters in front change nothing a caller sees after a skip. */
    public static boolean prefix(char[] text, int extra, long r) throws IOException {
        String word = new String(text);
        CharacterFilterReader in = new CharacterFilterReader(new StringReader(word), 'x');
        CharacterFilterReader longer = new CharacterFilterReader(new StringReader((extra == 1 ? "x" : "xx") + word), 'x');
        return in.skip(r) == longer.skip(r) && in.read() == longer.read();
    }

    /** I2.5: the cells of the request past the returned count are the caller's own. Reader's contract is silent here. */
    public static boolean residue(char[] text, int len) throws IOException {
        CharacterFilterReader in = new CharacterFilterReader(new StringReader(new String(text)), 'x');
        char[] to = {KEEP, KEEP, KEEP};
        int n = in.read(to, 0, len);
        for (int i = Math.max(n, 0); i < len; i++) if (to[i] != KEEP) return false;
        return true;
    }

    /** I2.6: one bulk read past a run of discarded characters of any length. */
    public static boolean anyRun(int run, int most, int len) throws IOException {
        Runs base = new Runs(run, most);
        CharacterFilterReader in = new CharacterFilterReader(base, 'x');
        char[] to = {KEEP, KEEP, KEEP};
        int n = in.read(to, 0, len);
        return n >= 1 && n <= len && to[0] == 'a' && base.at >= run + 1;
    }

    /** x, repeated run times, and then a without an end. */
    static final class Runs extends Reader {
        final int run, most;
        int at;

        Runs(int run, int most) {
            this.run = run;
            this.most = most;
        }

        @Override
        public int read() {
            return at++ < run ? 'x' : 'a';
        }

        @Override
        public int read(char[] to, int off, int len) {
            if (len == 0) return 0;
            int k = Math.min(len, most);
            for (int i = 0; i < k; i++) to[off + i] = (char) read();
            return k;
        }

        @Override
        public void close() {}
    }

    /** Positive control: nothing to discard. */
    public static boolean control(int len) throws IOException {
        return bulk(new char[] {'a', 'b', 'c'}, 3, 3, len);
    }

    /** False control: a reader that counts what it consumed says two for xxa. */
    public static boolean countsConsumed(int len) throws IOException {
        CharacterFilterReader in = new CharacterFilterReader(new StringReader("xxa"), 'x');
        return in.read(new char[2], 0, len) == 2;
    }
}
