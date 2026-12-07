import java.util.concurrent.CountDownLatch;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CopyOnWriteArrayList;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.JsonRecyclerPools;
import tools.jackson.core.util.RecyclerPool;

/** Controls at public API boundaries on the two original deployments. */
public final class PublicCaller {
    private static String duplicate(PoolFixture f) {
        String start = f.state();
        PoolFixture.check(f.release(f.r).equals("[]"), "empty release entered a pool");
        String empty = start + "," + f.state();
        String link = PoolFixture.link(f.r, f.a);
        String duplicate;
        try {
            duplicate = PoolFixture.link(f.r, f.b);
        } catch (RuntimeException e) {
            duplicate = e.getClass() == IllegalStateException.class ? "IllegalStateException" : e.getClass().getName();
        }
        String caught = f.state();
        String entry = PoolFixture.by("caller", f.release(f.r));
        PoolFixture.check(f.release(f.r).equals("[]"), "second release entered a pool");
        return "empty=" + empty + "|link=" + link + "|duplicate=" + duplicate + "," + caught
                + "|" + entry + "|end=" + f.state();
    }

    private static String adjacent(PoolFixture f) {
        PoolFixture.check("r".equals(PoolFixture.link(f.r, f.a)), "first link identity");
        byte[] m = f.r.allocByteBuffer(0);
        f.r.releaseByteBuffer(0, m);
        f.s = new BufferRecycler();
        PoolFixture.check("r".equals(PoolFixture.link(f.s, f.b)), "second link identity");
        String first = PoolFixture.by("caller", f.release(f.r));
        String read = f.r.isLinkedWithPool() + "," + f.s.isLinkedWithPool() + "," + f.a.count + "," + f.b.count
                + "," + (f.r.allocByteBuffer(0) == m ? "same-marker" : "other-marker");
        PoolFixture.check(f.release(f.r).equals("[]"), "second release of r entered a pool");
        String last = PoolFixture.by("caller", f.release(f.s));
        return "after-first=" + read + "|" + first + "," + last + "|end=" + f.r.isLinkedWithPool() + ","
                + f.s.isLinkedWithPool() + "," + f.a.count + "," + f.b.count + "|normal";
    }


    private static String callbackInProgress(String owner, String peer) throws Exception {
        BufferRecycler r = new BufferRecycler();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch finish = new CountDownLatch(1);
        var entries = new CopyOnWriteArrayList<String>();
        var returns = new CopyOnWriteArrayList<String>();
        RecyclerPool<BufferRecycler> a = new RecyclerPool<>() {
            public BufferRecycler acquirePooled() { throw new AssertionError("unexpected acquisition"); }
            public void releasePooled(BufferRecycler received) {
                String actor = Thread.currentThread().getName();
                String argument = received == r ? "r" : "other";
                entries.add(actor + ":A(" + argument + "," + received.isLinkedWithPool() + ")");
                if (actor.equals(owner)) {
                    entered.countDown();
                    try {
                        PoolFixture.check(finish.await(10, TimeUnit.SECONDS), "missing peer return");
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new AssertionError(e);
                    }
                }
            }
        };
        PoolFixture.check(r.withPool(a) == r, "link identity");
        FutureTask<Void> release = new FutureTask<>(() -> {
            r.releaseToPool();
            returns.add(owner);
            return null;
        });
        new Thread(release, owner).start();
        try {
            PoolFixture.check(entered.await(10, TimeUnit.SECONDS), "missing public callback");
            Thread.currentThread().setName(peer);
            r.releaseToPool();
            returns.add(peer);
        } finally {
            finish.countDown();
        }
        release.get(10, TimeUnit.SECONDS);
        return "entries=" + String.join(",", entries) + "|returns=" + String.join(",", returns)
                + "|linked=" + r.isLinkedWithPool();
    }

    private static String borrowTwice() {
        RecyclerPool<BufferRecycler> pool = JsonRecyclerPools.newConcurrentDequePool();
        BufferRecycler r = pool.acquireAndLinkPooled();
        r.releaseToPool();
        BufferRecycler first = pool.acquireAndLinkPooled();
        BufferRecycler second = pool.acquireAndLinkPooled();
        return "first=" + (first == r ? "r" : "other") + "|second=" + (second != r && second != first ? "fresh" : "same")
                + "|rLinked=" + r.isLinkedWithPool() + "|secondLinked=" + second.isLinkedWithPool()
                + "|pooledCount=" + pool.pooledCount();
    }

    public static String observe(String[] args) throws Exception {
        Thread.currentThread().setName("caller");
        return switch (args[0]) {
            case "q3" -> duplicate(new PoolFixture());
            case "q4" -> adjacent(new PoolFixture());
            case "q10-entry" -> callbackInProgress("L", "R");
            case "q11-entry" -> callbackInProgress("R", "L");
            case "q12-serial" -> borrowTwice();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
