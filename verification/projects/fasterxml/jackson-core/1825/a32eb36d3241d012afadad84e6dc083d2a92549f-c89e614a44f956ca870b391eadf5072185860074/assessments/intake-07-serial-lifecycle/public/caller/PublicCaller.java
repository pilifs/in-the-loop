import java.util.StringJoiner;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.JsonRecyclerPools;
import tools.jackson.core.util.RecyclerPool;

/** One named, single-threaded public history per fresh JVM. */
public final class PublicCaller {
    private static RecyclerPool<BufferRecycler> pool() {
        return JsonRecyclerPools.newConcurrentDequePool();
    }

    private static String counts(RecyclerPool<BufferRecycler> a, RecyclerPool<BufferRecycler> b) {
        return Integer.toString(a.pooledCount()) + b.pooledCount();
    }

    private static String links(BufferRecycler r, BufferRecycler s) {
        return r.isLinkedWithPool() + "," + s.isLinkedWithPool();
    }

    private static String returnAndReborrow(boolean borrowAgain) {
        var a = pool();
        var counts = new StringJoiner(",");
        counts.add(Integer.toString(a.pooledCount()));

        var r = a.acquireAndLinkPooled();
        counts.add(Integer.toString(a.pooledCount()));
        boolean onBorrow = r.isLinkedWithPool();
        r.releaseToPool();
        counts.add(Integer.toString(a.pooledCount()));
        boolean onRelease = r.isLinkedWithPool();
        var t = a.acquireAndLinkPooled();
        counts.add(Integer.toString(a.pooledCount()));
        String prefix = "|links=" + onBorrow + "," + onRelease + "," + t.isLinkedWithPool()
                + "|same=" + (t == r);

        if (!borrowAgain) {
            return "counts=" + counts + prefix;
        }
        var u = a.acquireAndLinkPooled();
        counts.add(Integer.toString(a.pooledCount()));
        return "counts=" + counts + prefix + "|extraDistinct=" + (u != t) + "|held=" + links(t, u);
    }

    private static String borrowBeforeReturn() {
        var a = pool();
        int start = a.pooledCount();
        var r = a.acquireAndLinkPooled();
        int first = a.pooledCount();
        if (!r.isLinkedWithPool()) {
            throw new AssertionError("r had no owner at its first borrow");
        }
        var t = a.acquireAndLinkPooled();
        int second = a.pooledCount();
        String before = links(r, t);
        r.releaseToPool();
        return "counts=" + start + "," + first + "," + second + "," + a.pooledCount()
                + "|distinct=" + (t != r) + "|beforeRelease=" + before + "|afterRelease=" + links(r, t);
    }

    private static String independentOwners() {
        var a = pool();
        var b = pool();
        var counts = new StringJoiner(",");
        counts.add(counts(a, b));
        var r = a.acquireAndLinkPooled();
        counts.add(counts(a, b));
        if (!r.isLinkedWithPool()) {
            throw new AssertionError("first A borrower had no owner");
        }
        var s = b.acquireAndLinkPooled();
        counts.add(counts(a, b));
        if (s == r || !r.isLinkedWithPool() || !s.isLinkedWithPool()) {
            throw new AssertionError("initial A and B borrowers did not hold distinct linked recyclers");
        }
        r.releaseToPool();
        counts.add(counts(a, b));
        String atRelease = links(r, s);
        var t = b.acquireAndLinkPooled();
        counts.add(counts(a, b));
        boolean freshB = t != s && t != r;
        if (r.isLinkedWithPool() || !s.isLinkedWithPool() || !t.isLinkedWithPool()) {
            throw new AssertionError("B's second borrow changed the wrong link");
        }
        var u = a.acquireAndLinkPooled();
        counts.add(counts(a, b));
        return "counts=" + counts + "|release=" + atRelease + "|freshB=" + freshB + "|sameA=" + (u == r)
                + "|held=" + links(s, t) + "," + u.isLinkedWithPool();
    }

    private static String rawReturn() {
        var a = pool();
        var counts = new StringJoiner(",");
        counts.add(Integer.toString(a.pooledCount()));
        var r = a.acquirePooled();
        counts.add(Integer.toString(a.pooledCount()));
        boolean onBorrow = r.isLinkedWithPool();
        r.releaseToPool();
        counts.add(Integer.toString(a.pooledCount()));
        boolean afterEmptyRelease = r.isLinkedWithPool();
        a.releasePooled(r);
        counts.add(Integer.toString(a.pooledCount()));
        boolean afterRawReturn = r.isLinkedWithPool();
        var t = a.acquirePooled();
        counts.add(Integer.toString(a.pooledCount()));
        boolean afterRawBorrow = t.isLinkedWithPool();
        boolean unlinked = !(onBorrow || afterEmptyRelease || afterRawReturn || afterRawBorrow);
        return "counts=" + counts + "|alwaysUnlinked=" + unlinked + "|same=" + (t == r);
    }

    private static String occupiedLink(boolean nullArgument) {
        var a = pool();
        var b = pool();
        var counts = new StringJoiner(",");
        counts.add(counts(a, b));
        var r = a.acquireAndLinkPooled();
        counts.add(counts(a, b));
        boolean onBorrow = r.isLinkedWithPool();

        String handler;
        try {
            r.withPool(nullArgument ? null : b);
            handler = "returned";
        } catch (IllegalStateException duplicate) {
            handler = "duplicate/" + duplicate.getClass().getSimpleName();
        } catch (RuntimeException other) {
            handler = "outer/" + other.getClass().getSimpleName();
        }
        counts.add(counts(a, b));
        boolean afterAttempt = r.isLinkedWithPool();
        r.releaseToPool();
        counts.add(counts(a, b));
        boolean afterRelease = r.isLinkedWithPool();
        var t = a.acquireAndLinkPooled();
        counts.add(counts(a, b));
        return "handler=" + handler + "|counts=" + counts + "|links=" + onBorrow + "," + afterAttempt
                + "," + afterRelease + "," + t.isLinkedWithPool() + "|same=" + (t == r);
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "s1" -> returnAndReborrow(false);
            case "s2" -> borrowBeforeReturn();
            case "s3" -> independentOwners();
            case "s4" -> rawReturn();
            case "s5" -> returnAndReborrow(true);
            case "occupied-non-null" -> occupiedLink(false);
            case "q6" -> occupiedLink(true);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
