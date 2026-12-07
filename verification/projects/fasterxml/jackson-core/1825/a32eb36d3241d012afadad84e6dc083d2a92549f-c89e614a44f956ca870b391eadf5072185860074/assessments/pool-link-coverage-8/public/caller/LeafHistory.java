import java.nio.file.Path;
import tools.jackson.core.util.BufferRecycler;

/** Serial callers. The debugger identifies the objects using these four references in the target VM. */
public final class LeafHistory {
    static final BufferRecycler r = new BufferRecycler(), s = new BufferRecycler();
    static final Round8LeafPool a = new Round8LeafPool(), b = new Round8LeafPool();

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        Thread.currentThread().setName("leaf-caller");
        require(BufferRecycler.class.getClassLoader() == Round8LeafPool.class.getClassLoader()
                && Round8LeafPool.class.getClassLoader() == ClassLoader.getSystemClassLoader(), "defining loader");
        for (Class<?> type : new Class<?>[]{BufferRecycler.class, Round8LeafPool.class}) {
            System.out.println(type.getSimpleName() + "="
                    + Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath());
        }
        if (args[0].equals("q19")) {
            r.releaseToPool();
            require(r.withPool(a) == r, "first link return");
            try {
                r.withPool(b);
                throw new AssertionError("occupied link returned");
            } catch (IllegalStateException e) {
                require(e.getClass() == IllegalStateException.class && r.isLinkedWithPool(), "occupied link exit");
            }
            r.releaseToPool();
            require(r.withPool(a) == r, "second link return");
            r.releaseToPool();
            require(!r.isLinkedWithPool(), "final owner");
            System.out.println("links=r,r|duplicate=IllegalStateException|end=" + r.isLinkedWithPool());
        } else if (args[0].equals("q20")) {
            require(r.withPool(a) == r, "link r");
            s.releaseToPool();
            require(s.withPool(b) == s, "link s");
            s.releaseToPool();
            boolean before = r.isLinkedWithPool();
            s.releaseToPool();
            before &= r.isLinkedWithPool() && !s.isLinkedWithPool();
            r.releaseToPool();
            System.out.println("rLinkedUntilLast=" + before + "|end=" + r.isLinkedWithPool() + "," + s.isLinkedWithPool());
        } else {
            throw new IllegalArgumentException(args[0]);
        }
    }
}
