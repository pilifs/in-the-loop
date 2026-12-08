import com.sun.jdi.ArrayReference;
import com.sun.jdi.Bootstrap;
import com.sun.jdi.Location;
import com.sun.jdi.Method;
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
import com.sun.jdi.event.ThreadDeathEvent;
import com.sun.jdi.event.VMDeathEvent;
import com.sun.jdi.event.VMDisconnectEvent;
import com.sun.jdi.request.BreakpointRequest;
import com.sun.jdi.request.ClassPrepareRequest;
import com.sun.jdi.request.EventRequest;
import com.sun.jdi.request.EventRequestManager;
import com.sun.jdi.request.ThreadDeathRequest;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil;
import org.apache.hadoop.io.erasurecode.rawcoder.EmptyChunkCalls;

/**
 * T4.9, T4.10 and T4.12: the array L is given when S's whole call runs between L's leaving the class monitor and L's
 * return. The original getEmptyChunk(int) offers no call at that place, so the history runs in a second JVM on the
 * same ordered class path, and this JVM holds its threads at instructions of the original method through the JDK's
 * debugger interface (JDWP on 127.0.0.1). The bytecode that runs is the original one: nothing is rewritten.
 *
 * The places, by bytecode index of getEmptyChunk(I)[B, the same on both pins unless said:
 *   0   the entry: a thread here has read nothing;
 *   16  the method's one monitorenter, on CoderUtil.class: a thread waiting here has found the array it read too
 *       short. HotSpot reports such a thread at the next index, 17, with the status "waiting for a monitor";
 *   17  the first instruction inside the monitor (line 50 on the parent, line 56 on the landing);
 *   33 on the parent (line 53), 45 on the landing (line 63): the first instruction of the return after the monitor
 *       was left. On the parent that instruction reads the static field again; on the landing it loads the local.
 *
 * The schedule: S is held at 0 until L stands at 17 owning the class monitor. S is let go and is seen waiting for
 * that monitor in getEmptyChunk: its status is "waiting for a monitor" and the monitor it contends for is the class
 * object, which L owns. L is let go and is held at its return. S's thread ends while L stands there, and the cache's
 * length is read through the debugger. L is let go. Anything not seen that way gives "unobserved(...)".
 */
public class DirectedShortReturn {
    static final String HELPER = "org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil";
    static final long LIMIT_SECONDS = 25;
    static final long INSIDE = 17;

    /**
     * The second JVM: L and S, started together, make one call each: the helper's ("helper"), or the public encoder's
     * through byte arrays ("encode") or through direct buffers ("direct").
     */
    public static void main(String[] args) throws Exception {
        boolean encode = !args[0].equals("helper"), direct = args[0].equals("direct");
        int initial = EmptyChunkCalls.capacity();
        PublicCaller.Encoding large = encode ? new PublicCaller.Encoding(PublicCaller.LARGE, direct) : null;
        PublicCaller.Encoding small = encode ? new PublicCaller.Encoding(PublicCaller.SMALL, direct) : null;
        String[] helper = new String[2];
        Thread l = new Thread(() -> {
            if (encode) large.call();
            else helper[0] = length(PublicCaller.LARGE);
        }, "L");
        Thread s = new Thread(() -> {
            if (encode) small.call();
            else helper[1] = length(PublicCaller.SMALL);
        }, "S");
        l.start();
        s.start();
        l.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
        s.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
        String result = l.isAlive() || s.isAlive() ? "unobserved(a call did not end)"
                : encode ? "L=" + large.outcome() + "|S=" + small.outcome() + "|final=" + EmptyChunkCalls.capacity() + "|initial=" + initial
                : "L=" + helper[0] + ",S=" + helper[1] + ",final=" + EmptyChunkCalls.capacity() + "|initial=" + initial;
        System.out.println("ORIGIN " + CoderUtil.class.getProtectionDomain().getCodeSource().getLocation());
        System.out.println("RESULT " + result);
        System.out.flush();
    }

    static String length(int leastLength) {
        try {
            return String.valueOf(EmptyChunkCalls.emptyChunk(leastLength).length);
        } catch (Throwable failure) {
            return "threw " + failure.getClass().getName();
        }
    }

    /** Where a thread stands in the original helper, or -1 when its top frame is elsewhere. */
    static long indexInHelper(ThreadReference thread) throws Exception {
        if (thread.frameCount() == 0) return -1;
        Location at = thread.frame(0).location();
        return at.declaringType().name().equals(HELPER) && at.method().name().equals("getEmptyChunk") ? at.codeIndex() : -1;
    }

    /** Run the second JVM under this one's schedule and give its tuple, or why the schedule was not seen. */
    static String scheduled(String mode) throws Exception {
        String java = System.getProperty("java.home") + "/bin/java";
        Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx128m", "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:0",
                "-cp", System.getProperty("java.class.path"), DirectedShortReturn.class.getName(), mode).redirectErrorStream(true).start();
        BlockingQueue<String> lines = new LinkedBlockingQueue<>();
        Thread reader = new Thread(() -> {
            try (BufferedReader in = new BufferedReader(new InputStreamReader(child.getInputStream(), StandardCharsets.UTF_8))) {
                for (String line = in.readLine(); line != null; line = in.readLine()) lines.add(line);
            } catch (Exception closed) {
                lines.add("READER " + closed);
            }
            lines.add("EOF");
        }, "second-jvm-output");
        reader.setDaemon(true);
        reader.start();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(LIMIT_SECONDS);
        List<String> seen = new ArrayList<>();
        try {
            String port = null;
            while (port == null) {
                String line = lines.poll(Math.max(1, deadline - System.nanoTime()), TimeUnit.NANOSECONDS);
                if (line == null || line.equals("EOF")) return "unobserved(the second JVM gave no debugger address: " + seen + ")";
                seen.add(line);
                String marker = "Listening for transport dt_socket at address: ";
                if (line.startsWith(marker)) port = line.substring(marker.length()).trim();
            }
            AttachingConnector socket = null;
            for (AttachingConnector candidate : Bootstrap.virtualMachineManager().attachingConnectors())
                if (candidate.name().equals("com.sun.jdi.SocketAttach")) socket = candidate;
            if (socket == null) return "unobserved(this JDK has no socket debugger connector)";
            Map<String, Connector.Argument> arguments = socket.defaultArguments();
            arguments.get("hostname").setValue("127.0.0.1");
            arguments.get("port").setValue(port);
            VirtualMachine vm = socket.attach(arguments);
            if (!vm.canGetCurrentContendedMonitor() || !vm.canGetOwnedMonitorInfo())
                return "unobserved(this JVM does not report monitors to a debugger)";

            EventRequestManager requests = vm.eventRequestManager();
            ClassPrepareRequest prepared = requests.createClassPrepareRequest();
            prepared.addClassFilter(HELPER);
            prepared.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            prepared.enable();
            ThreadDeathRequest ends = requests.createThreadDeathRequest();
            ends.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            ends.enable();
            vm.resume();

            ReferenceType helper = null;
            long beforeReturn = -1;
            String side = null;
            ThreadReference sAtEntry = null, lInside = null, lAtReturn = null;
            boolean sEnded = false, sContended = false, lOwnedWhenSEntered = false, connected = true;
            int phase = 0, whileHeld = -1;
            List<String> unexpected = new ArrayList<>();
            try {
                while (connected) {
                    EventSet events = vm.eventQueue().remove(Math.max(1, TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime())));
                    if (events == null) return "unobserved(the schedule did not finish: phase=" + phase + " unexpected=" + unexpected + ")";
                    boolean resume = true;
                    for (Event event : events) {
                        if (event instanceof ClassPrepareEvent) {
                            helper = ((ClassPrepareEvent) event).referenceType();
                            List<Method> methods = helper.methodsByName("getEmptyChunk", "(I)[B");
                            if (methods.size() != 1) return "unobserved(the helper class declares " + methods.size() + " getEmptyChunk(int))";
                            Method method = methods.get(0);
                            Location last = null;
                            for (Location line : method.allLineLocations())
                                if (last == null || line.codeIndex() > last.codeIndex()) last = line;
                            Location inside = method.locationOfCodeIndex(INSIDE);
                            // The two registered shapes: (line of index 17, last line, its index).
                            if (last != null && inside != null && inside.lineNumber() == 50 && last.lineNumber() == 53 && last.codeIndex() == 33) side = "parent";
                            else if (last != null && inside != null && inside.lineNumber() == 56 && last.lineNumber() == 63 && last.codeIndex() == 45) side = "fix";
                            else return "unobserved(the helper's line table is neither registered shape: inside=" + (inside == null ? null : inside.lineNumber())
                                    + " last=" + (last == null ? null : last.lineNumber() + "@" + last.codeIndex()) + ")";
                            beforeReturn = last.codeIndex();
                            for (Location place : new Location[] {method.locationOfCodeIndex(0), inside, last}) {
                                BreakpointRequest stop = requests.createBreakpointRequest(place);
                                stop.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
                                stop.enable();
                            }
                        } else if (event instanceof BreakpointEvent) {
                            ThreadReference thread = ((BreakpointEvent) event).thread();
                            String who = thread.name();
                            long index = ((BreakpointEvent) event).location().codeIndex();
                            if (who.equals("S") && index == 0 && phase == 0 && sAtEntry == null) {
                                sAtEntry = thread;
                                resume = false;
                            } else if (who.equals("L") && index == INSIDE && phase == 0 && lInside == null) {
                                lInside = thread;
                                resume = false;
                            } else if (who.equals("L") && index == beforeReturn && phase == 2 && lAtReturn == null) {
                                lAtReturn = thread;
                                resume = false;
                            } else if (!(who.equals("L") && index == 0) && !(who.equals("S") && index != 0 && phase >= 2)) {
                                unexpected.add(who + " at " + index + " in phase " + phase);
                            }
                        } else if (event instanceof ThreadDeathEvent) {
                            String who = ((ThreadDeathEvent) event).thread().name();
                            if (who.equals("S")) sEnded = true;
                            if (who.equals("L") && phase == 3) phase = 4;
                            else if (who.equals("L")) unexpected.add("L ended in phase " + phase);
                        } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                            connected = false;
                        }
                    }
                    if (resume) events.resume();
                    if (phase == 0 && sAtEntry != null && lInside != null) {
                        // L stands inside the monitor and S has read nothing. Let S go and see it wait for that monitor.
                        ObjectReference monitor = helper.classObject();
                        lOwnedWhenSEntered = lInside.ownedMonitors().contains(monitor) && indexInHelper(lInside) == INSIDE;
                        phase = 1;
                        sAtEntry.resume();
                        String last = "not looked at";
                        for (int tries = 0; tries < 2000 && !sContended && System.nanoTime() < deadline; tries++) {
                            Thread.sleep(2);
                            sAtEntry.suspend();
                            try {
                                int status = sAtEntry.status();
                                long index = indexInHelper(sAtEntry);
                                ObjectReference wanted = sAtEntry.currentContendedMonitor();
                                last = "status=" + status + " index=" + index + " contends=" + (wanted == null ? "nothing" : monitor.equals(wanted) ? "the class monitor" : "another monitor");
                                sContended = status == ThreadReference.THREAD_STATUS_MONITOR && index >= 0 && monitor.equals(wanted);
                            } finally {
                                sAtEntry.resume();
                            }
                        }
                        if (!sContended || !lOwnedWhenSEntered || indexInHelper(lInside) != INSIDE)
                            return "unobserved(gate: S waiting for the class monitor in getEmptyChunk=" + sContended + " (last seen: " + last + ") L owning it at 17=" + lOwnedWhenSEntered + ")";
                        phase = 2;
                        lInside.resume();
                    }
                    if (phase == 2 && lAtReturn != null && sEnded) {
                        // S's whole call has run and its thread has ended, while L has left the monitor and not returned.
                        if (indexInHelper(lAtReturn) != beforeReturn) return "unobserved(gate: L was not at its return when S ended)";
                        whileHeld = ((ArrayReference) helper.getValue(helper.fieldByName("emptyChunk"))).length();
                        phase = 3;
                        lAtReturn.resume();
                    }
                }
            } catch (VMDisconnectedException gone) {
                // The second JVM ended: what it printed and the phase reached decide below.
            }
            String origin = null, result = null;
            for (String line = lines.poll(5, TimeUnit.SECONDS); line != null && !line.equals("EOF"); line = lines.poll(5, TimeUnit.SECONDS)) {
                seen.add(line);
                if (line.startsWith("ORIGIN ")) origin = line.substring(7);
                if (line.startsWith("RESULT ")) result = line.substring(7);
            }
            String mine = CoderUtil.class.getProtectionDomain().getCodeSource().getLocation().toString();
            if (phase != 4 || !unexpected.isEmpty())
                return "unobserved(schedule: phase=" + phase + " side=" + side + " unexpected=" + unexpected + ")";
            if (result == null || !mine.equals(origin))
                return "unobserved(second JVM: result=" + result + " sameArchive=" + mine.equals(origin) + " output=" + seen + ")";
            return result + "|while-L-held=" + whileHeld + "|gate=L-held-before-return";
        } finally {
            child.destroyForcibly();
        }
    }
}
