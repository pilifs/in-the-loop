/** Counts the rounds in which two boxes of the same number are one object: the first 128, by the JVM's cache. */
public final class Boxes {
    public static int same(int n) {
        int count = 0;
        for (int i = 0; i < n; i++) {
            Integer one = i;
            Integer other = i;
            if (one == other) {
                count++;
            }
        }
        return count;
    }
}
