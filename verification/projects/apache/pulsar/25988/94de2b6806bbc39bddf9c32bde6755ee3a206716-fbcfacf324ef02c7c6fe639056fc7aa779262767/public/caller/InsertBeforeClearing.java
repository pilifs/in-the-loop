import com.sun.jdi.Bootstrap;
import com.sun.jdi.ClassType;
import com.sun.jdi.IntegerValue;
import com.sun.jdi.Location;
import com.sun.jdi.ObjectReference;
import com.sun.jdi.ReferenceType;
import com.sun.jdi.ThreadReference;
import com.sun.jdi.VMDisconnectedException;
import com.sun.jdi.VirtualMachine;
import com.sun.jdi.connect.AttachingConnector;
import com.sun.jdi.connect.Connector;
import com.sun.jdi.event.BreakpointEvent;
import com.sun.jdi.event.ClassPrepareEvent;
import com.sun.jdi.event.Event;
import com.sun.jdi.event.EventSet;
import com.sun.jdi.event.VMDeathEvent;
import com.sun.jdi.event.VMDisconnectEvent;
import com.sun.jdi.request.BreakpointRequest;
import com.sun.jdi.request.ClassPrepareRequest;
import com.sun.jdi.request.EventRequest;
import com.sun.jdi.request.EventRequestManager;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.FutureTask;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.apache.bookkeeper.mledger.impl.cache.RangeEntryCacheManagerImpl;

/**
 * T2.11: an insertion that arrives after a threshold job has completed its future and before it has cleared the
 * marker. The job's last two statements are `evictionCompletionFuture.complete(null)` and
 * `evictionInProgress.set(null)`, with no call between them to hold on, so the history runs in a second JVM on the
 * same ordered class path and this JVM stops the worker thread through the JDK's debugger interface (JDWP on
 * 127.0.0.1). The bytecode that runs is the original one.
 *
 * The place is the first instruction the class file records for line 166 of the job's body
 * (`lambda$triggerEvictionToMakeSpace$0`, index 10 on both revisions): the worker standing there has returned from
 * `complete` (index 6) and has not yet called `set` (index 15). With the worker stopped, this JVM reads that the
 * marker holds a future whose result is set. The second JVM then inserts one byte publicly, reads what the recorder
 * accepted, and reads what a trigger returns. This JVM reads that the worker has not moved and that the marker still
 * holds the same future, and releases the worker.
 *
 * The second JVM prints its tuple. This JVM appends what it witnessed (`gate=completed-not-cleared`), and gives
 * "unobserved(...)" for anything it did not see that way.
 */
public class InsertBeforeClearing {
    static final String MANAGER = "org.apache.bookkeeper.mledger.impl.cache.RangeEntryCacheManagerImpl";
    static final String JOB_BODY = "lambda$triggerEvictionToMakeSpace$";
    static final String WORKER_THREAD = "cache-eviction-worker";
    static final int CLEARING_LINE = 166;
    static final long LIMIT_SECONDS = 30;

    /** How the two JVMs tell each other that the worker is held and that the insertion has been read. */
    static final class Window {
        static volatile int observer;
        static volatile int child;
    }

    /** The second JVM. */
    public static void main(String[] args) {
        String result;
        try {
            result = insertionInTheWindow();
        } catch (Throwable problem) {
            result = "unobserved(second JVM: " + problem + ")";
        }
        System.out.println("ORIGIN " + RangeEntryCacheManagerImpl.class.getProtectionDomain().getCodeSource().getLocation());
        System.out.println("RESULT " + result);
        System.out.flush();
        System.exit(0);
    }

    /**
     * A owns a pending job at 99 bytes. Its job runs and is held before it clears the marker. C inserts one byte
     * publicly and then reads what a trigger returns. The job ends. D inserts one byte publicly.
     */
    static String insertionInTheWindow() throws Exception {
        Window.child = 0;
        PublicCaller.Fixture fixture = new PublicCaller.Fixture(99);
        Optional<CompletableFuture<Void>> fromA = PublicCaller.on("A", fixture::trigger);
        if (fromA.isEmpty() || fromA.get().isDone() || !fixture.executor.submitters().equals("[A]")) {
            return "unobserved(A does not own a pending job: present=" + fromA.isPresent() + " jobs=" + fixture.executor.submitters() + ")";
        }
        FutureTask<PublicCaller.RecordingExecutor.Job> dispatch = new FutureTask<>(fixture.executor::runNext);
        Thread dispatcher = new Thread(dispatch, "dispatch");
        dispatcher.setDaemon(true);
        dispatcher.start();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(LIMIT_SECONDS);
        while (Window.observer != 1) {
            if (System.nanoTime() > deadline) {
                return "unobserved(the observer never held the worker)";
            }
            Thread.sleep(1);
        }
        boolean inserted = PublicCaller.on("C", fixture::insertOneByte);
        long sizeInWindow = fixture.manager.getSize();
        String jobsInWindow = fixture.executor.submitters();
        Optional<CompletableFuture<Void>> handle = PublicCaller.on("C", fixture::trigger);
        String windowHandle = handle.isEmpty() ? "absent"
                : (handle.get() == fromA.get() ? "same" : "another") + (PublicCaller.normally(handle.get()) ? "-completed" : handle.get().isDone() ? "-failed" : "-pending");
        boolean readbackSubmittedNothing = fixture.executor.submitters().equals(jobsInWindow);
        boolean jobStillRunning = !dispatch.isDone();
        Window.child = 1;
        boolean jobFinished = dispatch.get(LIMIT_SECONDS, TimeUnit.SECONDS).finished;
        if (!jobStillRunning || !jobFinished || !readbackSubmittedNothing) {
            return "unobserved(jobStillRunning=" + jobStillRunning + " jobFinished=" + jobFinished + " readbackSubmittedNothing=" + readbackSubmittedNothing + ")";
        }
        String pendingAfterWorker = fixture.executor.pendingThreshold();
        long sizeAfterWorker = fixture.manager.getSize();
        boolean insertedAfterClearing = PublicCaller.on("D", fixture::insertOneByte);
        return "inserted=[" + inserted + "," + insertedAfterClearing + "]|sizeInWindow=" + sizeInWindow + "|jobsInWindow=" + jobsInWindow
                + "|windowHandle=" + windowHandle + "|pendingAfterWorker=" + pendingAfterWorker + "|sizeAfterWorker=" + sizeAfterWorker
                + "|jobsAfterClearing=" + fixture.executor.submitters();
    }

    /** The object the manager's marker holds now, or null: the AtomicReference's own field, read through the debugger. */
    static ObjectReference marker(ObjectReference manager) {
        ObjectReference holder = (ObjectReference) manager.getValue(manager.referenceType().fieldByName("evictionInProgress"));
        return (ObjectReference) holder.getValue(holder.referenceType().fieldByName("value"));
    }

    /** Whether the future has a result: the CompletableFuture's own field, read through the debugger. */
    static boolean completed(ObjectReference future) {
        return future.getValue(future.referenceType().fieldByName("result")) != null;
    }

    /** Stop every thread that reaches the first instruction the class file records for the clearing line of the job's body. */
    static Location arm(EventRequestManager requests, ReferenceType manager) throws Exception {
        Location first = null;
        for (Location at : manager.locationsOfLine(CLEARING_LINE)) {
            if (!at.method().name().startsWith(JOB_BODY)) {
                throw new IllegalStateException("line " + CLEARING_LINE + " is in " + at.method().name());
            }
            if (first == null || at.codeIndex() < first.codeIndex()) {
                first = at;
            }
        }
        if (first == null) {
            throw new IllegalStateException("the class file records no instruction for line " + CLEARING_LINE);
        }
        BreakpointRequest hold = requests.createBreakpointRequest(first);
        hold.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        hold.enable();
        return first;
    }

    /** Run the second JVM under this one's hold and give its tuple with what was witnessed, or why it was not. */
    static String observed() throws Exception {
        String java = System.getProperty("java.home") + "/bin/java";
        Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx192m", "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:0",
                "-cp", System.getProperty("java.class.path"), InsertBeforeClearing.class.getName()).redirectErrorStream(true).start();
        BlockingQueue<String> lines = new LinkedBlockingQueue<>();
        Thread reader = new Thread(() -> {
            try (BufferedReader in = new BufferedReader(new InputStreamReader(child.getInputStream(), StandardCharsets.UTF_8))) {
                for (String line = in.readLine(); line != null; line = in.readLine()) {
                    lines.add(line);
                }
            } catch (Exception closed) {
                lines.add("READER " + closed);
            }
            lines.add("EOF");
        }, "second-jvm-output");
        reader.setDaemon(true);
        reader.start();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(LIMIT_SECONDS);
        try {
            String port = null;
            while (port == null) {
                String line = lines.poll(Math.max(1, deadline - System.nanoTime()), TimeUnit.NANOSECONDS);
                if (line == null || line.equals("EOF")) {
                    return "unobserved(the second JVM gave no debugger address)";
                }
                String listening = "Listening for transport dt_socket at address: ";
                if (line.startsWith(listening)) {
                    port = line.substring(listening.length()).trim();
                }
            }
            AttachingConnector socket = null;
            for (AttachingConnector candidate : Bootstrap.virtualMachineManager().attachingConnectors()) {
                if (candidate.name().equals("com.sun.jdi.SocketAttach")) {
                    socket = candidate;
                }
            }
            if (socket == null) {
                return "unobserved(this JDK has no socket debugger connector)";
            }
            Map<String, Connector.Argument> arguments = socket.defaultArguments();
            arguments.get("hostname").setValue("127.0.0.1");
            arguments.get("port").setValue(port);
            VirtualMachine vm = socket.attach(arguments);

            EventRequestManager requests = vm.eventRequestManager();
            ClassPrepareRequest prepared = requests.createClassPrepareRequest();
            prepared.addClassFilter(MANAGER);
            prepared.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            prepared.enable();
            Location site = null;
            // A class the second JVM prepared before this one attached would give no event: it has not started yet.
            for (ReferenceType loaded : vm.classesByName(MANAGER)) {
                site = arm(requests, loaded);
            }
            vm.resume();

            List<String> unexpected = new ArrayList<>();
            ThreadReference worker = null;
            ObjectReference manager = null, heldFuture = null;
            boolean completedWhenHeld = false, stillSetAfterInsert = false;
            int phase = 0;
            boolean connected = true;
            try {
                while (connected) {
                    if (System.nanoTime() > deadline) {
                        return "unobserved(the schedule did not finish: phase=" + phase + ")";
                    }
                    EventSet events = vm.eventQueue().remove(20);
                    if (events == null) {
                        if (phase == 1) {
                            ReferenceType window = vm.classesByName(Window.class.getName()).get(0);
                            if (((IntegerValue) window.getValue(window.fieldByName("child"))).value() == 1) {
                                stillSetAfterInsert = worker.isSuspended() && worker.frame(0).location().equals(site) && heldFuture.equals(marker(manager));
                                phase = 2;
                                worker.resume();
                            }
                        }
                        continue;
                    }
                    boolean resume = true;
                    for (Event event : events) {
                        if (event instanceof ClassPrepareEvent) {
                            site = arm(requests, ((ClassPrepareEvent) event).referenceType());
                        } else if (event instanceof BreakpointEvent) {
                            ThreadReference thread = ((BreakpointEvent) event).thread();
                            if (phase == 0 && thread.name().equals(WORKER_THREAD)) {
                                worker = thread;
                                manager = thread.frame(0).thisObject();
                                heldFuture = marker(manager);
                                completedWhenHeld = heldFuture != null && completed(heldFuture);
                                resume = false;
                                ReferenceType window = vm.classesByName(Window.class.getName()).get(0);
                                ((ClassType) window).setValue(window.fieldByName("observer"), vm.mirrorOf(1));
                                phase = 1;
                            } else {
                                unexpected.add(thread.name() + " at line " + thread.frame(0).location().lineNumber() + " in phase " + phase);
                            }
                        } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                            connected = false;
                        }
                    }
                    if (resume) {
                        events.resume();
                    }
                }
            } catch (VMDisconnectedException gone) {
                // The second JVM ended: what it printed and the phase reached decide below.
            }
            String origin = null, result = null;
            for (String printed = lines.poll(5, TimeUnit.SECONDS); printed != null && !printed.equals("EOF"); printed = lines.poll(5, TimeUnit.SECONDS)) {
                if (printed.startsWith("ORIGIN ")) {
                    origin = printed.substring(7);
                }
                if (printed.startsWith("RESULT ")) {
                    result = printed.substring(7);
                }
            }
            String mine = RangeEntryCacheManagerImpl.class.getProtectionDomain().getCodeSource().getLocation().toString();
            if (result == null || !mine.equals(origin)) {
                return "unobserved(second JVM: result=" + result + " sameManagerArchive=" + mine.equals(origin) + " phase=" + phase + ")";
            }
            if (phase != 2 || !completedWhenHeld || !stillSetAfterInsert || !unexpected.isEmpty()) {
                return "unobserved(schedule: phase=" + phase + " completedWhenHeld=" + completedWhenHeld + " stillSetAfterInsert=" + stillSetAfterInsert
                        + " unexpected=" + unexpected + " result=" + result + ")";
            }
            return result + "|gate=completed-not-cleared";
        } finally {
            child.destroyForcibly();
        }
    }
}
