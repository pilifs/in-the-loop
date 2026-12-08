import java.io.IOException;
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.apache.hadoop.io.erasurecode.ErasureCoderOptions;
import org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil;
import org.apache.hadoop.io.erasurecode.rawcoder.EmptyChunkCalls;
import org.apache.hadoop.io.erasurecode.rawcoder.RSRawEncoder;
import org.apache.hadoop.io.erasurecode.rawcoder.TestCoderUtil;

/**
 * The registered histories of Hadoop #8518 on the original hadoop-common archive: how long an array each of two
 * callers of CoderUtil.getEmptyChunk(int) is given, how long the shared zero array is afterwards, and what the
 * public Reed-Solomon encoder leaves in a caller's parity output. One history a JVM, named by its claim, so every
 * history starts from the class's own 4,096-byte array.
 *
 * L asks for 8,194 bytes and S for 4,097. The cache's length is read by EmptyChunkCalls.capacity(), a field read
 * that calls nothing of CoderUtil. A gate that was not positively seen, a timeout or a failed call gives
 * "unobserved(...)", which matches no prediction.
 */
public class PublicCaller {
    static final int LARGE = 8194, SMALL = 4097;
    static final byte FILL = 90;
    static final long WAIT_SECONDS = 10;
    static final String HELPER = "org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil";

    public static String observe(String[] args) throws Exception {
        // Every history loads the helper class in this JVM, so the launcher can check which archive supplied it.
        CoderUtil.class.getProtectionDomain();
        switch (args[0]) {
            case "T4.1": return ownerThenWaiter(LARGE, SMALL);
            case "T4.2": return ownerThenWaiter(SMALL, LARGE);
            case "T4.3": return ownerThenWaiter(SMALL, SMALL);
            case "T4.4": return arrays(encoder(), LARGE) + "," + arrays(encoder(), SMALL);
            case "T4.5": return buffers(encoder(), LARGE) + "|" + buffers(encoder(), SMALL);
            case "T4.6": return landedTest();
            case "T4.8": return overlappingEncodes();
            case "T4.9": return DirectedShortReturn.scheduled("helper");
            case "T4.10": return DirectedShortReturn.scheduled("encode");
            case "T4.11": return directBuffers(encoder(), LARGE) + "|" + directBuffers(encoder(), SMALL);
            case "T4.12": return DirectedShortReturn.scheduled("direct");
            default: throw new IllegalArgumentException("no such history: " + args[0]);
        }
    }

    static RSRawEncoder encoder() {
        return new RSRawEncoder(new ErasureCoderOptions(2, 1));
    }

    /** A platform thread that exists and waits before the history starts, and makes one call when told to. */
    static final class Actor extends Thread {
        interface Call { void run() throws Exception; }
        final CountDownLatch go = new CountDownLatch(1);
        private final Call call;
        volatile Throwable error;
        volatile long endedAt;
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
                endedAt = System.nanoTime();
            }
        }
        /** True once the thread waits at its own latch: it is running and has made no call. */
        boolean waiting() throws InterruptedException {
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(WAIT_SECONDS);
            while (getState() != State.WAITING && System.nanoTime() < deadline) Thread.sleep(1);
            return getState() == State.WAITING;
        }
    }

    /**
     * T4.1 to T4.3: the owner holds the class monitor of CoderUtil, the waiter calls the helper and is seen blocked
     * on that monitor inside getEmptyChunk, the owner then makes its whole call and only then leaves the monitor.
     * A waiter standing at that monitor has already found the initial array too short: nothing has stored yet.
     * Gives "owner length,waiter length,final capacity|initial=N|gate=waiter-blocked".
     */
    static String ownerThenWaiter(int ownerLength, int waiterLength) throws Exception {
        int initial = EmptyChunkCalls.capacity();
        byte[][] returned = new byte[2][];
        long[] returnedAt = new long[2];
        String[] gate = {"not reached"};
        Actor waiter = new Actor("waiter", () -> {
            returned[1] = EmptyChunkCalls.emptyChunk(waiterLength);
            returnedAt[1] = System.nanoTime();
        });
        Actor owner = new Actor("owner", () -> {
            synchronized (CoderUtil.class) {
                waiter.go.countDown();
                gate[0] = blockedOnHelperMonitor(waiter, Thread.currentThread());
                if (gate[0].equals("waiter-blocked")) {
                    returned[0] = EmptyChunkCalls.emptyChunk(ownerLength);
                    returnedAt[0] = System.nanoTime();
                }
            }
        });
        if (!owner.waiting() || !waiter.waiting()) return "unobserved(an actor was not running before the history)";
        owner.go.countDown();
        owner.join(TimeUnit.SECONDS.toMillis(WAIT_SECONDS * 2));
        waiter.join(TimeUnit.SECONDS.toMillis(WAIT_SECONDS));
        if (owner.isAlive() || waiter.isAlive()) return "unobserved(a call did not return: gate=" + gate[0] + ")";
        if (owner.error != null || waiter.error != null) return "unobserved(owner threw " + owner.error + ", waiter threw " + waiter.error + ")";
        if (!gate[0].equals("waiter-blocked")) return "unobserved(gate: " + gate[0] + ")";
        if (returnedAt[0] >= returnedAt[1]) return "unobserved(the waiter returned before the owner)";
        int capacity = EmptyChunkCalls.capacity();
        return returned[0].length + "," + returned[1].length + "," + capacity + "|initial=" + initial + "|gate=" + gate[0];
    }

    /**
     * "waiter-blocked" when the thread is BLOCKED on the class object of CoderUtil, that monitor is owned by
     * `owner`, and the thread's top frame is CoderUtil.getEmptyChunk. Anything else says what was last seen.
     */
    static String blockedOnHelperMonitor(Thread waiter, Thread owner) throws InterruptedException {
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(WAIT_SECONDS);
        String seen = "never blocked";
        while (System.nanoTime() < deadline) {
            ThreadInfo info = threads.getThreadInfo(waiter.threadId(), 4);
            if (info != null && info.getThreadState() == Thread.State.BLOCKED) {
                LockInfo lock = info.getLockInfo();
                StackTraceElement[] frames = info.getStackTrace();
                boolean classMonitor = lock != null && lock.getClassName().equals("java.lang.Class")
                        && lock.getIdentityHashCode() == System.identityHashCode(CoderUtil.class);
                boolean ownedByOwner = info.getLockOwnerId() == owner.threadId();
                boolean inHelper = frames.length > 0 && frames[0].getClassName().equals(HELPER) && frames[0].getMethodName().equals("getEmptyChunk");
                if (classMonitor && ownedByOwner && inHelper) return "waiter-blocked";
                seen = "blocked elsewhere: classMonitor=" + classMonitor + " ownedByOwner=" + ownedByOwner + " top=" + (frames.length > 0 ? frames[0] : "none");
            }
            Thread.sleep(2);
        }
        return seen;
    }

    /** "all-zero" when the n bytes from `from` are zero, read in index order, else where the first other byte is. */
    static String parity(byte[] output, int from, int n) {
        int zeros = 0, first = -1;
        for (int i = 0; i < n; i++) {
            if (output[from + i] == 0) zeros++;
            else if (first < 0) first = i;
        }
        return zeros == n ? "all-zero" : "nonzero(first at " + first + " is " + output[from + first] + ", zero " + zeros + "/" + n + ")";
    }

    /** T4.4: one public byte-array encode of two zero inputs into a parity array prefilled with 90. */
    static String arrays(RSRawEncoder encoder, int n) throws IOException {
        byte[][] inputs = {new byte[n], new byte[n]};
        byte[][] outputs = {new byte[n]};
        Arrays.fill(outputs[0], FILL);
        encoder.encode(inputs, outputs);
        return n + ":" + parity(outputs[0], 0, n);
    }

    /** T4.5: the same stripe through heap buffers at position 1 and limit n+1 of arrays of n+2, with guard bytes. */
    static String buffers(RSRawEncoder encoder, int n) throws IOException {
        ByteBuffer[] inputs = new ByteBuffer[2];
        for (int i = 0; i < 2; i++) {
            inputs[i] = ByteBuffer.wrap(new byte[n + 2]);
            inputs[i].limit(n + 1).position(1);
        }
        byte[] backing = new byte[n + 2];
        Arrays.fill(backing, FILL);
        backing[0] = 17;
        backing[n + 1] = 34;
        ByteBuffer output = ByteBuffer.wrap(backing);
        output.limit(n + 1).position(1);
        encoder.encode(inputs, new ByteBuffer[] {output});
        return n + ":inputs=" + inputs[0].position() + "," + inputs[1].position() + ";output=" + output.position() + ".." + output.limit()
                + ";guards=" + backing[0] + "," + backing[n + 1] + ";" + parity(backing, 1, n);
    }

    /**
     * T4.11: the stripe of T4.5 through direct buffers, which the encoder clears with a bulk put from the zero array
     * and not with an array copy. The guards and the parity are read through a view of the whole buffer.
     */
    static String directBuffers(RSRawEncoder encoder, int n) throws IOException {
        ByteBuffer[] inputs = new ByteBuffer[2];
        for (int i = 0; i < 2; i++) {
            inputs[i] = ByteBuffer.allocateDirect(n + 2);
            inputs[i].limit(n + 1).position(1);
        }
        ByteBuffer output = ByteBuffer.allocateDirect(n + 2);
        for (int i = 0; i < n + 2; i++) output.put(i, FILL);
        output.put(0, (byte) 17);
        output.put(n + 1, (byte) 34);
        output.limit(n + 1).position(1);
        encoder.encode(inputs, new ByteBuffer[] {output});
        byte[] whole = new byte[n + 2];
        ByteBuffer view = output.duplicate();
        view.clear();
        view.get(whole);
        return n + ":inputs=" + inputs[0].position() + "," + inputs[1].position() + ";output=" + output.position() + ".." + output.limit()
                + ";guards=" + whole[0] + "," + whole[n + 1] + ";" + parity(whole, 1, n);
    }

    /**
     * T4.6: the landed TestCoderUtil, compiled from the pinned source unchanged, after its own before-each reset.
     * "passed", or the line of the test at which it failed with the failure's type and message.
     */
    static String landedTest() throws Exception {
        TestCoderUtil test = new TestCoderUtil();
        test.resetEmptyChunk();
        try {
            test.testGetEmptyChunkDoesNotShrinkWhenCacheGrowsConcurrently();
            return "passed";
        } catch (Throwable failure) {
            String at = "outside the test";
            for (StackTraceElement frame : failure.getStackTrace()) {
                if (frame.getClassName().equals(TestCoderUtil.class.getName())) {
                    at = frame.getFileName() + ":" + frame.getLineNumber();
                    break;
                }
            }
            return "failed at " + at + ": " + failure.getClass().getName() + ": " + failure.getMessage();
        }
    }

    /** The frames of Hadoop's own classes in a failure, innermost first, as Class.method joined by "<". */
    static String hadoopFrames(Throwable failure) {
        List<String> frames = new ArrayList<>();
        for (StackTraceElement frame : failure.getStackTrace()) {
            String owner = frame.getClassName();
            if (owner.startsWith("org.apache.hadoop.") && !owner.endsWith(".EmptyChunkCalls"))
                frames.add(owner.substring(owner.lastIndexOf('.') + 1) + "." + frame.getMethodName());
        }
        return String.join("<", frames);
    }

    static final String OUTPUT_RESET = "CoderUtil.resetBuffer<CoderUtil.resetOutputBuffers<RSRawEncoder.doEncode<RawErasureEncoder.encode";

    /**
     * One caller's public encode of a zero stripe, on an encoder and buffers of its own: byte arrays, or direct
     * buffers of exactly the stripe's length when `direct`.
     */
    static final class Encoding {
        final int n;
        final boolean direct;
        final RSRawEncoder encoder = encoder();
        final byte[][] inputs, outputs;
        final ByteBuffer[] inputBuffers, outputBuffers;
        volatile Throwable thrown;
        volatile long calledAt, endedAt;
        Encoding(int n) {
            this(n, false);
        }
        Encoding(int n, boolean direct) {
            this.n = n;
            this.direct = direct;
            inputs = direct ? null : new byte[][] {new byte[n], new byte[n]};
            outputs = direct ? null : new byte[][] {new byte[n]};
            inputBuffers = direct ? new ByteBuffer[] {ByteBuffer.allocateDirect(n), ByteBuffer.allocateDirect(n)} : null;
            outputBuffers = direct ? new ByteBuffer[] {ByteBuffer.allocateDirect(n)} : null;
            if (direct) for (int i = 0; i < n; i++) outputBuffers[0].put(i, FILL);
            else Arrays.fill(outputs[0], FILL);
        }
        void call() {
            calledAt = System.nanoTime();
            try {
                if (direct) encoder.encode(inputBuffers, outputBuffers);
                else encoder.encode(inputs, outputs);
            } catch (Throwable failure) {
                thrown = failure;
            }
            endedAt = System.nanoTime();
        }
        /** The n bytes of the caller's parity output as they are now. */
        byte[] output() {
            if (!direct) return outputs[0];
            byte[] bytes = new byte[n];
            ByteBuffer view = outputBuffers[0].duplicate();
            view.clear();
            view.get(bytes);
            return bytes;
        }
        boolean atOutputReset() {
            return thrown instanceof ArrayIndexOutOfBoundsException && hadoopFrames(thrown).equals(OUTPUT_RESET);
        }
        boolean zeroParity() {
            return thrown == null && parity(output(), 0, n).equals("all-zero");
        }
        /** "n:all-zero", or what was thrown, from which Hadoop frames, and whether the output was written at all. */
        String outcome() {
            if (thrown == null) return n + ":" + parity(output(), 0, n);
            int untouched = 0;
            for (byte b : output()) if (b == FILL) untouched++;
            return n + ":threw " + thrown.getClass().getName() + " at " + hadoopFrames(thrown) + " (" + thrown.getMessage() + ");"
                    + (untouched == n ? "output-untouched" : "output-written(" + (n - untouched) + "/" + n + ")");
        }
    }

    static volatile boolean go;

    /**
     * T4.8: L and S encode once each on their own encoders and arrays, released together and left to overlap as they
     * will. Gives each caller's outcome, the four call and end events in the order their clocks give, the final
     * capacity, and two counts over the two outcomes.
     */
    static String overlappingEncodes() throws Exception {
        int initial = EmptyChunkCalls.capacity();
        Encoding large = new Encoding(LARGE), small = new Encoding(SMALL);
        CountDownLatch ready = new CountDownLatch(2);
        Thread[] actors = new Thread[2];
        Encoding[] calls = {large, small};
        for (int i = 0; i < 2; i++) {
            Encoding call = calls[i];
            actors[i] = new Thread(() -> {
                ready.countDown();
                while (!go) Thread.onSpinWait();
                call.call();
            }, i == 0 ? "L" : "S");
            actors[i].setDaemon(true);
            actors[i].start();
        }
        if (!ready.await(WAIT_SECONDS, TimeUnit.SECONDS)) return "unobserved(an actor was not running before the history)";
        Thread.sleep(20);
        go = true;
        for (Thread actor : actors) actor.join(TimeUnit.SECONDS.toMillis(WAIT_SECONDS));
        if (actors[0].isAlive() || actors[1].isAlive()) return "unobserved(a call did not end)";
        long[] at = {large.calledAt, small.calledAt, large.endedAt, small.endedAt};
        String[] names = {"L.call", "S.call", large.thrown == null ? "L.return" : "L.throw", small.thrown == null ? "S.return" : "S.throw"};
        List<Integer> order = new ArrayList<>(List.of(0, 1, 2, 3));
        order.sort((a, b) -> Long.compare(at[a], at[b]));
        List<String> events = new ArrayList<>();
        for (int index : order) events.add(names[index]);
        int wrongParity = 0, otherThrows = 0;
        for (Encoding call : calls) {
            if (call.thrown == null && !call.zeroParity()) wrongParity++;
            if (call.thrown != null && !call.atOutputReset()) otherThrows++;
        }
        return "L=" + large.outcome() + "|S=" + small.outcome() + "|events=[" + String.join(",", events) + "]|initial=" + initial
                + "|final=" + EmptyChunkCalls.capacity() + "|nonzero-parity-returns=" + wrongParity + "|throws-outside-output-reset=" + otherThrows;
    }
}
