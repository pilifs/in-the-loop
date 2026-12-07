import tools.jackson.core.util.BufferRecycler;

/** Controls at public API boundaries on the two original deployments. */
public final class PublicCaller {
    private static String duplicate(PoolFixture f) {
        String start = f.state();
        PoolFixture.check(f.release(f.r).equals("[]"), "empty release entered a pool");
        String empty = start + "," + f.state();
        String link = PoolFixture.link(f.r, f.a);
        String duplicate;
        try {
            duplicate = PoolFixture.link(f.r, f.b);
        } catch (RuntimeException e) {
            duplicate = e.getClass() == IllegalStateException.class ? "IllegalStateException" : e.getClass().getName();
        }
        String caught = f.state();
        String entry = PoolFixture.by("caller", f.release(f.r));
        PoolFixture.check(f.release(f.r).equals("[]"), "second release entered a pool");
        return "empty=" + empty + "|link=" + link + "|duplicate=" + duplicate + "," + caught
                + "|" + entry + "|end=" + f.state();
    }

    private static String adjacent(PoolFixture f) {
        PoolFixture.check("r".equals(PoolFixture.link(f.r, f.a)), "first link identity");
        byte[] m = f.r.allocByteBuffer(0);
        f.r.releaseByteBuffer(0, m);
        f.s = new BufferRecycler();
        PoolFixture.check("r".equals(PoolFixture.link(f.s, f.b)), "second link identity");
        String first = PoolFixture.by("caller", f.release(f.r));
        String read = f.r.isLinkedWithPool() + "," + f.s.isLinkedWithPool() + "," + f.a.count + "," + f.b.count
                + "," + (f.r.allocByteBuffer(0) == m ? "same-marker" : "other-marker");
        PoolFixture.check(f.release(f.r).equals("[]"), "second release of r entered a pool");
        String last = PoolFixture.by("caller", f.release(f.s));
        return "after-first=" + read + "|" + first + "," + last + "|end=" + f.r.isLinkedWithPool() + ","
                + f.s.isLinkedWithPool() + "," + f.a.count + "," + f.b.count + "|normal";
    }

    public static String observe(String[] args) throws Exception {
        Thread.currentThread().setName("caller");
        return switch (args[0]) {
            case "q3" -> duplicate(new PoolFixture());
            case "q4" -> adjacent(new PoolFixture());
            case "q19", "q20" -> LeafObserver.observe(args[0]);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
