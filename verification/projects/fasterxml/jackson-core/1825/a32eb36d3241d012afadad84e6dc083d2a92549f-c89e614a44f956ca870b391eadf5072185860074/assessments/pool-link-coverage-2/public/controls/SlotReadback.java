import java.lang.invoke.VarHandle;
import java.lang.reflect.Field;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

/** Read an original instance on the JVM before release and at its callback. */
public final class SlotReadback implements RecyclerPool<BufferRecycler> {
    final BufferRecycler r = new BufferRecycler();
    final Field slots = field("_slots");
    final Field index = field("_poolSlot");
    final Object[] before = (Object[]) slots.get(r);
    final int ix = index.getInt(r);
    int calls;

    SlotReadback() throws ReflectiveOperationException {}

    static Field field(String name) {
        try {
            Field f = BufferRecycler.class.getDeclaredField(name);
            f.setAccessible(true);
            return f;
        } catch (ReflectiveOperationException e) {
            throw new AssertionError(e);
        }
    }

    static void observed(String name, Object value) {
        System.out.println(name + "=" + value);
    }

    public BufferRecycler acquirePooled() {
        throw new AssertionError();
    }

    public void releasePooled(BufferRecycler x) {
        try {
            calls++;
            observed("sameArgument", x == r);
            observed("sameArray", slots.get(x) == before);
            observed("sameIndex", index.getInt(x) == ix);
            observed("nullAtEntry", before[ix] == null);
            observed("linkedAtEntry", x.isLinkedWithPool());
            observed("dispatchBci", StackWalker.getInstance().walk(frames -> frames
                    .filter(f -> f.getClassName().equals(BufferRecycler.class.getName())
                            && f.getMethodName().equals("releaseToPool"))
                    .findFirst().orElseThrow().getByteCodeIndex()));
        } catch (ReflectiveOperationException e) {
            throw new AssertionError(e);
        }
    }

    public static void main(String[] args) throws Exception {
        SlotReadback a = new SlotReadback();
        VarHandle handle = (VarHandle) field("SLOTS").get(null);
        observed("handleClass", handle.getClass().getName());
        observed("exchangeType", handle.accessModeType(VarHandle.AccessMode.GET_AND_SET).toMethodDescriptorString());
        observed("arrayType", a.before.getClass().getName());
        observed("length", a.before.length);
        observed("index", a.ix);
        observed("linkedIdentical", a.r.withPool(a) == a.r);
        observed("priorIsA", a.before[a.ix] == a);
        a.r.releaseToPool();
        observed("entriesOnA", a.calls);
        observed("nullAtReturn", a.before[a.ix] == null);
    }
}
