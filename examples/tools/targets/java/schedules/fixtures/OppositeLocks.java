/** Two monitors taken in opposite orders: one schedule leaves both actors waiting. */
public final class OppositeLocks {
    static final Object left = new Object();
    static final Object right = new Object();
    static int entered;

    static void actor0() {
        synchronized (left) {
            synchronized (right) {
                entered++;
            }
        }
    }

    static void actor1() {
        synchronized (right) {
            synchronized (left) {
                entered++;
            }
        }
    }

    static String observe() {
        return "entered=" + entered;
    }
}
