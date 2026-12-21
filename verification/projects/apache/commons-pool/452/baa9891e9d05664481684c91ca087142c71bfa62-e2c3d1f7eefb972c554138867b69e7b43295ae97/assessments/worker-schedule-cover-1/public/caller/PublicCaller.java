import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;
import org.apache.commons.pool2.impl.GenericObjectPool;
import org.apache.commons.pool2.impl.GenericObjectPoolConfig;

/**
 * The registered histories of Commons Pool #452 on the original GenericObjectPool: how many objects two preloads
 * leave in one idle place, which references a borrower then gets, which monitors the pool holds while it calls the
 * factory, and whom such a monitor keeps waiting. One history a JVM, named by its claim.
 *
 * Every history reads back the same way: the factory's creation count and getNumIdle() once the named calls have
 * returned, then exactly that many borrowObject() calls, each result compared by reference with the objects the
 * factory made. A gate that was not positively seen, a timeout or a failed call gives "unobserved(...)", which
 * matches no prediction.
 *
 * The factory, the wrapped token and the borrow-by-reference readback follow
 * examples/414-commons-pool-idle-validation/caller/PublicCaller.java (repository revision f4205bdfeb78).
 *
 * T1.1 to T1.15 are the histories of this comparison's first review, unchanged. T1.18 and T1.19 are added for its
 * reassessment: one passivation callback that throws once, inside a preload and inside a return.
 */
public class PublicCaller {
    static final String POOL = "org.apache.commons.pool2.impl.GenericObjectPool";
    static final long WAIT_SECONDS = 10;

    /** A pooled value with identity only. */
    static final class Token {
        final String label;
        Token(String label) { this.label = label; }
    }

    interface Hook { void at(Token token) throws Exception; }

    /** The monitor the fixture itself holds while it reads the thread's monitors: the positive check of the reading. */
    static final class Sentinel { }

    /** A factory that succeeds, makes a new object each time and records every creation and destruction. */
    static final class Recorder extends BasePooledObjectFactory<Token> {
        private final List<Token> created = new ArrayList<>();
        private final List<String> destroyed = new ArrayList<>();
        volatile Hook onCreate, onPassivate;

        /** A creation is labelled by the actor (the thread's name) when the thread is an actor, else by its order. */
        @Override public Token create() throws Exception {
            Token token;
            synchronized (created) {
                String actor = Thread.currentThread() instanceof Actor ? Thread.currentThread().getName() : null;
                String label = actor != null ? actor : String.valueOf((char) ('A' + created.size()));
                for (Token earlier : created) if (earlier.label.equals(label)) label += "'";
                token = new Token(label);
                created.add(token);
            }
            Hook hook = onCreate;
            if (hook != null) hook.at(token);
            return token;
        }
        @Override public PooledObject<Token> wrap(Token token) { return new DefaultPooledObject<>(token); }
        @Override public void passivateObject(PooledObject<Token> p) throws Exception {
            Hook hook = onPassivate;
            if (hook != null) hook.at(p.getObject());
        }
        @Override public void destroyObject(PooledObject<Token> p) {
            synchronized (destroyed) { destroyed.add(labelOf(p.getObject())); }
        }
        int creations() { synchronized (created) { return created.size(); } }
        String destructions() { synchronized (destroyed) { return list(destroyed); } }
        /** The label of the very object the factory made, or "?" for a reference it never made. */
        String labelOf(Token token) {
            synchronized (created) {
                for (Token known : created) if (known == token) return known.label;
            }
            return "?";
        }
    }

    /** A platform thread that exists and runs before the history starts, and makes one call when told to. */
    static final class Actor extends Thread {
        interface Call { void run() throws Exception; }
        final CountDownLatch go = new CountDownLatch(1), done = new CountDownLatch(1);
        private final Call call;
        volatile Throwable error;
        Actor(String name, Call call) {
            super(name);
            this.call = call;
            setDaemon(true);
            start();
        }
        @Override public void run() {
            try {
                go.await();
                call.run();
            } catch (Throwable thrown) {
                error = thrown;
            } finally {
                done.countDown();
            }
        }
        boolean finish() throws InterruptedException { return done.await(WAIT_SECONDS, TimeUnit.SECONDS); }
    }

    static String list(List<String> items) { return "[" + String.join(",", items) + "]"; }

    static GenericObjectPool<Token> pool(Recorder factory, int maxIdle, boolean lifo) {
        return pool(factory, maxIdle, lifo, 0);
    }

    /** The fixture's pool with a departure in minIdle: preparePool() asks for min(minIdle, maxIdle) idle objects. */
    static GenericObjectPool<Token> pool(Recorder factory, int maxIdle, boolean lifo, int minIdle) {
        GenericObjectPoolConfig<Token> config = new GenericObjectPoolConfig<>();
        config.setMaxTotal(2);
        config.setMaxIdle(maxIdle);
        config.setMinIdle(minIdle);
        config.setLifo(lifo);
        config.setBlockWhenExhausted(false);
        return new GenericObjectPool<>(factory, config);
    }

    /** created=N|idle=N|borrowed=[...]: the snapshot after the named calls, then exactly `idle` borrows by reference. */
    static String readback(GenericObjectPool<Token> pool, Recorder factory) throws Exception {
        int created = factory.creations(), idle = pool.getNumIdle();
        List<String> borrowed = new ArrayList<>();
        for (int i = 0; i < idle; i++) {
            try {
                borrowed.add(factory.labelOf(pool.borrowObject()));
            } catch (NoSuchElementException exhausted) {
                borrowed.add("none");
            }
        }
        String tuple = "created=" + created + "|idle=" + idle + "|borrowed=" + list(borrowed);
        return factory.creations() == created ? tuple : tuple + "|createdWhileDraining=" + (factory.creations() - created);
    }

    static String errors(Actor... actors) {
        List<String> seen = new ArrayList<>();
        for (Actor actor : actors) if (actor.error != null) seen.add(actor.getName() + ":" + actor.error.getClass().getName());
        return seen.isEmpty() ? "" : "|errors=" + list(seen);
    }

    /**
     * T1.1, T1.2, T1.6. The leader is held in its own successful passivateObject, just before that callback returns
     * and with no fixture lock held; the peer then makes its one call. The leader is released when the peer has
     * returned, or when the peer is seen BLOCKED entering addObject on a monitor the leader took in addObject.
     */
    static String gatedAdds(String leaderName, boolean lifo) throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, lifo);
        CountDownLatch held = new CountDownLatch(1), release = new CountDownLatch(1);
        Actor a = new Actor("A", pool::addObject), b = new Actor("B", pool::addObject);
        Actor leader = leaderName.equals("A") ? a : b, peer = leader == a ? b : a;
        factory.onPassivate = token -> {
            if (Thread.currentThread() == leader) {
                held.countDown();
                if (!release.await(3 * WAIT_SECONDS, TimeUnit.SECONDS)) throw new IllegalStateException("the leader was never released");
            }
        };
        try {
            leader.go.countDown();
            if (!held.await(WAIT_SECONDS, TimeUnit.SECONDS)) return "unobserved(the leader did not reach passivateObject)" + errors(a, b);
            peer.go.countDown();
            String gate = null;
            ThreadMXBean threads = ManagementFactory.getThreadMXBean();
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(WAIT_SECONDS);
            while (gate == null && System.nanoTime() < deadline) {
                if (peer.done.await(1, TimeUnit.MILLISECONDS)) gate = "peer-returned";
                else if (blockedOnLeader(threads, peer, leader)) gate = "peer-blocked";
            }
            if (gate == null) return "unobserved(the peer neither returned nor was seen blocked on the leader)" + errors(a, b);
            release.countDown();
            if (!a.finish() || !b.finish()) return "unobserved(a call did not return)" + errors(a, b);
            return readback(pool, factory) + errors(a, b) + "|gate=" + gate;
        } finally {
            release.countDown();
            pool.close();
        }
    }

    /** The peer is BLOCKED in GenericObjectPool.addObject on a monitor the leader owns and took in addObject. */
    static boolean blockedOnLeader(ThreadMXBean threads, Thread peer, Thread leader) {
        return blockedOn(threads, peer, leader, "addObject", "addObject");
    }

    /**
     * The peer is BLOCKED on a monitor the leader owns. With `peerIn`, the peer's top frame is that method of the
     * pool; with `takenIn`, the monitor is one the leader acquired in that method of the pool.
     */
    static boolean blockedOn(ThreadMXBean threads, Thread peer, Thread leader, String peerIn, String takenIn) {
        ThreadInfo waiting = threads.getThreadInfo(new long[] {peer.getId()}, true, false)[0];
        if (waiting == null || waiting.getThreadState() != Thread.State.BLOCKED || waiting.getLockOwnerId() != leader.getId()
                || waiting.getLockInfo() == null || waiting.getStackTrace().length == 0) return false;
        StackTraceElement top = waiting.getStackTrace()[0];
        if (peerIn != null && (!top.getClassName().equals(POOL) || !top.getMethodName().equals(peerIn))) return false;
        if (takenIn == null) return true;
        ThreadInfo owner = threads.getThreadInfo(new long[] {leader.getId()}, true, false)[0];
        if (owner == null) return false;
        for (MonitorInfo monitor : owner.getLockedMonitors()) {
            StackTraceElement frame = monitor.getLockedStackFrame();
            if (monitor.getIdentityHashCode() == waiting.getLockInfo().getIdentityHashCode()
                    && monitor.getClassName().equals(waiting.getLockInfo().getClassName())
                    && frame != null && frame.getClassName().equals(POOL) && frame.getMethodName().equals(takenIn)) return true;
        }
        return false;
    }

    /** T1.3, T1.4, T1.5. A's call returns before B's starts. */
    static String serialAdds(int maxIdle) throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, maxIdle, false);
        Actor a = new Actor("A", pool::addObject), b = new Actor("B", pool::addObject);
        try {
            a.go.countDown();
            if (!a.finish()) return "unobserved(A did not return)";
            b.go.countDown();
            if (!b.finish()) return "unobserved(B did not return)" + errors(a);
            return readback(pool, factory) + errors(a, b);
        } finally {
            pool.close();
        }
    }

    /** What one reading of the creating thread's monitors, taken inside the factory's create(), showed. */
    static final class MonitorReading implements Hook {
        final Sentinel sentinel = new Sentinel();
        final List<String> elsewhere = new ArrayList<>();
        boolean supported, sentinelSeen, addMonitor, underAdd, underBorrow;
        int readings;

        @Override public void at(Token token) { readHoldingSentinel(); }

        void readHoldingSentinel() {
            synchronized (sentinel) {
                ThreadMXBean threads = ManagementFactory.getThreadMXBean();
                supported = threads.isObjectMonitorUsageSupported();
                ThreadInfo mine = threads.getThreadInfo(new long[] {Thread.currentThread().getId()}, true, false)[0];
                readings++;
                for (MonitorInfo monitor : mine.getLockedMonitors()) {
                    StackTraceElement frame = monitor.getLockedStackFrame();
                    String where = frame == null ? "?" : frame.getClassName() + "." + frame.getMethodName();
                    if (monitor.getIdentityHashCode() == System.identityHashCode(sentinel) && monitor.getClassName().equals(Sentinel.class.getName())) {
                        sentinelSeen = where.equals(MonitorReading.class.getName() + ".readHoldingSentinel");
                    } else if (where.equals(POOL + ".addObject")) {
                        addMonitor = true;
                    } else {
                        elsewhere.add(monitor.getClassName() + "@" + where);
                    }
                }
                for (StackTraceElement frame : mine.getStackTrace()) {
                    if (frame.getClassName().equals(POOL) && frame.getMethodName().equals("addObject")) underAdd = true;
                    if (frame.getClassName().equals(POOL) && frame.getMethodName().equals("borrowObject")) underBorrow = true;
                }
            }
        }
        String text() {
            return "|sentinel=" + sentinelSeen + "|addMonitor=" + addMonitor + (elsewhere.isEmpty() ? "" : "|otherMonitors=" + list(elsewhere));
        }
    }

    /** T1.7. One add of A, with the creating thread's monitors read inside create(). */
    static String addWithMonitorReading() throws Exception {
        Recorder factory = new Recorder();
        MonitorReading reading = new MonitorReading();
        factory.onCreate = reading;
        GenericObjectPool<Token> pool = pool(factory, 1, false);
        try {
            pool.addObject();
            if (!reading.supported || reading.readings != 1 || !reading.underAdd || reading.underBorrow)
                return "unobserved(monitor reading: supported=" + reading.supported + " readings=" + reading.readings + " underAdd=" + reading.underAdd + ")";
            return readback(pool, factory) + reading.text();
        } finally {
            pool.close();
        }
    }

    /** T1.11. The same reading while one borrowObject() creates A from an empty pool. */
    static String borrowWithMonitorReading() throws Exception {
        Recorder factory = new Recorder();
        MonitorReading reading = new MonitorReading();
        factory.onCreate = reading;
        GenericObjectPool<Token> pool = pool(factory, 1, false);
        try {
            Token loan = pool.borrowObject();
            if (!reading.supported || reading.readings != 1 || !reading.underBorrow || reading.underAdd)
                return "unobserved(monitor reading: supported=" + reading.supported + " readings=" + reading.readings + " underBorrow=" + reading.underBorrow + ")";
            return "created=" + factory.creations() + "|idle=" + pool.getNumIdle() + "|borrowed=[" + factory.labelOf(loan) + "]|active=" + pool.getNumActive() + reading.text();
        } finally {
            pool.close();
        }
    }

    /** T1.8. Borrow A, then add B; while B is passivated, return A once on the same thread. */
    static String addWithNestedReturn() throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, false);
        try {
            Token a = pool.borrowObject();
            int[] nested = {0};
            String[] idleAfterNestedReturn = {"-"};
            factory.onPassivate = token -> {
                if (token != a && nested[0] == 0) {
                    nested[0]++;
                    pool.returnObject(a);
                    idleAfterNestedReturn[0] = String.valueOf(pool.getNumIdle());
                }
            };
            pool.addObject();
            if (nested[0] != 1 || !idleAfterNestedReturn[0].equals("1"))
                return "unobserved(nested return: calls=" + nested[0] + " idleAfterIt=" + idleAfterNestedReturn[0] + ")";
            return readback(pool, factory);
        } finally {
            pool.close();
        }
    }

    /** T1.10. Borrow A then B; the return of A completes before the return of B starts. */
    static String serialReturns() throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, false);
        try {
            Token a = pool.borrowObject(), b = pool.borrowObject();
            pool.returnObject(a);
            pool.returnObject(b);
            String destroyed = factory.destructions();
            return readback(pool, factory) + "|destroyed=" + destroyed;
        } finally {
            pool.close();
        }
    }

    /**
     * T1.13. Both actors call preparePool() on a pool that asks for one idle object (minIdle=1). The leader A is held
     * in its own successful create(), which the pool calls between its reading of the idle size and its insertion;
     * it is released when the peer has returned, or when the peer is seen BLOCKED on any monitor the leader owns.
     */
    static String gatedPrepares() throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, false, 1);
        CountDownLatch held = new CountDownLatch(1), release = new CountDownLatch(1);
        Actor leader = new Actor("A", pool::preparePool), peer = new Actor("B", pool::preparePool);
        factory.onCreate = token -> {
            if (Thread.currentThread() == leader) {
                held.countDown();
                if (!release.await(3 * WAIT_SECONDS, TimeUnit.SECONDS)) throw new IllegalStateException("the leader was never released");
            }
        };
        try {
            leader.go.countDown();
            if (!held.await(WAIT_SECONDS, TimeUnit.SECONDS)) return "unobserved(the leader did not reach create)" + errors(leader, peer);
            peer.go.countDown();
            String gate = null;
            ThreadMXBean threads = ManagementFactory.getThreadMXBean();
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(WAIT_SECONDS);
            while (gate == null && System.nanoTime() < deadline) {
                if (peer.done.await(1, TimeUnit.MILLISECONDS)) gate = "peer-returned";
                else if (blockedOn(threads, peer, leader, null, null)) gate = "peer-blocked";
            }
            if (gate == null) return "unobserved(the peer neither returned nor was seen blocked on the leader)" + errors(leader, peer);
            release.countDown();
            if (!leader.finish() || !peer.finish()) return "unobserved(a call did not return)" + errors(leader, peer);
            return readback(pool, factory) + errors(leader, peer) + "|gate=" + gate;
        } finally {
            release.countDown();
            pool.close();
        }
    }

    /** T1.14. The same pool (minIdle=1); A's preparePool() returns before B's starts. */
    static String serialPrepares() throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, false, 1);
        Actor a = new Actor("A", pool::preparePool), b = new Actor("B", pool::preparePool);
        try {
            a.go.countDown();
            if (!a.finish()) return "unobserved(A did not return)";
            b.go.countDown();
            if (!b.finish()) return "unobserved(B did not return)" + errors(a);
            return readback(pool, factory) + errors(a, b);
        } finally {
            pool.close();
        }
    }

    /**
     * T1.15. A's addObject() is held in its own successful passivateObject, as in the gated adds; B then makes one
     * nonblocking borrowObject() and keeps what it gets. A is released when B has returned, or when B is seen BLOCKED
     * in GenericObjectPool.create on a monitor A owns and took in addObject.
     */
    static String borrowDuringAdd() throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, false);
        CountDownLatch held = new CountDownLatch(1), release = new CountDownLatch(1);
        Token[] loan = {null};
        Actor adder = new Actor("A", pool::addObject), borrower = new Actor("B", () -> loan[0] = pool.borrowObject());
        factory.onPassivate = token -> {
            if (Thread.currentThread() == adder) {
                held.countDown();
                if (!release.await(3 * WAIT_SECONDS, TimeUnit.SECONDS)) throw new IllegalStateException("the preload was never released");
            }
        };
        try {
            adder.go.countDown();
            if (!held.await(WAIT_SECONDS, TimeUnit.SECONDS)) return "unobserved(the preload did not reach passivateObject)" + errors(adder, borrower);
            borrower.go.countDown();
            String gate = null;
            ThreadMXBean threads = ManagementFactory.getThreadMXBean();
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(WAIT_SECONDS);
            while (gate == null && System.nanoTime() < deadline) {
                if (borrower.done.await(1, TimeUnit.MILLISECONDS)) gate = "borrower-returned";
                else if (blockedOn(threads, borrower, adder, "create", "addObject")) gate = "borrower-blocked";
            }
            if (gate == null) return "unobserved(the borrower neither returned nor was seen blocked in create on the preload's addObject monitor)" + errors(adder, borrower);
            release.countDown();
            if (!adder.finish() || !borrower.finish()) return "unobserved(a call did not return)" + errors(adder, borrower);
            String kept = loan[0] == null ? "none" : factory.labelOf(loan[0]);
            return readback(pool, factory) + "|loan=" + kept + errors(adder, borrower) + "|gate=" + gate;
        } finally {
            release.countDown();
            pool.close();
        }
    }

    /** The exception the fixture arms: the first passivation of the object labelled A throws this very instance, once. */
    static final class Marker extends Exception {
        Marker() { super("the first passivation of A fails"); }
    }

    /** Arms the one failure. The count says how often the armed callback threw. */
    static int[] armFirstPassivationOfA(Recorder factory, Marker marker) {
        int[] thrown = {0};
        factory.onPassivate = token -> {
            if (thrown[0] == 0 && token.label.equals("A")) {
                thrown[0]++;
                throw marker;
            }
        };
        return thrown;
    }

    /** created=N|active=N|idle=N|destroyed=[...]: read once, right after the named call and before any borrow. */
    static String stateAfterFailure(GenericObjectPool<Token> pool, Recorder factory) {
        return "created=" + factory.creations() + "|active=" + pool.getNumActive() + "|idle=" + pool.getNumIdle() + "|destroyed=" + factory.destructions();
    }

    /** |borrow1=X|borrow2=Y: two borrowObject() calls with no return between them, each loan named by reference. */
    static String twoBorrows(GenericObjectPool<Token> pool, Recorder factory) {
        StringBuilder seen = new StringBuilder();
        for (int i = 1; i <= 2; i++) {
            String got;
            try {
                got = factory.labelOf(pool.borrowObject());
            } catch (Exception refused) {
                got = refused.getClass().getSimpleName();
            }
            seen.append("|borrow").append(i).append('=').append(got);
        }
        return seen.toString();
    }

    /** T1.18. One addObject() on an empty pool; the passivation of the object it creates throws the marker. */
    static String addWithFailedPassivation() throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, false);
        try {
            Marker marker = new Marker();
            int[] thrown = armFirstPassivationOfA(factory, marker);
            String add;
            try {
                pool.addObject();
                add = "normal";
            } catch (Throwable escaped) {
                add = escaped == marker ? "marker" : escaped.getClass().getName();
            }
            if (thrown[0] != 1) return "unobserved(the armed passivation threw " + thrown[0] + " times, add=" + add + ")";
            String state = stateAfterFailure(pool, factory);
            return "add=" + add + "|" + state + twoBorrows(pool, factory);
        } finally {
            pool.close();
        }
    }

    /** T1.19. Borrow A from the empty pool, arm the same failure, and return A: its passivation throws the marker. */
    static String returnWithFailedPassivation() throws Exception {
        Recorder factory = new Recorder();
        GenericObjectPool<Token> pool = pool(factory, 1, false);
        try {
            Token a = pool.borrowObject();
            Marker marker = new Marker();
            int[] thrown = armFirstPassivationOfA(factory, marker);
            String back;
            try {
                pool.returnObject(a);
                back = "normal";
            } catch (Throwable escaped) {
                back = escaped == marker ? "marker" : escaped.getClass().getName();
            }
            if (thrown[0] != 1) return "unobserved(the armed passivation threw " + thrown[0] + " times, return=" + back + ")";
            String state = stateAfterFailure(pool, factory);
            return "return=" + back + "|" + state + twoBorrows(pool, factory);
        } finally {
            pool.close();
        }
    }

    public static String observe(String[] args) throws Exception {
        switch (args[0]) {
            case "T1.1": return gatedAdds("A", false);
            case "T1.2": return gatedAdds("B", false);
            case "T1.3": return serialAdds(1);
            case "T1.4": return serialAdds(0);
            case "T1.5": return serialAdds(-1);
            case "T1.6": return gatedAdds("A", true);
            case "T1.7": return addWithMonitorReading();
            case "T1.8": return addWithNestedReturn();
            case "T1.9": return OverlappingReturns.scheduled();
            case "T1.10": return serialReturns();
            case "T1.11": return borrowWithMonitorReading();
            case "T1.13": return gatedPrepares();
            case "T1.14": return serialPrepares();
            case "T1.15": return borrowDuringAdd();
            case "T1.18": return addWithFailedPassivation();
            case "T1.19": return returnWithFailedPassivation();
            default: throw new IllegalArgumentException("no registered history " + args[0]);
        }
    }
}
