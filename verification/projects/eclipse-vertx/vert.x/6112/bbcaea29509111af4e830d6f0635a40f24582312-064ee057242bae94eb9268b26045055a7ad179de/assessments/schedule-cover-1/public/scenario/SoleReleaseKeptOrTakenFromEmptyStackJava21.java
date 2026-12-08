import io.vertx.core.json.jackson.v3.HybridJacksonPool;
import java.lang.reflect.Field;
import java.util.concurrent.atomic.AtomicReferenceArray;
import tools.jackson.core.util.BufferRecycler;

/**
 * T5.25, the Java 21 binding: one release and one acquire on a one-stripe pool whose stack is empty.
 *
 * The pool is Vert.x's own io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool(1), the class the
 * multi-release vertx-core archive keeps under META-INF/versions/21, over Jackson 3's BufferRecycler. A and B are the
 * first and second recycler acquired from the empty pool, and both stay checked out: T5.8's initial state without its
 * release of A. Actor 0 releases B once, actor 1 acquires once. Nothing gates either call.
 *
 * The observation is what the acquire returned and the recyclers reachable from the head of the stack through each
 * node's link, top first, read by reflection after both actors are done: "acquired=fresh chain=[B]". A recycler that is
 * neither A nor B is "fresh" as a return and "unknown" in the chain; a node met twice is "REPEATED-NODE" and a fifth
 * node "TOO-LONG". A release that did not return normally adds " release=not-returned", and an acquire that did not
 * leaves "acquired=none": either is an observation of its own.
 *
 * setup() first makes every call of the two actors and of the observer on a throwaway pool, so that class
 * initialization and linkage are over before the actors start, and takes the node's fields from that pool's node:
 * the measured pool has no node before the actors start.
 */
public final class SoleReleaseKeptOrTakenFromEmptyStackJava21 {
    static final String POOL = "io.vertx.core.json.jackson.v3.HybridJacksonPool$StripedLockFreePool";
    static HybridJacksonPool.StripedLockFreePool pool;
    static BufferRecycler a, b, acquired;
    static boolean released;
    static AtomicReferenceArray<?> heads;
    static int cell;
    static Field value, next;

    static void setup() throws Exception {
        Class<?> loaded = HybridJacksonPool.StripedLockFreePool.class;
        String entry = String.valueOf(loaded.getResource("HybridJacksonPool$StripedLockFreePool.class"));
        String member = ".jar!/META-INF/versions/21/" + POOL.replace('.', '/') + ".class";
        if (!loaded.getName().equals(POOL) || !entry.contains("/vertx-core-") || !entry.endsWith(member)) {
            throw new IllegalStateException("the pool class is not the Java 21 entry of the vertx-core archive: " + entry);
        }
        Field topStacks = loaded.getDeclaredField("topStacks");
        topStacks.setAccessible(true);

        pool = new HybridJacksonPool.StripedLockFreePool(1);
        a = pool.acquirePooled();
        b = pool.acquirePooled();
        Field slot = a.getClass().getDeclaredField("slot");
        slot.setAccessible(true);
        heads = (AtomicReferenceArray<?>) topStacks.get(pool);
        cell = slot.getInt(a);
        pool.releasePooled(a);
        pool.releasePooled(b);
        Object node = heads.get(cell);
        value = node.getClass().getDeclaredField("value");
        value.setAccessible(true);
        next = node.getClass().getDeclaredField("next");
        next.setAccessible(true);
        acquired = pool.acquirePooled();
        released = true;
        expect("acquired=B chain=[A]", "the throwaway pool after two releases and one acquire");
        released = false;
        if (pool.acquirePooled() != a || pool.acquirePooled() == null) {
            throw new IllegalStateException("the throwaway pool did not return A and then a new recycler");
        }

        pool = new HybridJacksonPool.StripedLockFreePool(1);
        heads = (AtomicReferenceArray<?>) topStacks.get(pool);
        a = pool.acquirePooled();
        b = pool.acquirePooled();
        acquired = null;
        if (a == b || slot.getInt(a) != cell || slot.getInt(b) != cell) {
            throw new IllegalStateException("A and B are not two recyclers of the one stack");
        }
        expect("acquired=none chain=[] release=not-returned", "the measured pool before the actors start");
    }

    static void expect(String observation, String where) throws Exception {
        String seen = observe();
        if (!seen.equals(observation)) {
            throw new IllegalStateException(where + " reads " + seen + ", not " + observation);
        }
    }

    static void actor0() {
        pool.releasePooled(b);
        released = true;
    }

    static void actor1() {
        acquired = pool.acquirePooled();
    }

    static String observe() throws Exception {
        StringBuilder chain = new StringBuilder();
        Object first = heads.get(cell), second = null;
        int nodes = 0;
        for (Object node = first; node != null; node = next.get(node)) {
            Object recycler = value.get(node);
            String name = nodes == 4 ? "TOO-LONG" : nodes > 0 && (node == first || node == second) ? "REPEATED-NODE"
                    : recycler == a ? "A" : recycler == b ? "B" : "unknown";
            chain.append(nodes == 0 ? "" : ",").append(name);
            if (name.equals("TOO-LONG") || name.equals("REPEATED-NODE")) {
                break;
            }
            second = nodes == 1 ? node : second;
            nodes++;
        }
        String returned = acquired == null ? "none" : acquired == a ? "A" : acquired == b ? "B" : "fresh";
        return "acquired=" + returned + " chain=[" + chain + "]" + (released ? "" : " release=not-returned");
    }
}
