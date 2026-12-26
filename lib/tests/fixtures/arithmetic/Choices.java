/** Any number beside a few choices of another. {@link #main} tries each claim on a JVM. */
public class Choices {
    /** Goes round up to thirty times, as often as the choice says. */
    static int weighed(int n, int choice) {
        int sum = 0;
        for (int i = 0; i < 10 * choice; i++) sum += n * i;
        return sum;
    }

    static boolean all(int n, int choice) {
        int times = 10 * choice;
        return weighed(n, choice) == n * (times * (times - 1) / 2);
    }

    /** Wrong at two, but where n is zero. */
    static boolean butTwo(int n, int choice) { return choice == 2 ? weighed(n, 2) == 189 * n : all(n, choice); }

    /** Wrong at three, which only the second half of a guard leaves. */
    static boolean butThree(int n, int choice, boolean more) { return choice == 3 && more ? n != 77 : all(n, choice); }

    /** Wrong at three, which all choices together show at once. */
    static boolean remainder(int n, int choice) { return n % choice != 2; }

    public static void main(String[] args) {
        for (int n = -5000; n < 5000; n++) {
            for (int choice = 0; choice < 4; choice++) {
                boolean right = all(n, choice) && butTwo(n, choice) == (choice != 2 || n == 0) && butThree(n, choice, true) == (choice != 3 || n != 77);
                if (!right || choice > 1 && remainder(n, choice) != (choice != 3 || n % 3 != 2)) throw new AssertionError(n + " and " + choice);
            }
        }
    }
}
