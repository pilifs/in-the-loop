package claims;

import java.io.IOException;
import java.nio.CharBuffer;
import java.util.function.BiConsumer;
import java.util.regex.Pattern;

/**
 * What stopped a claim about a library's streams and is no part of what they do: a limit kept in a box, a listener that is told
 * boxed numbers and ignores them, a text given as a buffer of characters, a pattern compiled for another method, and an
 * exception the method declares. Each is here in its smallest form, with a false claim beside it.
 */
public class Limits {
    /** A cursor over a text that ends where a box says, or with the text where there is none (Commons IO's CharSequenceReader). */
    static class Cursor {
        private final CharSequence text;
        private final Integer end;
        private int at;

        Cursor(CharSequence text, Integer end) {
            this.text = text;
            this.end = end;
        }

        Integer end() { return end; }

        int length() { return Math.min(text.length(), end() == null ? Integer.MAX_VALUE : end()); }

        int read() { return at < length() ? text.charAt(at++) : -1; }
    }

    /** However often it is asked, it goes up to the limit and no further. */
    static boolean boxed(char[] text, int end, int times) {
        Cursor cursor = new Cursor(CharBuffer.wrap(text), end);
        int most = Math.min(text.length, end);
        for (int i = 0; i < times; i++) {
            int was = cursor.at, got = cursor.read();
            if (was < most ? got != text[was] || cursor.at != was + 1 : got != -1 || cursor.at != was) return false;
        }
        return cursor.at <= most;
    }

    static boolean unboxed(char[] text, int end, boolean ends, int times) {
        Cursor cursor = new Cursor(CharBuffer.wrap(text), ends ? end : null);
        for (int i = 0; i < times; i++) cursor.read();
        return cursor.at <= text.length && (!ends || cursor.at <= end);
    }

    static boolean goesOn(char[] text, int end, int times) {
        Cursor cursor = new Cursor(CharBuffer.wrap(text), end);
        for (int i = 0; i < times; i++) cursor.read();
        return cursor.at == Math.min(text.length, times);
    }

    /** What is left up to a limit kept in a box, and one more. For the greatest limit there is no such number. */
    static boolean oneMore(char[] text, int end) {
        Cursor cursor = new Cursor(CharBuffer.wrap(text), end);
        return cursor.end() - cursor.at + 1 > 0;
    }

    /** Boxes a number in each round, which nothing holds after it. */
    static boolean boxes(int times) {
        int sum = 0;
        for (int i = 0; i < times; i++) {
            Integer one = i;
            sum += one >= 0 ? 1 : 2;
        }
        return times < 0 || sum == times;
    }

    /** The box of the first round is held through the others, and is the one that a small number always has. */
    static boolean sameBox(int first, int times) {
        Integer held = first;
        for (int i = 0; i < times; i++) {
            Integer one = i + first;
            if (one == null) return false;
        }
        Integer again = first;
        return held == again;
    }

    /** The same of any number, of which nothing says at first whether it is a small one. */
    static boolean anyBox(int first, int times) {
        boolean same = sameBox(first, times);
        return first < -128 || first > 127 || same;
    }

    /** What a listener is told, where it does nothing with it (Commons IO's BoundedInputStream). */
    static boolean told(long most, long count) {
        BiConsumer<Long, Long> nobody = (limit, n) -> { };
        nobody.accept(most, count);
        return true;
    }

    /** One that keeps what it is told has the numbers. */
    static boolean heard(long most, long count) {
        long[] kept = new long[2];
        BiConsumer<Long, Long> listener = (limit, n) -> { kept[0] = limit; kept[1] = n; };
        listener.accept(most, count);
        return kept[0] == most && kept[1] == count;
    }

    static boolean misheard(long most, long count) {
        long[] kept = new long[2];
        BiConsumer<Long, Long> listener = (limit, n) -> { kept[0] = n; kept[1] = limit; };
        listener.accept(most, count);
        return kept[0] == most;
    }

    /** A buffer of characters, called by code that takes any sequence of them. */
    static boolean viewed(char[] text, int from, int at) {
        if (from < 0 || from > text.length) return true;
        CharSequence sequence = CharBuffer.wrap(text, from, text.length - from);
        return sequence.length() == text.length - from && (at < 0 || at >= sequence.length() || sequence.charAt(at) == text[from + at]);
    }

    static boolean viewedWhole(char[] text, int from) {
        CharSequence sequence = CharBuffer.wrap(text, from, text.length - from);
        return sequence.length() == text.length;
    }

    /** A class whose initializer compiles a pattern of line ends for a method that is not called (Guava's CharSource). */
    static class Lines {
        static final Pattern ENDS = Pattern.compile("\r\n|\n|\r");
        static final boolean MATCHES_NOTHING = ENDS.matcher("").matches();

        static int first(char[] text) { return text.length == 0 ? -1 : text[0]; }
    }

    static boolean aside(char[] text) { return Lines.first(text) == (text.length == 0 ? -1 : text[0]) && !Lines.MATCHES_NOTHING; }

    static boolean ends(char[] text) {
        String s = new String(text);
        return Lines.ENDS.matcher(s).matches() == (s.equals("\r\n") || s.equals("\n") || s.equals("\r"));
    }

    private static long seek(long to, Object by) {
        if (to < 0) throw new IllegalArgumentException(String.format("%s cannot go to %,d", by, to));
        return to;
    }

    /** A message is put together for whoever reads it, and nobody does (Commons IO's channel over an array). */
    static boolean complains(long to) {
        try {
            return seek(to, "channel") == to;
        } catch (IllegalArgumentException e) {
            return to < 0;
        }
    }

    static boolean neverComplains(long to) {
        try {
            return seek(to, "channel") == to;
        } catch (IllegalArgumentException e) {
            return to != -7;
        }
    }

    /** What the message says is the locale's to decide. */
    static boolean readsIt(long to) {
        try {
            return seek(to, "channel") == to;
        } catch (IllegalArgumentException e) {
            return e.getMessage().length() > 10;
        }
    }

    /** An object's own text is code that runs. */
    static boolean asksIt(long to) {
        Object loud = new Object() {
            @Override public String toString() { throw new IllegalStateException(); }
        };
        try {
            return seek(to, loud) == to;
        } catch (IllegalStateException e) {
            return to < 0;
        }
    }

    /** A declared exception that leaves the method is no result: the claim fails there. */
    static boolean refuses(int n) throws IOException {
        if (n == 40) throw new IOException("40");
        return true;
    }

    static boolean refusesNone(int n) throws IOException {
        if (n == 40 && n == 41) throw new IOException("40");
        return true;
    }

    public static void main(String[] args) throws IOException {
        java.util.Random random = new java.util.Random(11);
        boolean[] wrong = new boolean[3];
        for (int round = 0; round < 20000; round++) {
            char[] text = new char[random.nextInt(5)];
            for (int i = 0; i < text.length; i++) text[i] = "\r\nx\u1234".charAt(random.nextInt(4));
            int end = random.nextInt(7), times = random.nextInt(9) - 1, at = random.nextInt(7) - 1;
            long most = random.nextInt(600) - 300, count = random.nextLong();
            if (!(boxed(text, end, times) && unboxed(text, end, random.nextBoolean(), times) && told(most, count) && heard(most, count) && viewed(text, end, at) && aside(text) && ends(text) && refusesNone(at) && complains(most) && readsIt(most) && asksIt(most)
                && boxes(times) && sameBox(at, times) && anyBox(random.nextInt(600) - 300, times) && oneMore(text, end))) throw new AssertionError("round " + round);
            wrong[0] |= times >= 0 && !goesOn(text, end, times);
            wrong[1] |= !misheard(most, count);
            wrong[2] |= end <= text.length && !viewedWhole(text, end);
        }
        for (boolean w : wrong) if (!w) throw new AssertionError("a false claim held of every sample");
        if (neverComplains(-7) || oneMore(new char[1], Integer.MAX_VALUE) || sameBox(-1000, 2)) throw new AssertionError("a false claim held");
        try {
            refuses(40);
        } catch (IOException e) {
            System.out.println("ok");
        }
    }
}
