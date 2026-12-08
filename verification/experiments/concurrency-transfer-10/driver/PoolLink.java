import com.fasterxml.jackson.core.util.BufferRecycler;
import io.vertx.core.json.jackson.HybridJacksonPool;
import java.lang.reflect.Field;
import java.util.concurrent.atomic.AtomicReferenceArray;

/**
 * The scenario the schedule explorer was built against (Vert.x #6112, the ordinary binding): a one-stripe pool holds A
 * and B is checked out; one actor releases B, the other acquires once. `setup()` first runs both paths on a throwaway
 * pool, so that class initialization and linkage are over before the actors start, and `observe()` names identities,
 * never addresses. It is the parent's probe, kept as a worked example of a scenario: a case writes its own.
 */
public final class PoolLink {
    static HybridJacksonPool.StripedLockFreePool pool;
    static BufferRecycler a, b, acquired;
    static Field topStacks, value, next;

    static void setup() throws Exception {
        HybridJacksonPool.StripedLockFreePool warm = new HybridJacksonPool.StripedLockFreePool(1);
        BufferRecycler x = warm.acquirePooled(), y = warm.acquirePooled();
        warm.releasePooled(x);
        warm.releasePooled(y);
        warm.acquirePooled();
        warm.acquirePooled();
        warm.acquirePooled();
        pool = new HybridJacksonPool.StripedLockFreePool(1);
        a = pool.acquirePooled();
        b = pool.acquirePooled();
        pool.releasePooled(a);
        topStacks = pool.getClass().getDeclaredField("topStacks");
        topStacks.setAccessible(true);
        Object node = ((AtomicReferenceArray<?>) topStacks.get(pool)).get(slot(a));
        value = node.getClass().getDeclaredField("value");
        value.setAccessible(true);
        next = node.getClass().getDeclaredField("next");
        next.setAccessible(true);
        observe();
    }

    static int slot(Object recycler) throws Exception {
        Field slot = recycler.getClass().getDeclaredField("slot");
        slot.setAccessible(true);
        return (Integer) slot.get(recycler);
    }

    static void actor0() {
        pool.releasePooled(b);
    }

    static void actor1() {
        acquired = pool.acquirePooled();
    }

    static String name(Object recycler) {
        return recycler == null ? "null" : recycler == a ? "A" : recycler == b ? "B" : "fresh";
    }

    static String observe() throws Exception {
        StringBuilder chain = new StringBuilder();
        int guard = 0;
        for (Object node = ((AtomicReferenceArray<?>) topStacks.get(pool)).get(slot(a)); node != null && guard++ < 8; node = next.get(node)) {
            chain.append(chain.length() == 0 ? "" : ",").append(name(value.get(node)));
        }
        return "acquired=" + name(acquired) + " chain=[" + chain + "]";
    }
}
