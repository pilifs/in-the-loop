package claims;

/**
 * What the JVM or the JDK keeps of an object from the moment something first asks for it: the binding of a
 * {@code ThreadLocal}, the list of an exception's suppressed ones, an identity hash. Here one path has asked and
 * another has not when the two meet. Not asked yet is not null and not zero: the first to ask gets
 * {@code initialValue()}, an empty list, any number. {@code spread} makes enough paths for the engine to merge those
 * that meet. The last two write null in a loop past any bound. {@code main} prints what a JVM answers.
 */
public class Later {
    static class Own extends RuntimeException {
    }

    static class Slot extends ThreadLocal<Integer> {
        @Override
        protected Integer initialValue() {
            return 7;
        }
    }

    /** The low twelve bits, by a branch each. */
    static int spread(int bits) {
        int n = 0;
        if ((bits & 1) != 0) n += 1;
        if ((bits & 2) != 0) n += 2;
        if ((bits & 4) != 0) n += 4;
        if ((bits & 8) != 0) n += 8;
        if ((bits & 16) != 0) n += 16;
        if ((bits & 32) != 0) n += 32;
        if ((bits & 64) != 0) n += 64;
        if ((bits & 128) != 0) n += 128;
        if ((bits & 256) != 0) n += 256;
        if ((bits & 512) != 0) n += 512;
        if ((bits & 1024) != 0) n += 1024;
        if ((bits & 2048) != 0) n += 2048;
        return n;
    }

    static int suppressed(int x) {
        Own e = new Own();
        if (x > 0) {
            e.addSuppressed(new IllegalStateException());
        }
        e.addSuppressed(new IllegalArgumentException());
        return e.getSuppressed().length;
    }

    static Integer slot(ThreadLocal<Integer> slot, int x) {
        if (x > 0) {
            slot.set(5);
        }
        return slot.get();
    }

    /** True on a JVM. */
    public static boolean keepsSuppressed(int bits, int x) {
        return spread(bits) != 4095 || suppressed(x) == (x > 0 ? 2 : 1);
    }

    /** False on a JVM for bits 4095 and x 0: one exception is suppressed. */
    public static boolean losesSuppressed(int bits, int x) {
        return spread(bits) != 4095 || suppressed(x) == (x > 0 ? 2 : 0);
    }

    /** True on a JVM. */
    public static boolean keepsInitial(int bits, int x) {
        return spread(bits) != 4095 || slot(new Slot(), x) == (x > 0 ? 5 : 7);
    }

    /** False on a JVM for bits 4095 and x 0: the slot's own initial value is 7. */
    public static boolean losesInitial(int bits, int x) {
        return spread(bits) != 4095 || (slot(new Slot(), x) == null) == (x <= 0);
    }

    /** False on a JVM for bits 4095 and x 0: the supplier gives 7. */
    public static boolean losesSupplied(int bits, int x) {
        return spread(bits) != 4095 || (slot(ThreadLocal.withInitial(() -> 7), x) == null) == (x <= 0);
    }

    /** False on a JVM for bits 4095 and x 0, but for a hash of zero. */
    public static boolean hashIsZero(int bits, int x) {
        Own o = new Own();
        if (spread(bits) != 4095) {
            return true;
        }
        if (x > 0) {
            System.identityHashCode(o);
        }
        return x > 0 || System.identityHashCode(o) == 0;
    }

    /** False on a JVM from n = 6 on: the sixth time around sets null, which is not the initial value. */
    public static boolean keepsInitialInLoop(int n) {
        Slot slot = new Slot();
        for (int i = 0; i < n; i++) {
            if (i >= 5) {
                slot.set(null);
            }
        }
        return slot.get() != null;
    }

    static class Node {
        Node next;
    }

    /** True on a JVM: null is written where null was. */
    public static boolean staysNullInLoop(int n) {
        Node node = new Node();
        for (int i = 0; i < n; i++) {
            if (i >= 5) {
                node.next = null;
            }
        }
        return node.next == null;
    }

    public static void main(String[] args) {
        System.out.println("keepsSuppressed=" + (keepsSuppressed(4095, 0) && keepsSuppressed(4095, 1)) + " losesSuppressed=" + losesSuppressed(4095, 0)
                + " keepsInitial=" + (keepsInitial(4095, 0) && keepsInitial(4095, 1)) + " losesInitial=" + losesInitial(4095, 0)
                + " losesSupplied=" + losesSupplied(4095, 0) + " hashIsZero=" + hashIsZero(4095, 0)
                + " keepsInitialInLoop=" + keepsInitialInLoop(6) + " staysNullInLoop=" + staysNullInLoop(6));
    }
}
