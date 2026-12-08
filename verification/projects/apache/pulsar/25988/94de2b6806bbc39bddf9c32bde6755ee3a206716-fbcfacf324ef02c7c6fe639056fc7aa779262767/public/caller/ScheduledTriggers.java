import com.sun.jdi.Bootstrap;
import com.sun.jdi.ClassType;
import com.sun.jdi.IntegerValue;
import com.sun.jdi.Location;
import com.sun.jdi.Method;
import com.sun.jdi.ObjectReference;
import com.sun.jdi.ReferenceType;
import com.sun.jdi.StackFrame;
import com.sun.jdi.ThreadReference;
import com.sun.jdi.VMDisconnectedException;
import com.sun.jdi.VirtualMachine;
import com.sun.jdi.connect.AttachingConnector;
import com.sun.jdi.connect.Connector;
import com.sun.jdi.event.BreakpointEvent;
import com.sun.jdi.event.ClassPrepareEvent;
import com.sun.jdi.event.Event;
import com.sun.jdi.event.EventSet;
import com.sun.jdi.event.ThreadDeathEvent;
import com.sun.jdi.event.ThreadStartEvent;
import com.sun.jdi.event.VMDeathEvent;
import com.sun.jdi.event.VMDisconnectEvent;
import com.sun.jdi.request.BreakpointRequest;
import com.sun.jdi.request.ClassPrepareRequest;
import com.sun.jdi.request.EventRequest;
import com.sun.jdi.request.EventRequestManager;
import com.sun.jdi.request.ThreadDeathRequest;
import com.sun.jdi.request.ThreadStartRequest;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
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
 * T2.1, T2.2 and T2.6: histories that need a caller stopped between two instructions of the original
 * triggerEvictionWhenNeeded(), where the method offers no call to hold on. The history runs in a second JVM on the
 * same ordered class path, and this JVM stops and releases its threads through the JDK's debugger interface (JDWP on
 * 127.0.0.1). The bytecode that runs is the original one: nothing is rewritten or loaded apart.
 *
 * Two places of the method are used, each found by the line the class file itself records for it, the same on both
 * revisions:
 *
 * - line 145, the first instruction inside `if (evictionCompletionFuture == null)`. A thread standing there has
 *   read the marker, found it empty and not yet made its conditional update. T2.1 and T2.2 stop A there, then B,
 *   and read, through the debugger, that the marker is still empty and that each thread's local holds null. One
 *   is then released to the end of its call before the other.
 * - line 152, `return Optional.of(evictionCompletionFuture)`. A thread standing there has left the loop with the
 *   future it will return. T2.6 stops B there, reads that B's local is the very object the marker holds, lets A's
 *   accepted work run to its end, reads that the marker is now empty, and releases B.
 *
 * The second JVM prints its tuple. This JVM appends what it witnessed (`gate=...`), and gives "unobserved(...)"
 * for anything it did not see that way.
 */
public class ScheduledTriggers {
    static final String MANAGER = "org.apache.bookkeeper.mledger.impl.cache.RangeEntryCacheManagerImpl";
    static final String TRIGGER = "triggerEvictionWhenNeeded";
    static final String LOCAL = "evictionCompletionFuture";
    static final int EMPTY_READ_LINE = 145;
    static final int RETURN_LINE = 152;
    static final long LIMIT_SECONDS = 30;

    /** How the two JVMs tell each other, in T2.6, that B is held and that A's work has finished. */
    static final class Stage {
        static volatile int observer;
        static volatile int child;
    }

    /** The second JVM. */
    public static void main(String[] args) {
        String result;
        try {
            result = args[0].equals("worker-before-return") ? workerBeforeReturn() : bothReadEmpty();
        } catch (Throwable problem) {
            result = "unobserved(second JVM: " + problem + ")";
        }
        System.out.println("ORIGIN " + RangeEntryCacheManagerImpl.class.getProtectionDomain().getCodeSource().getLocation());
        System.out.println("RESULT " + result);
        System.out.flush();
        System.exit(0);
    }

    /**
     * A and B each trigger once at 99 bytes. Nothing accepted runs until both have returned. The owner of a returned
     * future is then read from the recorder: accepted jobs are run one at a time, and the job after which a future
     * is complete was submitted by its owner.
     */
    static String bothReadEmpty() throws Exception {
        PublicCaller.Fixture fixture = new PublicCaller.Fixture(99);
        FutureTask<Optional<CompletableFuture<Void>>> a = new FutureTask<>(fixture::trigger), b = new FutureTask<>(fixture::trigger);
        new Thread(a, "A").start();
        new Thread(b, "B").start();
        Optional<CompletableFuture<Void>> fromA = a.get(LIMIT_SECONDS, TimeUnit.SECONDS), fromB = b.get(LIMIT_SECONDS, TimeUnit.SECONDS);
        String jobs = fixture.executor.submitters();
        if (fromA.isEmpty() || fromB.isEmpty()) {
            return "present=" + (fromA.isPresent() ? "A-only" : fromB.isPresent() ? "B-only" : "none") + "|jobs=" + jobs;
        }
        boolean same = fromA.get() == fromB.get();
        String done = "[" + fromA.get().isDone() + "," + fromB.get().isDone() + "]";
        String ownerOfA = "none", ownerOfB = "none";
        while (fixture.executor.hasPending()) {
            String submitter = fixture.executor.runNext().submitter;
            if (ownerOfA.equals("none") && fromA.get().isDone()) {
                ownerOfA = submitter;
            }
            if (ownerOfB.equals("none") && fromB.get().isDone()) {
                ownerOfB = submitter;
            }
        }
        return "present=both|owners=[" + ownerOfA + "," + ownerOfB + "]|same=" + same + "|done=" + done + "|jobs=" + jobs;
    }

    /** A owns a pending job at 99 bytes. B triggers, and A's accepted work runs to its end while B is held. */
    static String workerBeforeReturn() throws Exception {
        Stage.child = 0;
        PublicCaller.Fixture fixture = new PublicCaller.Fixture(99);
        Optional<CompletableFuture<Void>> fromA = PublicCaller.on("A", fixture::trigger);
        if (fromA.isEmpty() || fromA.get().isDone() || !fixture.executor.hasPending()) {
            return "unobserved(A does not own a pending job: present=" + fromA.isPresent() + " jobs=" + fixture.executor.submitters() + ")";
        }
        FutureTask<Optional<CompletableFuture<Void>>> b = new FutureTask<>(fixture::trigger);
        new Thread(b, "B").start();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(LIMIT_SECONDS);
        while (Stage.observer != 1) {
            if (System.nanoTime() > deadline) {
                return "unobserved(the observer never held B)";
            }
            Thread.sleep(1);
        }
        boolean workerFinished = fixture.executor.runNext().finished;
        Stage.child = 1;
        Optional<CompletableFuture<Void>> fromB = b.get(LIMIT_SECONDS, TimeUnit.SECONDS);
        if (!workerFinished || fromB.isEmpty()) {
            return "unobserved(workerFinished=" + workerFinished + " presentB=" + fromB.isPresent() + ")";
        }
        return "same=" + (fromA.get() == fromB.get()) + "|completedNormally=" + PublicCaller.normally(fromB.get())
                + "|size=" + fixture.manager.getSize() + "|jobs=" + fixture.executor.submitters();
    }

    /** The object the manager's marker holds now, or null: the AtomicReference's own field, read through the debugger. */
    static ObjectReference marker(ObjectReference manager) {
        ObjectReference holder = (ObjectReference) manager.getValue(manager.referenceType().fieldByName("evictionInProgress"));
        return (ObjectReference) holder.getValue(holder.referenceType().fieldByName("value"));
    }

    /** What the thread's own local holds: the future it read from the marker or installed, or null. */
    static ObjectReference local(StackFrame frame) throws Exception {
        return (ObjectReference) frame.getValue(frame.visibleVariableByName(LOCAL));
    }

    /** Stop every thread that reaches the first instruction the class file records for this line of the trigger. */
    static Location arm(EventRequestManager requests, ReferenceType manager, int line) throws Exception {
        List<Method> triggers = manager.methodsByName(TRIGGER);
        if (triggers.size() != 1) {
            throw new IllegalStateException(triggers.size() + " methods named " + TRIGGER);
        }
        Location first = null;
        for (Location at : triggers.get(0).locationsOfLine(line)) {
            if (first == null || at.codeIndex() < first.codeIndex()) {
                first = at;
            }
        }
        if (first == null) {
            throw new IllegalStateException("the class file records no instruction for line " + line);
        }
        BreakpointRequest hold = requests.createBreakpointRequest(first);
        hold.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        hold.enable();
        return first;
    }

    /** Run the second JVM under this one's schedule and give its tuple with what was witnessed, or why it was not. */
    static String scheduled(String mode) throws Exception {
        boolean returning = mode.equals("worker-before-return");
        String releasedFirst = mode.equals("release-B-first") ? "B" : "A", releasedSecond = releasedFirst.equals("A") ? "B" : "A";
        String java = System.getProperty("java.home") + "/bin/java";
        Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx192m", "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:0",
                "-cp", System.getProperty("java.class.path"), ScheduledTriggers.class.getName(), mode).redirectErrorStream(true).start();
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
                String marker = "Listening for transport dt_socket at address: ";
                if (line.startsWith(marker)) {
                    port = line.substring(marker.length()).trim();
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
            int line = returning ? RETURN_LINE : EMPTY_READ_LINE;
            ClassPrepareRequest prepared = requests.createClassPrepareRequest();
            prepared.addClassFilter(MANAGER);
            prepared.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            prepared.enable();
            ThreadStartRequest starts = requests.createThreadStartRequest();
            starts.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            starts.enable();
            ThreadDeathRequest ends = requests.createThreadDeathRequest();
            ends.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            ends.enable();
            Location site = null;
            // A class the second JVM prepared before this one attached would give no event: it has not started yet.
            for (ReferenceType loaded : vm.classesByName(MANAGER)) {
                site = arm(requests, loaded, line);
            }
            vm.resume();

            Map<String, ThreadReference> held = new HashMap<>();
            List<String> order = new ArrayList<>(), unexpected = new ArrayList<>();
            ThreadReference waitingToStart = null;
            ObjectReference manager = null;
            boolean emptyWhenHeld = true, selectedTheMarker = false, clearedBeforeReturn = false;
            int phase = 0, revisits = 0;
            boolean connected = true;
            try {
                while (connected) {
                    if (System.nanoTime() > deadline) {
                        return "unobserved(the schedule did not finish: phase=" + phase + " held=" + order + ")";
                    }
                    EventSet events = vm.eventQueue().remove(20);
                    if (events == null) {
                        if (returning && phase == 1) {
                            ReferenceType stage = vm.classesByName(Stage.class.getName()).get(0);
                            if (((IntegerValue) stage.getValue(stage.fieldByName("child"))).value() == 1) {
                                ThreadReference b = held.get("B");
                                clearedBeforeReturn = marker(manager) == null && b.isSuspended() && b.frame(0).location().equals(site);
                                phase = 2;
                                b.resume();
                            }
                        }
                        continue;
                    }
                    boolean resume = true;
                    for (Event event : events) {
                        if (event instanceof ClassPrepareEvent) {
                            site = arm(requests, ((ClassPrepareEvent) event).referenceType(), line);
                        } else if (event instanceof ThreadStartEvent) {
                            ThreadReference thread = ((ThreadStartEvent) event).thread();
                            if (!returning && thread.name().equals("B") && !held.containsKey("A")) {
                                waitingToStart = thread;
                                resume = false;
                            }
                        } else if (event instanceof BreakpointEvent) {
                            ThreadReference thread = ((BreakpointEvent) event).thread();
                            String who = thread.name();
                            StackFrame frame = thread.frame(0);
                            if (!returning && phase == 0 && (who.equals("A") || who.equals("B")) && !held.containsKey(who)) {
                                manager = frame.thisObject();
                                emptyWhenHeld &= marker(manager) == null && local(frame) == null;
                                held.put(who, thread);
                                order.add(who);
                                resume = false;
                                if (who.equals("A") && waitingToStart != null) {
                                    waitingToStart.resume();
                                    waitingToStart = null;
                                }
                            } else if (!returning && phase > 0 && (who.equals("A") || who.equals("B"))) {
                                // A released caller that lost its update goes round the loop and reads again.
                                revisits++;
                            } else if (returning && phase == 0 && who.equals("B")) {
                                manager = frame.thisObject();
                                ObjectReference mine = local(frame);
                                selectedTheMarker = mine != null && mine.equals(marker(manager));
                                held.put(who, thread);
                                order.add(who);
                                resume = false;
                                ReferenceType stage = vm.classesByName(Stage.class.getName()).get(0);
                                ((ClassType) stage).setValue(stage.fieldByName("observer"), vm.mirrorOf(1));
                                phase = 1;
                            } else if (!(returning && who.equals("A"))) {
                                unexpected.add(who + " at line " + frame.location().lineNumber() + " in phase " + phase);
                            }
                        } else if (event instanceof ThreadDeathEvent) {
                            String who = ((ThreadDeathEvent) event).thread().name();
                            if (!returning && phase == 1 && who.equals(releasedFirst)) {
                                phase = 2;
                                held.get(releasedSecond).resume();
                            } else if (phase == 2 && who.equals(returning ? "B" : releasedSecond)) {
                                phase = 3;
                            }
                        } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                            connected = false;
                        }
                    }
                    if (resume) {
                        events.resume();
                    }
                    if (!returning && phase == 0 && held.size() == 2) {
                        ThreadReference a = held.get("A"), b = held.get("B");
                        emptyWhenHeld &= a.isSuspended() && b.isSuspended() && a.frame(0).location().equals(site) && b.frame(0).location().equals(site)
                                && marker(manager) == null;
                        phase = 1;
                        held.get(releasedFirst).resume();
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
            if (returning) {
                if (phase != 3 || !selectedTheMarker || !clearedBeforeReturn || !unexpected.isEmpty()) {
                    return "unobserved(schedule: phase=" + phase + " selectedTheMarker=" + selectedTheMarker + " clearedBeforeReturn=" + clearedBeforeReturn
                            + " unexpected=" + unexpected + " result=" + result + ")";
                }
                return result + "|gate=selected-then-cleared";
            }
            if (phase != 3 || !emptyWhenHeld || !order.equals(List.of("A", "B")) || !unexpected.isEmpty()) {
                return "unobserved(schedule: phase=" + phase + " heldInOrder=" + order + " emptyWhenHeld=" + emptyWhenHeld + " revisits=" + revisits
                        + " unexpected=" + unexpected + " result=" + result + ")";
            }
            return result + "|gate=both-read-empty";
        } finally {
            child.destroyForcibly();
        }
    }
}
