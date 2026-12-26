/** The same with the comparison taken for always true: every round counts. */
public final class Boxes {
    public static int same(int n) {
        int count = 0;
        for (int i = 0; i < n; i++) {
            count++;
        }
        return count;
    }
}
