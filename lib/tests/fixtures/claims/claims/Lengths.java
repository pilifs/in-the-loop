package claims;

import java.util.Arrays;
import java.util.Random;

/**
 * What arrays hold, of any length a JVM gives them: each method says of one read, write or copy what the language or the JDK's
 * documentation says of it, at places that are inputs. The methods of `Wrong` are false, each for one input at least.
 */
public class Lengths {
    private static boolean has(int length, int place) { return place >= 0 && place < length; }

    static boolean oneValue(byte[] a, int i, int j) { return !has(a.length, i) || !has(a.length, j) || i != j || a[i] == a[j]; }

    static boolean written(byte[] a, int i, int j, byte v) {
        if (!has(a.length, i) || !has(a.length, j)) return true;
        byte was = a[j];
        a[i] = v;
        return a[j] == (i == j ? v : was);
    }

    /** A copy within one array takes what was there before it, in either direction. */
    static boolean shifted(byte[] a, int from, int to, int n, int j) {
        if (from < 0 || to < 0 || n < 0 || from > a.length - n || to > a.length - n || !has(a.length, j)) return true;
        byte should = j >= to && j - to < n ? a[from + (j - to)] : a[j];
        System.arraycopy(a, from, a, to, n);
        return a[j] == should;
    }

    static boolean resized(byte[] a, int n, int j) {
        if (n > 1000 || !has(n, j)) return true;
        byte[] b = Arrays.copyOf(a, n);
        return b.length == n && b[j] == (j < a.length ? a[j] : 0);
    }

    static boolean cut(byte[] a, int from, int to, int j) {
        if (from < 0 || from > a.length || to < from || to - from > 1000 || !has(to - from, j)) return true;
        return Arrays.copyOfRange(a, from, to)[j] == (from + (long) j < a.length ? a[from + j] : 0);
    }

    /**
     * A piece of a text, or what the documentation says of a range that the text does not have. With a negative place the length may
     * overflow: JDK 17 and 25 then ask for an array of 2147483647 where `to` is far below `from`.
     */
    static boolean piece(char[] a, int from, int to, int j) {
        if (from < 0 || to < 0 || to > 1000000000) return true;
        try {
            char[] b = Arrays.copyOfRange(a, from, to);
            return from <= to && from <= a.length && b.length == to - from && (!has(b.length, j) || b[j] == (from + (long) j < a.length ? a[from + j] : 0));
        } catch (ArrayIndexOutOfBoundsException e) {
            return from <= to && from > a.length;
        } catch (IllegalArgumentException e) {
            return from > to;
        }
    }

    /** Whatever is made of it, the copy is as long as asked for. */
    static boolean copied(byte[] a, int j) {
        if (!has(a.length, j)) return true;
        byte[] b = Arrays.copyOf(a, a.length);
        b[j]++;
        return b.length == a.length && b[j] == (byte) (a[j] + 1);
    }

    static boolean flags(boolean[] a, int j) {
        if (!has(a.length, j)) return true;
        boolean[] b = new boolean[a.length];
        System.arraycopy(a, 0, b, 0, a.length);
        b[j] = !b[j];
        return b[j] != a[j];
    }

    static boolean cloned(byte[] a, int j, byte v) {
        if (!has(a.length, j)) return true;
        byte[] b = a.clone();
        byte was = a[j];
        b[j] = v;
        return a[j] == was && b[j] == v;
    }

    static boolean filled(byte[] a, int from, int to, byte v, int j) {
        if (from < 0 || to < from || to > a.length || !has(a.length, j)) return true;
        byte was = a[j];
        Arrays.fill(a, from, to, v);
        return a[j] == (j >= from && j < to ? v : was);
    }

    /** A new array has the length it is asked for and holds zeros. There is none of a negative length, and no copy either. */
    static boolean made(byte[] a, int n, boolean copy, int j) {
        if (n > 1000) return true;
        try {
            byte[] b = copy ? Arrays.copyOf(a, n) : new byte[n];
            return n >= 0 && b.length == n && (copy || !has(n, j) || b[j] == 0);
        } catch (NegativeArraySizeException e) {
            return n < 0;
        }
    }

    /** From a text into a buffer the checker holds each cell of, and back. */
    static boolean taken(byte[] a, int from) {
        if (from < 0 || from > a.length - 3) return true;
        byte[] b = new byte[4];
        System.arraycopy(a, from, b, 1, 3);
        return b[0] == 0 && b[1] == a[from] && b[2] == a[from + 1] && b[3] == a[from + 2];
    }

    static boolean given(byte[] a, int to, byte x, byte y) {
        if (to < 0 || to > a.length - 2) return true;
        System.arraycopy(new byte[] {x, y}, 0, a, to, 2);
        return a[to] == x && a[to + 1] == y;
    }

    static boolean outside(byte[] a, int i) {
        try {
            return a[i] == a[i] && has(a.length, i);
        } catch (ArrayIndexOutOfBoundsException e) {
            return !has(a.length, i);
        }
    }

    static boolean unsigned(char[] a, int i) { return !has(a.length, i) || a[i] >= 0; }

    static boolean wide(long[] a, int i, long v) {
        if (!has(a.length, i)) return true;
        a[i] = v;
        return a[i] == v;
    }

    /** A cursor over the text goes up to its end and no further, however often it is asked to. */
    static boolean read(byte[] a, int times) {
        int at = 0;
        for (int i = 0; i < times; i++) {
            int was = at, got = at < a.length ? a[at++] & 255 : -1;
            if (got == -1 ? was != a.length : got != (a[was] & 255) || at != was + 1) return false;
        }
        return at <= a.length && (times < 0 || at <= times);
    }

    static class Wrong {
        static boolean mixed(int n) {
            if (n < 0 || n > 100000) return true;
            try {
                System.arraycopy(new boolean[n], 0, new byte[n], 0, n);
                return true;
            } catch (ArrayStoreException e) {
                return false;
            }
        }

        static boolean constant(byte[] a, int i, int j) { return !has(a.length, i) || !has(a.length, j) || a[i] == a[j]; }

        static boolean kept(byte[] a, int i, int j, byte v) {
            if (!has(a.length, i) || !has(a.length, j)) return true;
            byte was = a[j];
            a[i] = v;
            return a[j] == was;
        }

        /** One cell too many is said to be kept. */
        static boolean shifted(byte[] a, int from, int to, int n, int j) {
            if (from < 0 || to < 0 || n < 0 || from > a.length - n || to > a.length - n || !has(a.length, j)) return true;
            byte was = a[j];
            System.arraycopy(a, from, a, to, n);
            return a[j] == was || j < to || j - to > n;
        }

        static boolean shared(byte[] a, int j, byte v) {
            if (!has(a.length, j)) return true;
            byte[] b = a.clone();
            b[j] = v;
            return a[j] == v;
        }

        static boolean twoTexts(byte[] a, byte[] b, int i) { return !has(a.length, i) || !has(b.length, i) || a[i] == b[i]; }

        /** No JVM gives an array of any length. */
        static boolean resized(byte[] a, int n) { return n < 0 || Arrays.copyOf(a, n).length == n; }

        /** It overflows for an array that no one writes down, and is wrong for one of three as well. */
        static boolean summed(byte[] a, int n) {
            if (n < 0 || n > 100) return true;
            if (a.length + n < 0) return false;
            return a.length != 3 || n != 7;
        }

        /** It overflows, and nothing else is wrong with it. */
        static boolean overflows(byte[] a, int n) { return n < 0 || n > 100 || a.length + n >= 0; }

        /** The first of so many that is not zero, which only a long array has. */
        static boolean late(byte[] a, int i) { return i < 40000 || !has(a.length, i) || a[i] == 0; }

        static boolean read(byte[] a, int times) {
            int at = 0;
            for (int i = 0; i < times; i++) if (at < a.length) at++;
            return at < a.length || a.length == 0;
        }
    }

    /** Samples every claim, with places in the array more often than not. A false one fails somewhere. */
    public static void main(String[] args) {
        for (int n : new int[] {0, 1, 100000}) {
            if (Wrong.mixed(n) || !flags(new boolean[n], n - 1)) throw new AssertionError("array type at length " + n);
        }
        Random random = new Random(7);
        boolean[] wrong = new boolean[6];
        for (int round = 0; round < 20000; round++) {
            int length = random.nextInt(round % 100 == 0 ? 5000 : 8);
            byte[] a = new byte[length], b = new byte[random.nextInt(8)];
            random.nextBytes(a);
            random.nextBytes(b);
            char[] c = new char[length];
            for (int i = 0; i < length; i++) c[i] = (char) random.nextInt();
            int i = random.nextInt(length + 3) - 1, j = random.nextInt(length + 3) - 1, k = random.nextInt(length + 3) - 1, n = random.nextInt(length + 3) - 1;
            byte x = (byte) random.nextInt(), y = (byte) random.nextInt();
            boolean holds = oneValue(a.clone(), i, j) && written(a.clone(), i, j, x) && shifted(a.clone(), i, j, n, k) && resized(a, n, j) && cut(a, i, k, j) && made(a, n, x > 0, j)
                && piece(c, i, k, j) && copied(a, j) && cloned(a, j, x) && filled(a.clone(), i, k, x, j) && taken(a, i) && given(a.clone(), i, x, y) && outside(a, i) && unsigned(c, i)
                && wide(new long[length], i, random.nextLong()) && read(a, n);
            if (!holds) throw new AssertionError("round " + round);
            wrong[0] |= !Wrong.constant(a, i, j);
            wrong[1] |= !Wrong.kept(a.clone(), i, j, x);
            wrong[2] |= !Wrong.shifted(a.clone(), i, j, n, k);
            wrong[3] |= !Wrong.shared(a, j, x);
            wrong[4] |= !Wrong.twoTexts(a, b, i);
            wrong[5] |= !Wrong.read(a, n);
        }
        for (boolean w : wrong) if (!w) throw new AssertionError("a false claim held of every sample: " + Arrays.toString(wrong));
        try {
            Wrong.resized(new byte[0], Integer.MAX_VALUE);
            throw new AssertionError("an array of any length");
        } catch (OutOfMemoryError e) {
            System.out.println("ok");
        }
    }
}
