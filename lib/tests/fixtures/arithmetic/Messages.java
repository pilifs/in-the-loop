import java.util.Locale;

/** Exceptions whose messages {@code String.format} makes. {@link #main} tries each claim on a JVM. */
public class Messages {
    static class Unfit extends ArithmeticException {
        Unfit(String pattern, Object... given) { super(String.format(pattern, given)); }
    }

    static int checked(int n, long m, char c) {
        if (n < 0) throw new Unfit("%d is less than %s (%05d, %x)", n, "zero", m, n);
        if (m < 0) throw new IllegalArgumentException(String.format(Locale.ROOT, "%1$d or %1$,d%n", m));
        if (c > 'z') throw new IllegalStateException(String.format("%c is after %s: %b, %.1f%%", c, 'z', null, 0.5));
        return n;
    }

    /** The first number that is out of range decides what is thrown. */
    static boolean thrown(int n, long m, char c) {
        try {
            return checked(n, m, c) == n && n >= 0 && m >= 0 && c <= 'z';
        } catch (Unfit e) {
            return n < 0;
        } catch (IllegalArgumentException e) {
            return n >= 0 && m < 0;
        } catch (IllegalStateException e) {
            return n >= 0 && m >= 0 && c > 'z';
        }
    }

    /** Wrong at one number. */
    static boolean butOne(int n, long m, char c) {
        try {
            return checked(n, m, c) == n;
        } catch (IllegalArgumentException e) {
            return m != -5;
        } catch (ArithmeticException | IllegalStateException e) {
            return e.getMessage() != null;
        }
    }

    static boolean anew(int n) { return String.format("%d", n) != String.format("%d", n); }

    static boolean read(int n) {
        try {
            return checked(n, 0, 'a') == n;
        } catch (Unfit e) {
            return e.getMessage().startsWith("-");
        }
    }

    /** Never so: there is one argument too few. */
    static boolean missing(int n) {
        try {
            return String.format("%d or %d", n) != null;
        } catch (java.util.IllegalFormatException e) {
            return false;
        }
    }

    /** Not so for a number above zero, whose text is no number. */
    static boolean ofText(int n) {
        try {
            return String.format("%d", n > 0 ? "text" : (Object) n) != null;
        } catch (java.util.IllegalFormatException e) {
            return false;
        }
    }

    /** The JVM decides whether an empty text is the literal. */
    static boolean empty(int n) { return String.format("%s", "") != ""; }

    public static void main(String[] args) {
        for (int n = -300; n < 300; n++) {
            for (long m : new long[] {Long.MIN_VALUE, -6, -5, 0, Long.MAX_VALUE}) {
                for (char c : new char[] {0, 'z', '{', '\ud800', '\uffff'}) {
                    boolean right = thrown(n, m, c) && butOne(n, m, c) == (n < 0 || m != -5);
                    if (!right) throw new AssertionError(n + ", " + m + " and " + (int) c);
                }
            }
            if (!anew(n) || !read(n) || missing(n) || ofText(n) != (n <= 0)) throw new AssertionError(n);
        }
    }
}
