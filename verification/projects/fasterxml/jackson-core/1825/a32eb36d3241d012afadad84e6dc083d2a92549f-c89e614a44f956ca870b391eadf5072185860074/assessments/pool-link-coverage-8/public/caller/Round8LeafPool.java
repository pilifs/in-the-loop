import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

/** The observer is outside this class. Returning from this callback has no application effect. */
public final class Round8LeafPool implements RecyclerPool<BufferRecycler> {
    @Override public BufferRecycler acquirePooled() { throw new AssertionError("no acquire in this domain"); }
    @Override public void releasePooled(BufferRecycler recycler) { }
    @Override public String toString() { return "pool"; }
}
