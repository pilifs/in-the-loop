import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;
import java.lang.reflect.Modifier;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.List;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

/** Observe the loaded class definitions, original coordinates and complete occupied exception on the repair. */
public final class LeafCoordinates {
    public static void main(String[] args) throws Exception {
        var original = BufferRecycler.class;
        var loader = original.getClassLoader();
        var fixture = Round8LeafPool.class;
        LeafHistory.require(loader == ClassLoader.getSystemClassLoader() && loader == fixture.getClassLoader()
                && Path.of(original.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath()
                        .equals(Path.of(args[0]).toRealPath())
                && Path.of(fixture.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath()
                        .equals(Path.of(args[1]).toRealPath())
                && Modifier.isFinal(fixture.getModifiers()), "original and exact leaf sources");
        var array = original.getDeclaredField("_slots");
        var index = original.getDeclaredField("_poolSlot");
        var field = original.getDeclaredField("SLOTS");
        for (var f : List.of(array, index, field)) {
            LeafHistory.require(Modifier.isFinal(f.getModifiers()) && Modifier.isStatic(f.getModifiers()) == f.equals(field),
                    "coordinate field " + f.getName());
            f.setAccessible(true);
        }
        var handle = (VarHandle) field.get(null);
        LeafHistory.require(array.getType() == Object[].class && index.getType() == int.class
                && field.getType() == VarHandle.class && handle.varType() == Object.class
                && handle.getClass() == MethodHandles.arrayElementVarHandle(Object[].class).getClass()
                && handle.getClass().getClassLoader() == null
                && handle.coordinateTypes().equals(List.of(Object[].class, int.class)), "array element handle");
        var cas = VarHandle.AccessMode.COMPARE_AND_SET;
        var exchange = VarHandle.AccessMode.GET_AND_SET;
        LeafHistory.require(handle.isAccessModeSupported(cas) && handle.isAccessModeSupported(exchange)
                && handle.accessModeType(cas).equals(MethodType.methodType(boolean.class, Object[].class, int.class,
                        Object.class, Object.class))
                && handle.accessModeType(exchange).equals(MethodType.methodType(Object.class, Object[].class,
                        int.class, Object.class)), "access signatures");
        for (Class<?> type : List.of(original, RecyclerPool.class, RecyclerPool.WithPool.class, fixture,
                java.util.Objects.class, String.class, IllegalStateException.class, handle.getClass(),
                java.lang.invoke.StringConcatFactory.class)) {
            try (var bytes = type.getResourceAsStream("/" + type.getName().replace('.', '/') + ".class")) {
                LeafHistory.require(type.getClassLoader() == (type.getName().startsWith("java.") ? null : loader),
                        "defining class loader " + type.getName());
                System.out.println(type.getName() + "="
                        + HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes.readAllBytes())));
            }
        }
        var r = new BufferRecycler();
        var s = new BufferRecycler();
        var a = new Round8LeafPool();
        var b = new Round8LeafPool();
        Object[] cells = (Object[]) array.get(r), other = (Object[]) array.get(s);
        LeafHistory.require(cells != other && cells.getClass() == Object[].class && cells.length == 73
                && index.getInt(r) == 32 && index.getInt(s) == 32 && cells[32] == null && other[32] == null,
                "fresh coordinates");
        byte[] marker = r.allocByteBuffer(0);
        r.releaseByteBuffer(0, marker);
        LeafHistory.require(r.withPool(a) == r && s.withPool(b) == s && cells[32] == a && other[32] == b,
                "independent installations");
        try {
            r.withPool(b);
            throw new AssertionError("missing exception");
        } catch (IllegalStateException occupied) {
            LeafHistory.require(occupied.getClass() == IllegalStateException.class
                    && "BufferRecycler already linked to pool: pool".equals(occupied.getMessage())
                    && handle.getVolatile(cells, 32) == a, "formatted rejection and incumbent");
        }
        r.releaseToPool();
        LeafHistory.require(array.get(r) == cells && index.getInt(r) == 32 && field.get(null) == handle
                && handle.getVolatile(cells, 32) == null && other[32] == b && cells[33] == marker,
                "fixed coordinates after public exit");
        System.out.println("coordinates=app-loader,bootstrap-array-handle,strong-CAS,clearing-exchange,73,32,guard-33");
        System.out.println("occupied-exit=IllegalStateException|BufferRecycler already linked to pool: pool");
    }
}
