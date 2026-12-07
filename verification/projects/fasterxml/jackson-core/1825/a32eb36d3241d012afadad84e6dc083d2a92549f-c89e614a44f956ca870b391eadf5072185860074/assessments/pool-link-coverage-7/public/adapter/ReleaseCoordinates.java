import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;
import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.List;
import tools.jackson.core.util.BufferRecycler;

/** Check the identities supplying two public release frames on the original fixed deployment. */
public final class ReleaseCoordinates {
    private static Field field(String name, Class<?> type, boolean isStatic) throws Exception {
        Field field = BufferRecycler.class.getDeclaredField(name);
        int flags = field.getModifiers();
        PoolFixture.check(field.getDeclaringClass() == BufferRecycler.class && field.getType() == type
                && Modifier.isFinal(flags) && Modifier.isStatic(flags) == isStatic && !Modifier.isVolatile(flags),
                "field declaration " + name);
        field.setAccessible(true);
        return field;
    }

    public static void main(String[] args) throws Exception {
        var owner = BufferRecycler.class;
        var loader = owner.getClassLoader();
        var source = Path.of(owner.getProtectionDomain().getCodeSource().getLocation().toURI());
        PoolFixture.check(loader == ClassLoader.getSystemClassLoader() && source.toRealPath().equals(Path.of(args[0]).toRealPath())
                && Class.forName(owner.getName(), false, loader) == owner, "fixed class source and loader");
        try (var bytes = owner.getResourceAsStream("BufferRecycler.class")) {
            System.out.println("owner=" + HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes.readAllBytes())));
        }
        Field slots = field("_slots", Object[].class, false);
        Field index = field("_poolSlot", int.class, false);
        Field handles = field("SLOTS", VarHandle.class, true);
        VarHandle handle = (VarHandle) handles.get(null);
        var mode = VarHandle.AccessMode.GET_AND_SET;
        PoolFixture.check(handle.getClass().getClassLoader() == null && handle.varType() == Object.class
                && handle.coordinateTypes().equals(List.of(Object[].class, int.class)) && handle.isAccessModeSupported(mode)
                && handle.accessModeType(mode).equals(MethodType.methodType(Object.class, Object[].class, int.class, Object.class)),
                "reference-array exchange signature");
        System.out.println("loader=" + loader.getName() + " " + loader.getClass().getName());
        System.out.println("handle=" + handle.getClass().getName() + " " + mode + " " + handle.accessModeType(mode).descriptorString());
        for (String initial : List.of("A", "B", "empty")) {
            var f = new PoolFixture();
            f.s = new BufferRecycler();
            Object[] cells = (Object[]) slots.get(f.r), other = (Object[]) slots.get(f.s);
            int i = index.getInt(f.r), j = index.getInt(f.s);
            PoolFixture.check(f.r.getClass() == owner && f.s.getClass() == owner && f.a != f.b
                    && cells.getClass() == Object[].class && other.getClass() == Object[].class && cells != other
                    && cells.length == 73 && other.length == 73 && i == 32 && j == i, "default receiver coordinates");
            PoolFixture.Pool selected = initial.equals("A") ? f.a : initial.equals("B") ? f.b : null;
            if (selected != null) PoolFixture.check(f.r.withPool(selected) == f.r, "public installation");
            PoolFixture.Pool separate = selected == f.b ? f.a : f.b;
            PoolFixture.check(f.s.withPool(separate) == f.s, "other installation");
            byte[] marker = f.r.allocByteBuffer(0);
            f.r.releaseByteBuffer(0, marker);
            PoolFixture.check(cells[i] == selected && handle.getVolatile(cells, i) == selected
                    && other[j] == separate && cells[i+1] == marker, "owner and adjacent identities before release");
            String entry = PoolFixture.by(Thread.currentThread().getName(), f.release(f.r));
            PoolFixture.check(entry.equals(selected == null ? "[]" : initial + "(r,false)") && f.release(f.r).equals("[]")
                    && cells[i] == null && handle.getVolatile(cells, i) == null && other[j] == separate
                    && f.s.isLinkedWithPool() && !f.r.isLinkedWithPool() && cells[i+1] == marker
                    && slots.get(f.r) == cells && slots.get(f.s) == other && index.getInt(f.r) == i
                    && handles.get(null) == handle && f.r.allocByteBuffer(0) == marker, "field or neighbor changed");
            System.out.println(initial + " length=" + cells.length + " index=" + i + " adjacent=" + (i+1)
                    + " distinct-array=true stable-fields=true separate-owner=true typed=" + entry);
        }
    }
}
