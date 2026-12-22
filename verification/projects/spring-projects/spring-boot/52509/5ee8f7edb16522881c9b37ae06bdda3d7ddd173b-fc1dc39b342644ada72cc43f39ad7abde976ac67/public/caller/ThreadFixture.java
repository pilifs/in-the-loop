import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.locks.LockSupport;

/**
 * One uniquely named platform thread held in a known state, with the JDK's own management view of it.
 * It uses the JDK alone, so no class of the module under review decides what state the fixture is in.
 */
final class ThreadFixture {
    static final ThreadMXBean BEAN = ManagementFactory.getThreadMXBean();

    /** The monitor the worker waits on or enters, or the blocker it parks on. */
    final Object target = new Object();
    final Thread worker;
    private volatile boolean released;

    /** kind: wait, timed-wait, park or enter. */
    ThreadFixture(String kind, String name) {
        Runnable body = switch (kind) {
            case "wait" -> () -> monitorWait(0L);
            case "timed-wait" -> () -> monitorWait(60_000L);
            case "park" -> () -> {
                while (!this.released) {
                    LockSupport.park(this.target);
                }
            };
            case "enter" -> this::enterMonitor;
            default -> throw new IllegalArgumentException(kind);
        };
        this.worker = new Thread(body, name);
        this.worker.setDaemon(true);
    }

    private void enterMonitor() {
        synchronized (this.target) {
            this.released = true;
        }
    }

    private void monitorWait(long timeout) {
        synchronized (this.target) {
            while (!this.released) {
                try {
                    this.target.wait(timeout);
                }
                catch (InterruptedException ex) {
                    return;
                }
            }
        }
    }

    String targetHex() {
        return Integer.toHexString(System.identityHashCode(this.target));
    }

    /** The management snapshot of the worker: state, top frame, the object it waits for and who owns that. */
    String describe(ThreadInfo info, Thread holder) {
        if (info == null) {
            return "no such thread";
        }
        StackTraceElement[] stack = info.getStackTrace();
        String top = (stack.length == 0) ? "none" : stack[0].getClassName() + "." + stack[0].getMethodName();
        LockInfo lock = info.getLockInfo();
        String waitsFor = (lock == null) ? "none"
                : ((lock.getIdentityHashCode() == System.identityHashCode(this.target)) ? "<target>"
                        : "<" + Integer.toHexString(lock.getIdentityHashCode()) + ">") + " (a " + lock.getClassName() + ")";
        long owner = info.getLockOwnerId();
        String ownedBy = (owner == -1) ? "none" : (owner == holder.threadId()) ? "holder" : "other";
        return "state=" + info.getThreadState() + " top=" + top + " lock=" + waitsFor + " owner=" + ownedBy;
    }

    /**
     * Sample the worker until three samples in a row equal the wanted description, for at most eight seconds.
     * Returns null once stable, and otherwise the last description seen.
     */
    String await(String wanted, Thread holder) throws InterruptedException {
        long deadline = System.nanoTime() + 8_000_000_000L;
        String seen = "never sampled";
        int stable = 0;
        while (System.nanoTime() < deadline) {
            seen = describe(BEAN.getThreadInfo(this.worker.threadId(), 4), holder);
            stable = seen.equals(wanted) ? stable + 1 : 0;
            if (stable == 3) {
                return null;
            }
            Thread.sleep(15);
        }
        return seen;
    }

    /** Let the worker go and wait for it to end. */
    void release() throws InterruptedException {
        this.released = true;
        if (this.worker.isAlive()) {
            if (!Thread.holdsLock(this.target)) {
                synchronized (this.target) {
                    this.target.notifyAll();
                }
            }
            LockSupport.unpark(this.worker);
            this.worker.join(5_000);
        }
    }
}
