import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/**
 * The histories of Vert.x #6112 on the original vertx-core archive of one revision.
 *
 * Each history is one call of observe(history, binding) in a JVM of its own and returns one line. The binding is
 * "ordinary" (the Jackson 2 pool) or "v3" (the Java 21 pool for Jackson 3); see Pools.
 *
 * Recyclers are compared by reference. A is the first recycler acquired from the empty pool, B the second, "fresh" a
 * non-null recycler that is neither. "acquire" is what the racing or first acquire returned, "drain" what the next
 * acquire on the same pool returned after both actors had returned, "chain" the recyclers reachable from the head of
 * the stack before that drain, top first.
 *
 * The serial and occupancy histories here use public calls and, where a line says "fourth-stripe", one read of the
 * head array. The histories that hold an actor inside the original release or acquire are in DirectedPublication.
 * "unobserved(...)" is a history whose gate, reading or call was not seen, and matches no prediction.
 */
public class PublicCaller {
    static final long LIMIT_SECONDS = 25;

    public static String observe(String[] args) throws Exception {
        // Every history loads both shipped pool classes in this JVM, so the launcher can check which archive supplied each.
        Class.forName(Pools.ORDINARY).getProtectionDomain();
        Class.forName(Pools.V3).getProtectionDomain();
        String binding = args.length > 1 ? args[1] : "ordinary";
        switch (args[0]) {
            case "serial-release-then-acquire": return serial(binding, true);
            case "serial-acquire-then-release": return serial(binding, false);
            case "three-stripes": return occupancy(binding, 3);
            case "four-stripes": return occupancy(binding, 4);
            case "singleton-serial": return singletonSerial();
            case "acquire-inside-window":
            case "release-returns-first":
            case "empty-stack":
            case "stale-release-retries":
            case "stale-acquire-retries":
            case "link-read-after-store":
            case "singleton-acquire-inside-window":
                return DirectedPublication.scheduled(binding, args[0]);
            default: throw new IllegalArgumentException("no such history: " + args[0]);
        }
    }

    static void await(CountDownLatch latch) {
        try {
            if (!latch.await(LIMIT_SECONDS, TimeUnit.SECONDS)) throw new IllegalStateException("an actor was never let go");
        } catch (InterruptedException interrupted) {
            throw new IllegalStateException(interrupted);
        }
    }

    /**
     * T5.3 and T5.4: one release of B and one acquire on a one-stripe pool that holds A, with no overlap. P and Q are
     * running and waiting before the pool is made; the second is let go only after the first one's thread has ended.
     */
    static String serial(String binding, boolean releaseFirst) throws Exception {
        CountDownLatch started = new CountDownLatch(2), goP = new CountDownLatch(1), goQ = new CountDownLatch(1);
        Pools.Pool[] pool = new Pools.Pool[1];
        Object[] recyclers = new Object[3];
        Thread p = new Thread(() -> {
            started.countDown();
            await(goP);
            pool[0].release(recyclers[1]);
        }, "P");
        Thread q = new Thread(() -> {
            started.countDown();
            await(goQ);
            recyclers[2] = pool[0].acquire();
        }, "Q");
        p.start();
        q.start();
        await(started);
        pool[0] = Pools.striped(binding, 1);
        Object a = recyclers[0] = pool[0].acquire(), b = recyclers[1] = pool[0].acquire();
        if (a == null || b == null || a == b) return "unobserved(the two initial acquires did not give two recyclers)";
        pool[0].release(a);
        Thread first = releaseFirst ? p : q, second = releaseFirst ? q : p;
        (releaseFirst ? goP : goQ).countDown();
        first.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
        if (first.isAlive()) return "unobserved(the first call did not end)";
        (releaseFirst ? goQ : goP).countDown();
        second.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
        if (second.isAlive()) return "unobserved(the second call did not end)";
        Pools.Names names = new Pools.Names().name(a, "A").name(b, "B");
        return "acquire=" + names.of(recyclers[2]) + "|drain=" + names.of(pool[0].acquire())
                + "|order=" + (releaseFirst ? "P-returned,Q-called" : "Q-returned,P-called");
    }

    static String compact(int[] counts) {
        StringBuilder text = new StringBuilder("[");
        for (int i = 0; i < counts.length; i++) text.append(i == 0 ? "" : ",").append(counts[i]);
        return text.append(']').toString();
    }

    /**
     * T5.10 and T5.11: one recycler acquired and released by a worker whose thread selects the fourth stack, then the
     * pool's public occupancy at rest, then the next acquire on the same worker.
     *
     * A worker is taken only when a separate four-stripe pool shows its one released recycler in the fourth place
     * of stackStats() and hands that same recycler back. The worker's thread stays the same for the measured pool.
     * "fourth-stripe" is the recycler the head of the fourth stack holds when the occupancy is read.
     */
    static String occupancy(String binding, int stripes) throws Exception {
        for (int attempt = 0; attempt < 400; attempt++) {
            ExecutorService worker = Executors.newSingleThreadExecutor();
            try {
                String calibration = worker.submit(() -> {
                    Pools.Pool four = Pools.striped(binding, 4);
                    Object r = four.acquire();
                    four.release(r);
                    int size = four.size();
                    String stats = compact(four.stats());
                    return four.acquire() == r && size == 1 ? stats : "not-recovered";
                }).get(LIMIT_SECONDS, TimeUnit.SECONDS);
                if (!calibration.equals("[0,0,0,1]")) continue;
                return worker.submit(() -> {
                    Pools.Pool pool = Pools.striped(binding, stripes);
                    Object r = pool.acquire();
                    pool.release(r);
                    int size = pool.size();
                    String stats = compact(pool.stats());
                    Object fourth = Pools.headRecycler(pool.striped(), Pools.FOURTH_STRIPE);
                    Object drain = pool.acquire();
                    return "calibration=" + calibration + "|size=" + size + "|stats=" + stats
                            + "|fourth-stripe=" + (fourth == null ? "empty" : fourth == r ? "R" : "other")
                            + "|drain=" + (drain == null ? "null" : drain == r ? "R" : "fresh");
                }).get(LIMIT_SECONDS, TimeUnit.SECONDS);
            } finally {
                worker.shutdownNow();
            }
        }
        return "unobserved(no worker selected the fourth stripe in 400 threads)";
    }

    static String entry(Object recycler) {
        return "entry=singleton," + (Thread.currentThread().isVirtual() ? "virtual" : "platform") + "," + recycler.getClass().getSimpleName();
    }

    /**
     * T5.21: the shipped singleton HybridJacksonPool.getInstance() with no overlap. One virtual thread V makes every
     * acquire and the release of A, so all of them select one stack. The platform thread P releases B and has ended
     * before V acquires again.
     */
    static String singletonSerial() throws Exception {
        Pools.Pool pool = Pools.singleton();
        CountDownLatch primed = new CountDownLatch(1);
        Object[] recyclers = new Object[2];
        String[] line = new String[1];
        Thread p = new Thread(() -> {
            await(primed);
            pool.release(recyclers[1]);
        }, "P");
        p.start();
        Thread v = Thread.ofVirtual().name("V").start(() -> {
            try {
                Object a = recyclers[0] = pool.acquire(), b = recyclers[1] = pool.acquire();
                if (a == null || b == null || a == b) {
                    line[0] = "unobserved(the two initial acquires did not give two recyclers)";
                    primed.countDown();
                    return;
                }
                pool.release(a);
                primed.countDown();
                p.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
                if (p.isAlive()) {
                    line[0] = "unobserved(the release did not end)";
                    return;
                }
                Pools.Names names = new Pools.Names().name(a, "A").name(b, "B");
                line[0] = entry(a) + "|acquire=" + names.of(pool.acquire()) + "|drain=" + names.of(pool.acquire()) + "|order=P-returned,V-called";
            } catch (Throwable failure) {
                line[0] = "unobserved(" + failure + ")";
            }
        });
        v.join(TimeUnit.SECONDS.toMillis(2 * LIMIT_SECONDS));
        return line[0] == null ? "unobserved(the virtual thread did not end)" : line[0];
    }
}
