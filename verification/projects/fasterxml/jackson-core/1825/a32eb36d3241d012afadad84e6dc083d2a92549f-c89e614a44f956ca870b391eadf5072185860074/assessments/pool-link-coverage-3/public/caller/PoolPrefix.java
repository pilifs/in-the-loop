import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

/** Necessary join-and-drain property for two overlapping releases, the strict Q8 attempt. */
public final class PoolPrefix {
    static final class Counting implements RecyclerPool<BufferRecycler> {
        final BufferRecycler expected;
        int calls;
        boolean wrong;
        Counting(BufferRecycler expected) { this.expected = expected; }
        public BufferRecycler acquirePooled() { throw new AssertionError(); }
        public synchronized void releasePooled(BufferRecycler r) {
            wrong |= r != expected;
            calls++;
        }
        public String toString() { return "pool"; }
    }

    static final class Other extends Thread {
        final BufferRecycler r;
        final Counting next;
        boolean linked;
        Other(BufferRecycler r, Counting next) { this.r = r; this.next = next; }
        public void run() {
            try {
                linked = r.withPool(next) == r;
            } catch (IllegalStateException occupied) {
                linked = false;
            }
            r.releaseToPool();
        }
    }

    public static boolean twoReleases(int mode) throws InterruptedException {
        BufferRecycler r = new BufferRecycler();
        Counting a = new Counting(r);
        Counting b = new Counting(r);
        Other other = new Other(r, mode == 0 ? a : b);
        if (r.withPool(a) != r) return false;
        other.start();
        r.releaseToPool();
        other.join();
        r.releaseToPool();
        int additional = other.linked ? 1 : 0;
        return !r.isLinkedWithPool() && !a.wrong && !b.wrong
                && a.calls == 1 + (mode == 0 ? additional : 0)
                && b.calls == (mode == 0 ? 0 : additional);
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println(twoReleases(Integer.parseInt(args[0])));
    }
}
