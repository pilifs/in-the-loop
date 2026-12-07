import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import tools.jackson.core.util.BufferRecycler;
import tools.jackson.core.util.RecyclerPool;

/** Bind the narrowed return to the classes and the two pool objects of the original caller. */
public final class PoolReturnType {
    private static void recordClass(String label, Class<?> type, Path location, ClassLoader loader)
            throws Exception {
        PoolFixture.check(type.getClassLoader() == loader, label + " defining loader");
        Path source = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
        PoolFixture.check(source.equals(location.toRealPath()), label + " code source");
        String name = type.getName().replace('.', '/') + ".class";
        try (var resource = type.getResourceAsStream("/" + name)) {
            byte[] sha = MessageDigest.getInstance("SHA-256").digest(resource.readAllBytes());
            System.out.println(label + "=" + type.getName() + " " + HexFormat.of().formatHex(sha));
        }
    }

    public static void main(String[] args) throws Exception {
        Path jar = Path.of(args[0]);
        Path caller = Path.of(args[1]);
        PoolFixture f = new PoolFixture();
        Class<?> owner = f.r.getClass();
        ClassLoader loader = owner.getClassLoader();
        Class<?> target = Class.forName("tools.jackson.core.util.RecyclerPool", false, loader);
        PoolFixture.check(owner == BufferRecycler.class && target == RecyclerPool.class
                && loader == ClassLoader.getSystemClassLoader(), "return type in defining loader");
        recordClass("receiver", owner, jar, loader);
        recordClass("returnType", target, jar, loader);
        recordClass("poolClass", f.a.getClass(), caller, loader);
        PoolFixture.check(f.a != f.b && f.a.getClass() == f.b.getClass(), "two distinct pool identities");
        PoolFixture.check(f.r != null && f.release(f.r).equals("[]"), "empty release");
        for (PoolFixture.Pool pool : new PoolFixture.Pool[] {f.a, f.b}) {
            PoolFixture.check(target.isAssignableFrom(pool.getClass()) && target.isInstance(pool)
                    && target.cast(pool) == pool, "narrowed exchange result for " + pool.name);
            PoolFixture.check(f.r.withPool(pool) == f.r, "successful link");
            String entry = PoolFixture.by(Thread.currentThread().getName(), f.release(f.r));
            PoolFixture.check(entry.equals(pool.name + "(r,false)") && !f.r.isLinkedWithPool(), "returned owner");
            System.out.println("return" + pool.name + "=" + entry);
        }
        System.out.println("loader=" + loader.getName() + " " + loader.getClass().getName());
        System.out.println("distinct=true");
        System.out.println("empty=silent");
    }
}
