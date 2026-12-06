import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

public final class LinkedRelease implements RecyclerPool<BufferRecycler> {
    private int entries;
    private BufferRecycler received;
    private boolean linkedAtEntry;

    @Override public BufferRecycler acquirePooled() {
        throw new AssertionError();
    }

    @Override public void releasePooled(BufferRecycler x) {
        received = x;
        entries++;
        linkedAtEntry = x.isLinkedWithPool();
    }

    public static int firstRelease(int code) {
        BufferRecycler r = new BufferRecycler();
        LinkedRelease a = new LinkedRelease();
        BufferRecycler returned = r.withPool(a);
        boolean installed = r.isLinkedWithPool();
        r.releaseToPool();
        return returned == r && installed && a.entries == 1 && a.received == r
                && !a.linkedAtEntry && !r.isLinkedWithPool() ? 1 : 0;
    }
}
