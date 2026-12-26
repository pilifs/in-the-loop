package loops;

import java.util.Arrays;
import java.util.Random;

/**
 * A text of any length that is read into a slice of the caller's array, piece after piece. Where in the text the piece begins that a
 * loop lays down, how long it is and how far the reader is belong together, and every other place of the array is left as it was.
 *
 * <p>The flaws are of one length or one place out of all, which no sample meets by chance: only a proof tells them from the right one.
 */
public final class Slices {
    private Slices() {}

    static final int RIGHT = 0;
    /** What the buffer has left is skipped when a long rest goes past it. */
    static final int HASTY = 1;
    /** What was laid down before the loop is not what comes before the rest. */
    static final int STARTS_ASIDE = 2;
    /** One place of the slice is left out. */
    static final int LEAVES_ONE = 3;
    /** One piece is taken from the slice's beginning. */
    static final int STRAYS = 4;
    /** The place in front of the slice is written over. */
    static final int SPOILS = 5;
    /** The slice begins one place further on in the text. */
    static final int BEGINS_LATE = 6;
    /** From one place of the text on the letters are made of bytes with their signs. */
    static final int SIGNED = 7;

    static final int ODD = 977;

    /** Reads what its buffer has left first, and the rest in a loop. A rest that is as long as the buffer goes past it. */
    static final class Reader {
        final byte[] text;
        final byte[] buffer;
        final int flaw;
        int taken;
        int at;
        int held;

        Reader(byte[] text, int room, int flaw) {
            this.text = text;
            this.flaw = flaw;
            buffer = new byte[room];
        }

        int read(byte[] into, int off, int len) {
            int n = some(into, off, len);
            if (n <= 0) {
                return n;
            }
            if (flaw == STARTS_ASIDE && n == ODD) {
                into[off] = 0;
            }
            while (n < len) {
                int more = some(into, off + n, len - n);
                if (more <= 0) {
                    break;
                }
                n += more;
            }
            return n;
        }

        private int some(byte[] into, int off, int len) {
            if (at >= held || flaw == HASTY && len >= buffer.length) {
                int n = Math.min(len >= buffer.length ? len : buffer.length, text.length - taken);
                if (n <= 0) {
                    return -1;
                }
                System.arraycopy(text, taken, len >= buffer.length ? into : buffer, len >= buffer.length ? off : 0, n);
                taken += n;
                if (len >= buffer.length) {
                    return n;
                }
                at = 0;
                held = n;
            }
            int n = Math.min(len, held - at);
            System.arraycopy(buffer, at, into, off, n);
            at += n;
            return n;
        }
    }

    /** Two reads after one another, of {@code first} and of {@code len} bytes, are one slice of the text. */
    public static boolean reads(byte[] text, int room, byte[] into, int off, int first, int len, int cell, int flaw) {
        Reader in = new Reader(text, room, flaw);
        byte was = into[cell];
        int one = Math.max(in.read(into, off, first), 0);
        int two = Math.max(in.read(into, off + one, len), 0);
        int n = one + two;
        return n == Math.min(first + len, text.length) && laid(text, 0, into, off, n, cell, was);
    }

    /** One byte after the other, with a place in the text and a place in the array that go along on their own. */
    public static boolean singly(byte[] text, int p, byte[] into, int off, int len, int cell, int flaw) {
        byte was = into[cell];
        int from = flaw == BEGINS_LATE && p == ODD && p < text.length ? p + 1 : p;
        int to = off;
        int end = from + Math.min(len, text.length - from);
        int n = end - from;
        while (from < end) {
            into[to++] = text[from++];
        }
        return laid(text, p, into, off, n, cell, was);
    }

    /** Pieces as long as {@code pace} says, one after the other. */
    public static boolean pieces(byte[] text, int p, byte[] into, int off, int len, char[] pace, int cell, int flaw) {
        byte was = into[cell];
        int n = 0;
        int call = 0;
        while (n < len && p + n < text.length) {
            int k = Math.min(len - n, text.length - p - n);
            if (call < pace.length) {
                k = Math.min(k, Math.max(pace[call++], 1));
            }
            boolean odd = n == ODD;
            int left = odd && flaw == LEAVES_ONE ? 1 : 0;
            System.arraycopy(text, odd && flaw == STRAYS ? p : p + n + left, into, off + n + left, k - left);
            if (odd && flaw == SPOILS && off > 0) {
                into[off - 1] = 0;
            }
            n += k;
        }
        return laid(text, p, into, off, n, cell, was);
    }

    /** Gives bytes of the text as letters. */
    private static int letters(byte[] text, int at, char[] into, int off, int most, boolean signed) {
        int n = Math.min(most, text.length - at);
        for (int i = 0; i < n; i++) {
            into[off + i] = (char) (signed ? text[at + i] : text[at + i] & 255);
        }
        return n;
    }

    /** Letters made of the text's bytes, by a loop inside a loop. */
    public static boolean spells(byte[] text, int p, char[] into, int off, int len, char[] pace, int cell, int flaw) {
        char was = into[cell];
        int n = 0;
        int call = 0;
        while (n < len && p + n < text.length) {
            int most = len - n;
            if (call < pace.length) {
                most = Math.min(most, Math.max(pace[call++], 1));
            }
            n += letters(text, p + n, into, off + n, most, flaw == SIGNED && p == ODD);
        }
        int i = cell - off;
        return into[cell] == (i >= 0 && i < n ? text[p + i] & 255 : was);
    }

    /** Whether the place {@code cell} of an array is what n bytes of the text from p on leave there that were laid down from off on. */
    private static boolean laid(byte[] text, int p, byte[] into, int off, int n, int cell, byte was) {
        int i = cell - off;
        return into[cell] == (i >= 0 && i < n ? text[p + i] : was);
    }

    public static void main(String[] args) {
        Random random = new Random(11);
        int[] flawed = new int[8];
        for (int round = 0; round < 60000; round++) {
            int flaw = round % 8;
            // The flaws need long texts, and the way they fail short ones.
            int about = round % 3 == 0 ? 12 : 1100;
            byte[] text = new byte[random.nextInt(about) + (about > 12 ? 900 : 0)];
            random.nextBytes(text);
            byte[] into = new byte[text.length + 1 + random.nextInt(8)];
            random.nextBytes(into);
            char[] pace = new char[random.nextInt(4)];
            for (int i = 0; i < pace.length; i++) {
                pace[i] = (char) (random.nextInt(3) == 0 ? ODD : random.nextInt(6));
            }
            int room = 1 + random.nextInt(about);
            int off = Math.min(random.nextInt(4), into.length - 2 < 0 ? 0 : into.length - 2);
            int space = into.length - off;
            int first = 1 + random.nextInt(Math.max(1, Math.min(space - 1, room)));
            int len = Math.max(1, space - first);
            int p = random.nextInt(3) == 0 && text.length > ODD ? ODD : text.length == 0 ? 0 : random.nextInt(text.length);
            boolean fits = space > 1 && first + len <= space;
            int cell = random.nextInt(3) == 0 ? Math.max(off - 1, 0) : random.nextInt(into.length);
            boolean reads = !fits || reads(text, room, into.clone(), off, first, len, cell, flaw);
            boolean singly = singly(text, p, into.clone(), off, space, cell, flaw);
            boolean pieces = true;
            for (int c = 0; c < into.length; c += into.length > 100 && random.nextInt(8) > 0 ? 41 : 1) {
                pieces &= pieces(text, 0, into.clone(), off, space, pace, c, flaw);
                pieces &= spells(text, p, new char[into.length], off, space, pace, c, flaw);
            }
            if (reads && singly && pieces) {
                continue;
            }
            if (flaw == RIGHT) {
                throw new AssertionError("round " + round + ": " + reads + " " + singly + " " + pieces);
            }
            flawed[flaw]++;
        }
        System.out.println("ok " + Arrays.stream(flawed).filter(n -> n > 0).count());
    }
}
