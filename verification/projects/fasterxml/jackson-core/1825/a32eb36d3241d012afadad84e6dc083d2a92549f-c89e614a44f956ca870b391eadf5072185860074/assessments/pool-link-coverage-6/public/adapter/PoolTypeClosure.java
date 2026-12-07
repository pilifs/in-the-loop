import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

/** Observe the four defining classes on the original fixed deployment and exercise real serial callbacks. */
public final class PoolTypeClosure {
    private static void record(Class<?> type, Path expected, ClassLoader loader) throws Exception {
        PoolFixture.check(Class.forName(type.getName(), false, loader) == type
                && type.getClassLoader() == loader, "unexpected defining loader");
        Path location = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        PoolFixture.check(location.toRealPath().equals(expected.toRealPath()), "unexpected code source");
        String internal = type.getName().replace('.', '/');
        try (var stream = type.getResourceAsStream("/" + internal + ".class")) {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(stream.readAllBytes());
            System.out.println(internal + " " + HexFormat.of().formatHex(hash));
        }
    }

    public static void main(String[] args) throws Exception {
        var f = new PoolFixture();
        var loader = f.r.getClass().getClassLoader();
        PoolFixture.check(loader == ClassLoader.getSystemClassLoader()
                && f.r.getClass() == BufferRecycler.class && f.a != f.b
                && f.a.getClass() == f.b.getClass(), "different deployment or identities");
        var jar = Path.of(args[0]);
        record(BufferRecycler.class, jar, loader);
        record(RecyclerPool.class, jar, loader);
        record(f.a.getClass(), Path.of(args[1]), loader);
        record(RecyclerPool.WithPool.class, jar, loader);
        var erased = f.a.getClass().getDeclaredMethod("releasePooled", RecyclerPool.WithPool.class);
        var typed = f.a.getClass().getDeclaredMethod("releasePooled", BufferRecycler.class);
        PoolFixture.check(erased.isBridge() && erased.isSynthetic() && !typed.isBridge()
                && RecyclerPool.WithPool.class.cast(f.r) == f.r && BufferRecycler.class.cast(f.r) == f.r,
                "forwarding bridge or argument identity");
        System.out.println("loader=" + loader.getName() + " " + loader.getClass().getName());
        PoolFixture.check(f.release(f.r).equals("[]"), "empty callback");
        System.out.println("empty=silent");
        for (var p : new PoolFixture.Pool[] {f.a, f.b}) {
            PoolFixture.check(RecyclerPool.class.cast(p) == p && f.r.withPool(p) == f.r, "pool identity");
            String event = PoolFixture.by(Thread.currentThread().getName(), f.release(f.r));
            PoolFixture.check(event.equals(p.name + "(r,false)"), "callback receiver or argument");
            System.out.println("typed=" + event);
        }
    }
}
