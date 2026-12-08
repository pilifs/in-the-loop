import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReferenceArray;

/**
 * The two shipped bindings of Vert.x's striped recycler pool behind one set of calls, and read-only readers of the
 * pool's private state.
 *
 * "ordinary" is io.vertx.core.json.jackson.HybridJacksonPool.StripedLockFreePool, over Jackson 2's BufferRecycler.
 * "v3" is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, the class the multi-release archive
 * keeps under META-INF/versions/21, over Jackson 3's BufferRecycler. Every call below is the original public
 * constructor or method: nothing of the pool is rewritten or wrapped.
 *
 * The readers use reflection on private fields and call no method of the pool except AtomicReferenceArray.get on the
 * head array: the head of a stripe, each node's recycler and its link. They are the independent evidence of what a
 * history left reachable.
 */
final class Pools {
    static final String ORDINARY = "io.vertx.core.json.jackson.HybridJacksonPool$StripedLockFreePool";
    static final String V3 = "io.vertx.core.json.jackson.v3.HybridJacksonPool$StripedLockFreePool";
    /** The head array keeps one stack every 16 cells; the fourth stack of a four-way pool is cell 48. */
    static final int FOURTH_STRIPE = 48;

    interface Pool {
        Object acquire();
        void release(Object recycler);
        int size();
        int[] stats();
        /** The StripedLockFreePool whose stacks a walk reads. */
        Object striped() throws ReflectiveOperationException;
    }

    private Pools() { }

    static String className(String binding) {
        return binding.equals("v3") ? V3 : ORDINARY;
    }

    /** A fresh pool made by the public constructor of the binding's own class. */
    static Pool striped(String binding, int stripes) {
        if (binding.equals("v3")) {
            io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool pool =
                    new io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool(stripes);
            return new Pool() {
                public Object acquire() { return pool.acquirePooled(); }
                public void release(Object recycler) { pool.releasePooled((tools.jackson.core.util.BufferRecycler) recycler); }
                public int size() { return pool.size(); }
                public int[] stats() { return pool.stackStats(); }
                public Object striped() { return pool; }
            };
        }
        io.vertx.core.json.jackson.HybridJacksonPool.StripedLockFreePool pool =
                new io.vertx.core.json.jackson.HybridJacksonPool.StripedLockFreePool(stripes);
        return new Pool() {
            public Object acquire() { return pool.acquirePooled(); }
            public void release(Object recycler) { pool.releasePooled((com.fasterxml.jackson.core.util.BufferRecycler) recycler); }
            public int size() { return pool.size(); }
            public int[] stats() { return pool.stackStats(); }
            public Object striped() { return pool; }
        };
    }

    /** The pool Vert.x's JSON codec uses: HybridJacksonPool.getInstance(), which chooses by the calling thread. */
    static Pool singleton() {
        io.vertx.core.json.jackson.HybridJacksonPool pool = io.vertx.core.json.jackson.HybridJacksonPool.getInstance();
        return new Pool() {
            public Object acquire() { return pool.acquirePooled(); }
            public void release(Object recycler) { pool.releasePooled((com.fasterxml.jackson.core.util.BufferRecycler) recycler); }
            public int size() { throw new UnsupportedOperationException("the singleton has no occupancy call"); }
            public int[] stats() { throw new UnsupportedOperationException("the singleton has no occupancy call"); }
            public Object striped() throws ReflectiveOperationException {
                Class<?> holder = Class.forName("io.vertx.core.json.jackson.HybridJacksonPool$VirtualPoolHolder");
                return read(null, holder, "virtualPool");
            }
        };
    }

    private static Object read(Object target, Class<?> owner, String name) throws ReflectiveOperationException {
        Field field = owner.getDeclaredField(name);
        field.setAccessible(true);
        return field.get(target);
    }

    /** The node at the head of one stack, or null: one volatile read of the head array's cell. */
    static Object head(Object striped, int cell) throws ReflectiveOperationException {
        return ((AtomicReferenceArray<?>) read(striped, striped.getClass(), "topStacks")).get(cell);
    }

    /** The recycler the head node of one stack holds, or null for an empty stack. */
    static Object headRecycler(Object striped, int cell) throws ReflectiveOperationException {
        Object node = head(striped, cell);
        return node == null ? null : read(node, node.getClass(), "value");
    }

    /** The cell of the head array a recycler is released to: the private slot it was given when it was made. */
    static int cell(Object recycler) throws ReflectiveOperationException {
        return (Integer) read(recycler, recycler.getClass(), "slot");
    }

    /**
     * The recyclers reachable from one stack's head through each node's link, top first. A node met twice ends the
     * walk with the marker REPEATED_NODE in its place; a walk of more than 16 nodes ends with TOO_LONG.
     */
    static List<Object> chain(Object striped, int cell) throws ReflectiveOperationException {
        List<Object> recyclers = new ArrayList<>();
        Map<Object, Boolean> met = new IdentityHashMap<>();
        for (Object node = head(striped, cell); node != null; node = read(node, node.getClass(), "next")) {
            if (met.put(node, true) != null) {
                recyclers.add(REPEATED_NODE);
                break;
            }
            if (recyclers.size() == 16) {
                recyclers.add(TOO_LONG);
                break;
            }
            recyclers.add(read(node, node.getClass(), "value"));
        }
        return recyclers;
    }

    static final Object REPEATED_NODE = new Object(), TOO_LONG = new Object();

    /** Names for the recyclers of one history, by reference identity. Anything unnamed and non-null is "fresh". */
    static final class Names {
        private final Map<Object, String> names = new IdentityHashMap<>();
        private final Map<Object, Boolean> fresh = new IdentityHashMap<>();

        Names name(Object recycler, String name) {
            names.put(recycler, name);
            return this;
        }

        /** A fresh recycler handed out a second time is "fresh-again": one object given to two callers. */
        String of(Object recycler) {
            if (recycler == null) return "null";
            if (recycler == REPEATED_NODE) return "REPEATED-NODE";
            if (recycler == TOO_LONG) return "TOO-LONG";
            String name = names.get(recycler);
            if (name != null) return name;
            return fresh.put(recycler, true) == null ? "fresh" : "fresh-again";
        }

        /** A chain as "[B,A]", with REPEATED-RECYCLER after a recycler two nodes hold. */
        String chain(List<Object> recyclers) {
            StringBuilder text = new StringBuilder("[");
            Map<Object, Boolean> met = new IdentityHashMap<>();
            for (Object recycler : recyclers) {
                if (text.length() > 1) text.append(',');
                String name = names.get(recycler);
                text.append(recycler == null ? "null" : name != null ? name : recycler == REPEATED_NODE ? "REPEATED-NODE"
                        : recycler == TOO_LONG ? "TOO-LONG" : "unnamed");
                if (met.put(recycler, true) != null) text.append(",REPEATED-RECYCLER");
            }
            return text.append(']').toString();
        }
    }
}
