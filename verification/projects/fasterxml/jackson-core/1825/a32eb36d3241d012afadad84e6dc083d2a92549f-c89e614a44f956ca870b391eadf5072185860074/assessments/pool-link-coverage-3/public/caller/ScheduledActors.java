import java.util.concurrent.CountDownLatch;
import tools.jackson.core.util.BufferRecycler;

/** Runs in the observed VM. Only the debugger calls publishCut and acquireLink, on the suspended thread. */
public final class ScheduledActors {
    static final PoolFixture fixture = new PoolFixture();
    static final CountDownLatch cut = new CountDownLatch(1);
    static final CountDownLatch linked = new CountDownLatch(1);
    static final CountDownLatch leftDone = new CountDownLatch(1);
    static String linkAnswer;
    static Throwable failure;

    public static void publishCut() { cut.countDown(); }
    public static void acquireLink() throws InterruptedException { linked.await(); }
    public static void publishSecond() { linked.countDown(); }
    public static void acquireFirst() throws InterruptedException { leftDone.await(); }
    static void firstPublished() { }
    static void linkPublished() { /* The debugger resumes the first release at this rendezvous. */ }

    static void release() {
        try {
            fixture.r.releaseToPool();
        } catch (RuntimeException e) {
            if (e != fixture.marker) throw e;
        }
    }

    public static void main(String[] args) throws Exception {
        boolean same = Boolean.parseBoolean(args[0]);
        String order = args[1];
        String first = args[2];
        String second = first.equals("L") ? "R" : "L";
        Thread.currentThread().setName(first);
        fixture.throwingActor = args[3];
        System.out.println("product " + BufferRecycler.class.getProtectionDomain().getCodeSource().getLocation());
        System.out.println("class " + PoolSchedule.productHash());
        PoolFixture.check(PoolFixture.link(fixture.r, fixture.a).equals("r"), "initial link identity");
        Thread other = new Thread(() -> {
            try {
                cut.await();
                try {
                    linkAnswer = PoolFixture.link(fixture.r, same ? fixture.a : fixture.b);
                } catch (IllegalStateException rejected) {
                    linkAnswer = rejected.getClass() == IllegalStateException.class ? "ISE" : rejected.getClass().getName();
                }
                if (!order.equals("after")) release();
                if (!order.equals("both-first")) {
                    linked.countDown();
                    linkPublished();
                }
                leftDone.await();
                if (order.equals("after")) release();
            } catch (Throwable t) {
                failure = t;
            }
        }, second);
        other.start();
        release();
        leftDone.countDown();
        firstPublished();
        other.join();
        if (failure != null) throw new AssertionError(failure);
        System.out.println("events " + String.join(" | ", fixture.events));
        String firstEntries = fixture.entries.stream().filter(e -> e.startsWith(first + ":"))
                .reduce((a, b) -> a + "," + b).orElse("[]");
        String drain = fixture.entries.stream().filter(e -> e.startsWith(second + ":"))
                .map(e -> PoolFixture.by(second, e)).reduce((a, b) -> a + "," + b).orElse("[]");
        System.out.println("answer link=" + linkAnswer + "|" + firstEntries + "|drain=" + drain
                + "|end=" + fixture.r.isLinkedWithPool());
    }
}
