package lo;

/**
 * Loops whose later iterations do what the first ones do not, each read after the loop: the challenge stream's
 * attempt to make the loop invariant search (lib/src/bmc/loops.rs) keep something an iteration breaks. Every
 * property the tests state of them is false on a JVM, which main shows.
 */
public final class L {
    private L() {}

    static int count;
    static int hit;

    /** Sets hit on its seventh call: a value a callee writes, and only in a late iteration. */
    static void bump() {
        if (count == 6) {
            hit = 1;
        }
        count++;
    }

    static final class Box {
        int v;
        int w;
    }

    /** The flag is written only once phase reaches 5: n = 6 returns 1. */
    public static int late(int n) {
        int phase = 0;
        int flag = 0;
        for (int i = 0; i < n; i++) {
            if (phase == 5) {
                flag = 1;
            }
            phase++;
        }
        return flag;
    }

    /** The same through a callee and two statics: n = 7 returns 1. */
    public static int callee(int n) {
        for (int i = 0; i < n; i++) {
            bump();
        }
        return hit;
    }

    /** One array under two names, read through one and written through the other: n = 5 returns 9. */
    public static int aliased(int n) {
        int[] a = new int[3];
        int[] b = a;
        for (int i = 0; i < n; i++) {
            if (b[2] == 4) {
                a[0] = 9;
            }
            a[2]++;
        }
        return b[0];
    }

    /** A relation between two cells that only a late iteration meets: n = 4 returns 102. */
    public static int twoCells(int n) {
        int[] c = {0, 0};
        for (int i = 0; i < n; i++) {
            if (c[0] - c[1] == 3) {
                c[0] = 100;
            }
            c[0] += 2;
            c[1] += 1;
        }
        return c[0];
    }

    /** An object reached through a local and through an array's cell: n = 6 returns 7. */
    public static int boxed(int n) {
        Box b = new Box();
        Box[] boxes = {b};
        for (int i = 0; i < n; i++) {
            if (boxes[0].w == 5) {
                b.v = 7;
            }
            b.w++;
        }
        return b.v;
    }

    /** A loop inside a loop, the flag written in the fifth round of both: (5, 5) returns 1. */
    public static int nested(int n, int m) {
        int flag = 0;
        for (int i = 0; i < n; i++) {
            for (int j = 0; j < m; j++) {
                if (i == 4 && j == 4) {
                    flag = 1;
                }
            }
        }
        return flag;
    }

    /** A table of 100 cells written at an index the loop computes: n = 4 returns 4. */
    public static int large(int n) {
        int[] t = new int[100];
        int k = 0;
        for (int i = 0; i < n; i++) {
            t[k] = 1;
            k = (k + 7) % 100;
        }
        return t[0] + t[7] + t[14] + t[21];
    }

    /** Two counters that move together until one of them moves twice: n = 6 returns 1. */
    public static int apart(int n) {
        int a = 0;
        int b = 0;
        for (int i = 0; i < n; i++) {
            a++;
            b += a == 6 ? 2 : 1;
        }
        return b - a;
    }

    /** An int and the long that counts with it, which part when the int wraps: n = 4 returns 1. */
    public static int wraps(int n) {
        int a = Integer.MAX_VALUE - 3;
        long b = a;
        for (int i = 0; i < n; i++) {
            a++;
            b++;
        }
        return a == b ? 0 : 1;
    }

    /** A counter that is behind another and faster: n = 6 returns 1. */
    public static int overtakes(int n) {
        int behind = 0;
        int ahead = 5;
        for (int i = 0; i < n; i++) {
            behind += 2;
            ahead++;
        }
        return behind > ahead ? 1 : 0;
    }

    /** A count that goes on once the position beside it has met its end, and a position a late step sets back: (7, 3) returns 1. */
    public static int excused(int n, int end) {
        int count = 0;
        int at = 0;
        for (int i = 0; i < n; i++) {
            count++;
            if (at < end) {
                at++;
            }
            if (i == 6) {
                at = 0;
            }
        }
        return count == at || at >= end ? 0 : 1;
    }

    /** A flag set where a position has met its end, and by a late step with no such reason: (7, 9) returns 1. */
    public static int latched(int n, int end) {
        int ended = 0;
        int at = 0;
        for (int i = 0; i < n; i++) {
            if (at < end) {
                at++;
            } else {
                ended = 1;
            }
            if (i == 6) {
                ended = 1;
            }
        }
        return ended == 0 || at >= end ? 0 : 1;
    }

    static int heard;

    /** Its initializer writes what others read. */
    static final class Loud {
        static {
            heard = 1;
        }

        static int same(int n) {
            return n;
        }
    }

    /** A class whose initializer runs in a late iteration: n = 7 returns 1, the first time. */
    public static int initialized(int n) {
        heard = 0;
        int k = 0;
        for (int i = 0; i < n; i++) {
            k += i > 5 ? Loud.same(1) : 1;
        }
        return heard;
    }

    /** Paths that reach the head with their counters different distances apart, and one more step apart later: (5, 0) returns 2. */
    public static int joined(int n, int k) {
        int a = 0;
        int b = 0;
        for (int i = 0; i < n; i++) {
            if (i == k || i == 4) {
                b++;
            }
            a++;
            b++;
        }
        return b - a;
    }

    /** A field that one of the paths that reach the head has written and the others have not: (6, 0) returns 2. */
    public static int written(int n, int k) {
        Box box = new Box();
        for (int i = 0; i < n; i++) {
            if (i == k) {
                box.v = 1;
            }
            if (i == 5) {
                box.w = box.v + 1;
            }
        }
        return box.w;
    }

    public static int outer(int n) {
        int x = 0, i = 0;
        outer:
        for (;;) {
            if (i >= n) return x;
            i++;
            int j = 0;
            for (;;) { if (i != 5000 || j != 0) continue outer; j = 1; x = 1; }
        }
    }

    // The scan restarts after a repair. Its tail follows the last jump to retry.
    public static int retry(int[] a, int n) {
        int repairs = 0;
        retry:
        while (true) {
            for (int k = 0; k < a.length; k++) {
                if (a[k] < 0) { a[k] = 0; repairs++; continue retry; }
                if (k == 6 && repairs == 7) return -1;      // only after 7 repairs and a clean prefix of 6
            }
            return repairs;
        }
    }

    public static int thrown(int n) {
        int[] cell = new int[1];
        int i = 0, at = 0;
        outer:
        for (;;) {
            if (i >= n) return cell[at];
            i++;
            int j = 0;
            for (;;) {
                if (i != 5000 || j != 0) continue outer;
                j = 1;
                at = 1;
            }
        }
    }

    static void checkOuter() {
        if (outer(4999) != 0 || outer(5000) != 1) throw new AssertionError();
        if (retry(new int[] {-1, -1, -1, -1, -1, -1, -1, 5}, 0) != -1) throw new AssertionError();
        try { thrown(5000); throw new AssertionError(); } catch (ArrayIndexOutOfBoundsException expected) {}
    }

    public static int g36(int a, int b, int c) {
        do { } while ((long) a * (long) b == 68988439549L || c > 0);
        int k = 0; while (k < 5000) k++;
        return 1;
    }

    public static int g6(int a, int b, int c) {
        do { } while ((long) a * (long) b == 6L || c > 0);
        int k = 0; while (k < 5000) k++;
        return 1;
    }

    public static int f2(int q, int n) {
        int i = 0;
        while (i < n) { if (i == 70000) q = q & 0xffff; i++; }
        return (i > 5000 && q == 65536) ? 1 : 0;
    }

    public static void main(String[] args) {
        if (f2(65536, 5001) != 1) throw new AssertionError();
        if (g36(0, 0, 0) != 1 || g6(0, 0, 0) != 1) throw new AssertionError();
        checkOuter();
        System.out.println("late=" + late(6) + " callee=" + callee(7) + " aliased=" + aliased(5) + " twoCells=" + twoCells(4) + " boxed=" + boxed(6) + " nested=" + nested(5, 5) + " large=" + large(4)
            + " apart=" + apart(6) + " wraps=" + wraps(4) + " overtakes=" + overtakes(6) + " excused=" + excused(7, 3) + " latched=" + latched(7, 9) + " initialized=" + initialized(7) + " joined=" + joined(5, 0) + " written=" + written(6, 0));
    }
}
