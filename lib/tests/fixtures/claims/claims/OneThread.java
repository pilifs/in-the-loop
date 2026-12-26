package claims;

import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantReadWriteLock;

/** What one thread sees of the JDK's atomic numbers, its read-write lock, a concurrent set and the clock. */
public final class OneThread {
    public static boolean ints(int start, int by) {
        AtomicInteger a = new AtomicInteger(start);
        if (a.incrementAndGet() != start + 1 || a.getAndDecrement() != start + 1 || a.addAndGet(by) != start + by || a.getAndSet(7) != start + by) return false;
        if (a.compareAndSet(8, 9) || !a.compareAndSet(7, by) || a.get() != by || a.intValue() != by) return false;
        a.set(3);
        a.lazySet(4);
        return a.getPlain() == 4 && new AtomicInteger().get() == 0;
    }

    public static boolean longs(long start, long by) {
        AtomicLong a = new AtomicLong(start);
        return a.getAndAdd(by) == start && a.decrementAndGet() == start + by - 1 && !a.compareAndSet(start + by, 0)
            && a.compareAndSet(start + by - 1, 0) && a.get() == 0;
    }

    public static boolean flags(boolean on) {
        AtomicBoolean a = new AtomicBoolean(on);
        if (a.get() != on || a.compareAndSet(!on, on) || !a.compareAndSet(on, !on) || a.getAndSet(on) == on) return false;
        a.set(false);
        return !a.get() && !new AtomicBoolean().get();
    }

    /** Two atomics are two numbers, and one that wraps does. */
    public static boolean grows(int start) {
        AtomicInteger a = new AtomicInteger(start), b = new AtomicInteger(start);
        return a.incrementAndGet() > b.get();
    }

    /** An atomic counts with the loop that counts it, however often it goes round. */
    public static boolean counted(int n) {
        AtomicInteger a = new AtomicInteger();
        for (int i = 0; i < n; i++) a.incrementAndGet();
        return a.get() == Math.max(n, 0);
    }

    /** A lock made before a loop and first taken in one of its later iterations: its classes were ready when it was made. */
    public static boolean taken(int n) {
        ReentrantReadWriteLock lock = new ReentrantReadWriteLock();
        int times = 0;
        for (int i = 0; i < n; i++) {
            if (i > 5) lock.writeLock().lock();
            times++;
            if (i > 5) lock.writeLock().unlock();
        }
        return times == Math.max(n, 0) && !lock.isWriteLocked();
    }

    public static boolean guarded(boolean fair) {
        ReentrantReadWriteLock lock = fair ? new ReentrantReadWriteLock(true) : new ReentrantReadWriteLock();
        lock.readLock().lock();
        lock.readLock().lock();
        if (lock.getReadLockCount() != 2 || lock.getReadHoldCount() != 2 || lock.writeLock().tryLock()) return false;
        lock.readLock().unlock();
        lock.readLock().unlock();
        lock.writeLock().lock();
        lock.readLock().lock();
        if (!lock.isWriteLockedByCurrentThread() || lock.getReadLockCount() != 1) return false;
        lock.writeLock().unlock();
        lock.readLock().unlock();
        return lock.getReadLockCount() == 0 && !lock.isWriteLocked();
    }

    public static boolean unbalanced(boolean write) {
        ReentrantReadWriteLock lock = new ReentrantReadWriteLock();
        try {
            if (write) lock.writeLock().unlock();
            else lock.readLock().unlock();
            return false;
        } catch (IllegalMonitorStateException expected) {
            return true;
        }
    }

    /** Keys hashed by identity: where they go is the JVM's to say, what the set holds is not. */
    public static boolean registered() {
        Set<Object> set = ConcurrentHashMap.newKeySet();
        Object a = new Object(), b = new Object();
        return set.add(a) && set.add(b) && !set.add(a) && !set.add(b);
    }

    public static boolean clock() {
        Instant now = Instant.now();
        FileTime time = FileTime.from(now);
        return now.getNano() >= 0 && now.getNano() < 1_000_000_000 && now.equals(now) && time.toInstant() == now;
    }

    /** Two readings of a wall clock may agree, and nothing says they do. */
    public static boolean stands() {
        return Instant.now().getEpochSecond() == Instant.now().getEpochSecond();
    }

    public static boolean alwaysFresh() {
        return Instant.now() != Instant.EPOCH;
    }

    public static void main(String[] args) {
        if (Instant.ofEpochSecond(0, 0) != Instant.EPOCH) throw new AssertionError("epoch identity");
        if (!ints(5, 3) || !ints(Integer.MAX_VALUE, -1) || !longs(1, 2) || !flags(true) || !flags(false) || !grows(1) || grows(Integer.MAX_VALUE)
            || !counted(9) || !counted(-1) || !taken(9) || !guarded(true) || !guarded(false) || !unbalanced(true) || !unbalanced(false) || !registered() || !clock()) throw new AssertionError();
    }
}
