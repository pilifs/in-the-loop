import java.util.concurrent.Callable;
import java.util.concurrent.FutureTask;
import tools.jackson.core.util.BufferRecycler;

public class PublicCaller {
    private static String on(String actor, Callable<String> action) throws Exception {
        FutureTask<String> task = new FutureTask<>(action);
        Thread t = new Thread(task, actor);
        t.start();
        t.join();
        return task.get();
    }

    private static String reverse(PoolFixture f) throws Exception {
        PoolFixture.check("r".equals(PoolFixture.link(f.r, f.a)), "initial link identity");
        String first = on("L", () -> f.release(f.r));
        String rest = on("R", () -> {
            String link = PoolFixture.link(f.r, f.b);
            return "link=" + link + "|drain=" + PoolFixture.by("R", f.release(f.r));
        });
        return first + "|" + rest + "|end=" + f.r.isLinkedWithPool();
    }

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

    private static String nullOnOccupied(PoolFixture f) {
        PoolFixture.check("r".equals(PoolFixture.link(f.r, f.a)), "initial link identity");
        String handler;
        try {
            try {
                handler = PoolFixture.link(f.r, null) + "|normal";
            } catch (IllegalStateException duplicate) {
                handler = (duplicate.getClass() == IllegalStateException.class ? "IllegalStateException" : duplicate.getClass().getName())
                        + "|duplicate-handler";
            }
        } catch (RuntimeException other) {
            handler = (other.getClass() == NullPointerException.class ? "NullPointerException" : other.getClass().getName())
                    + "|outer-handler";
        }
        String caught = f.state();
        String entry = PoolFixture.by("caller", f.release(f.r));
        return handler + "|" + caught + "," + f.state() + "|" + entry + "|normal-release";
    }

    private static String throwing(PoolFixture f) {
        f.throwingActor = "caller";
        String link = PoolFixture.link(f.r, f.a);
        String thrown;
        try {
            f.r.releaseToPool();
            thrown = "normal";
        } catch (RuntimeException e) {
            thrown = e == f.marker ? "same-E" : e.getClass().getName();
        }
        String caught = f.state();
        String first = PoolFixture.by("caller", String.join(",", f.entries));
        String retry = f.release(f.r);
        String relink = PoolFixture.link(f.r, f.a);
        String last = PoolFixture.by("caller", f.release(f.r));
        PoolFixture.check(f.events.equals(java.util.List.of("enter caller:" + first, "throw caller:" + first,
                "enter caller:" + last, "return caller:" + last)), "callback exit order: " + f.events);
        return "link=" + link + "|" + first + "|throw=" + thrown + "|catch=" + caught
                + "|retry=" + (retry.equals("[]") ? "silent" : retry) + "|relink=" + relink + "|" + last
                + "|end=" + f.state();
    }

    public static String observe(String[] args) throws Exception {
        Thread.currentThread().setName("caller");
        PoolFixture f = new PoolFixture();
        return switch (args[0]) {
            case "q1", "q5" -> PoolSchedule.run(args[0].equals("q5"), "after", "L", "none", null);
            case "q2" -> reverse(f);
            case "q3" -> duplicate(f);
            case "q4" -> adjacent(f);
            case "q6" -> nullOnOccupied(f);
            case "q7" -> throwing(f);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
