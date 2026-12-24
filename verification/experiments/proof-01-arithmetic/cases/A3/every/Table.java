import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Two claims of {@link Study} tried on every int there is, on this JVM. For one of them no proof was found. The other was
 * proved, and is tried here at the choice of the other terms that asks most of the proof.
 */
public class Table {
    interface Claim { boolean holds(int n); }

    /** Fewer blocks for a first look. The line says how many ints were tried. */
    static final int BLOCKS = Integer.getInteger("every.blocks", 1 << 12), BLOCK = 1 << 20;

    /** One line: the claim, how many ints were tried, how many are wrong, and the least of those. */
    static void every(String key, Claim claim) throws InterruptedException {
        AtomicInteger next = new AtomicInteger();
        AtomicLong tried = new AtomicLong(), wrong = new AtomicLong(), first = new AtomicLong(Long.MAX_VALUE);
        Thread[] threads = new Thread[Integer.getInteger("every.threads", 8)];
        for (int t = 0; t < threads.length; t++) {
            threads[t] = new Thread(() -> {
                for (int block; (block = next.getAndIncrement()) < BLOCKS; ) {
                    int from = Integer.MIN_VALUE + block * BLOCK, bad = 0;
                    for (int i = 0; i < BLOCK; i++) {
                        if (claim.holds(from + i)) continue;
                        if (bad++ == 0) first.accumulateAndGet(from + i, Math::min);
                    }
                    tried.addAndGet(BLOCK);
                    wrong.addAndGet(bad);
                }
            });
            threads[t].start();
        }
        for (Thread thread : threads) thread.join();
        System.out.println(key + " " + tried + " " + wrong + " " + (wrong.get() == 0 ? "-" : first));
    }

    public static void main(String[] args) throws InterruptedException {
        every("freeOverMin", Study::freeOverMin);
        // n / 3 divided by -2 / 2147483647, so that every int is multiplied by the largest one and divided by six.
        every("freeOverSmall", n -> Study.freeOverSmall(n, 2, 2, 3));
    }
}
