import java.util.ArrayList;
import java.util.List;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

/** One fresh caller fixture. The recorded pool is the actual callback receiver. */
final class PoolFixture {
    final BufferRecycler r = new BufferRecycler();
    BufferRecycler s;
    final Pool a = new Pool("A");
    final Pool b = new Pool("B");
    final RuntimeException marker = new RuntimeException("callback marker");
    final List<String> entries = new ArrayList<>();
    final List<String> events = new ArrayList<>();
    String throwingActor;

    final class Pool implements RecyclerPool<BufferRecycler> {
        final String name;
        int count;

        Pool(String name) { this.name = name; }
        public BufferRecycler acquirePooled() { throw new AssertionError("unexpected acquire"); }
        public String toString() { return name; }

        public void releasePooled(BufferRecycler argument) {
            boolean linked = argument.isLinkedWithPool();
            String who = Thread.currentThread().getName();
            String receiver = argument == r ? "r" : argument == s ? "s" : "other";
            String entry = who + ":" + name + "(" + receiver + "," + linked + ")";
            entries.add(entry);
            events.add("enter " + entry);
            count++;
            if (who.equals(throwingActor)) {
                throwingActor = null;
                events.add("throw " + entry);
                throw marker;
            }
            events.add("return " + entry);
        }
    }

    static void check(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }

    String state() { return r.isLinkedWithPool() + ":" + entries.size(); }

    static String link(BufferRecycler receiver, RecyclerPool<BufferRecycler> pool) {
        return receiver.withPool(pool) == receiver ? "r" : "other";
    }

    String release(BufferRecycler receiver) {
        int start = entries.size();
        receiver.releaseToPool();
        return entries.size() == start ? "[]" : String.join(",", entries.subList(start, entries.size()));
    }

    static String by(String actor, String entry) {
        if (entry.equals("[]")) return entry;
        check(entry.startsWith(actor + ":"), "wrong release actor: " + entry);
        return entry.substring(actor.length() + 1);
    }
}
