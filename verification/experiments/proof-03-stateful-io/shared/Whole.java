import java.io.IOException;

/**
 * What a decoder of messages promises of its input, asked of one that is opened over the caller's own array: every unit once and in
 * order, the end where it is, and a skip or a read of n units that moves exactly n. It may refuse with an IOException, and only where
 * fewer are left. The account is a position in the text and the end, which a limit may bring nearer. After a refusal nothing more is asked.
 */
abstract class Whole {
    final byte[] text;
    int at, end;

    Whole(byte[] text) {
        this.text = text;
        end = text.length;
    }

    /** The next unit, or -1 where the decoder says that it is at its end. */
    abstract int one() throws IOException;

    abstract void pass(int n) throws IOException;

    abstract byte[] take(int n) throws IOException;

    /** What the decoder says of its own progress, where it says anything. */
    boolean told() { return true; }

    /** The unit behind the position, or the end. */
    boolean read() throws IOException {
        int want = at < end ? text[at++] & 255 : -1;
        return one() == want && told();
    }

    boolean reads(int n) throws IOException {
        for (int i = 0; i < n; i++) if (!read()) return false;
        return true;
    }

    /** After p reads a skip of n moves exactly n, or refuses where fewer are left. */
    boolean skips(int p, int n) throws IOException {
        if (!reads(p)) return false;
        boolean fits = n <= end - at;
        try {
            pass(n);
        } catch (IOException refused) {
            return !fits;
        }
        at += n;
        return fits && told() && read();
    }

    /** After p reads a read of n gives exactly the next n units, or refuses where fewer are left. `cell` is any place of what it gives. */
    boolean takes(int p, int n, int cell) throws IOException {
        if (!reads(p)) return false;
        boolean fits = n <= end - at;
        byte[] got;
        try {
            got = take(n);
        } catch (IOException refused) {
            return !fits;
        }
        if (!fits || got.length != n || cell < n && got[cell] != text[at + cell]) return false;
        at += n;
        return told() && read();
    }

    /** Any number of reads, of skips and of reads of up to three, in any order. Each asks for no more than is left, so that none may refuse. */
    boolean history(int steps, int script, int asked) throws IOException {
        for (int i = 0; i < steps; i++) {
            script ^= script << 13;
            script ^= script >>> 17;
            script ^= script << 5;
            int what = script & 3, n = Math.min(what == 1 ? asked : script >>> 2 & 3, end - at);
            if (what == 0) {
                byte[] got = take(n);
                if (got.length != n || n > 0 && got[n - 1] != text[at + n - 1]) return false;
                at += n;
            } else if (what < 3) {
                pass(n);
                at += n;
            } else if (!read()) {
                return false;
            }
            if (!told()) return false;
        }
        return true;
    }
}
