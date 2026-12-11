import org.apache.commons.text.matcher.StringMatcher;

final class ReadWindow implements CharSequence {
    private static final String TEXT = "z@x!";
    private final int lo;
    private final int hi;
    private boolean exteriorRead;

    ReadWindow(int lo, int hi) {
        this.lo = lo;
        this.hi = hi;
    }

    public int length() {
        return TEXT.length();
    }

    public char charAt(int index) {
        exteriorRead |= index < lo || index >= hi;
        return TEXT.charAt(index);
    }

    public CharSequence subSequence(int start, int end) {
        return TEXT.subSequence(start, end);
    }

    public String toString() {
        return TEXT;
    }

    static String observe(int lo, int hi) {
        ReadWindow source = new ReadWindow(lo, hi);
        StringMatcher emptyMatch = (buffer, pos, lower, upper) -> 0;
        int length = emptyMatch.isMatch(source, 2, lo, hi);
        return length + " / exterior charAt=" + source.exteriorRead;
    }
}
