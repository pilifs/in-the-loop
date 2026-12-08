import com.sun.jdi.Bootstrap;
import com.sun.jdi.IntegerValue;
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
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.apache.commons.pool2.impl.GenericObjectPool;

/**
 * T1.9: two returns of two different loans that both decide there is room in the one idle place before either
 * inserts. The original returnObject() offers no callback between its reading of the idle size and its insertion,
 * so the history runs in a second JVM on the same ordered class path, and this JVM holds each returning thread at
 * the entry of LinkedBlockingDeque.addLast, called from GenericObjectPool.returnObject, through the JDK's debugger
 * interface (JDWP on 127.0.0.1). The bytecode that runs is the original one: nothing is rewritten or loaded apart.
 *
 * A thread at that entry has taken the admitting branch and has not inserted. When both are held there the idle
 * deque's own count is read and must be 0. A is then let go to the end of its call, the count must be 1, and B is
 * let go. The second JVM reads back as every history does and prints the tuple. Anything not seen that way gives
 * "unobserved(...)".
 */
public class OverlappingReturns {
    static final String DEQUE = "org.apache.commons.pool2.impl.LinkedBlockingDeque";
    static final long LIMIT_SECONDS = 25;

    /** The second JVM: borrow A then B from an empty pool and return each loan on its own running actor. */
    public static void main(String[] args) throws Exception {
        PublicCaller.Recorder factory = new PublicCaller.Recorder();
        GenericObjectPool<PublicCaller.Token> pool = PublicCaller.pool(factory, 1, false);
        PublicCaller.Token a = pool.borrowObject(), b = pool.borrowObject();
        PublicCaller.Actor first = new PublicCaller.Actor("A", () -> pool.returnObject(a));
        PublicCaller.Actor second = new PublicCaller.Actor("B", () -> pool.returnObject(b));
        first.go.countDown();
        second.go.countDown();
        boolean finished = first.done.await(LIMIT_SECONDS, TimeUnit.SECONDS) & second.done.await(LIMIT_SECONDS, TimeUnit.SECONDS);
        String destroyed = factory.destructions();
        String result = !finished ? "unobserved(a return did not finish)"
                : PublicCaller.readback(pool, factory) + PublicCaller.errors(first, second) + (destroyed.equals("[]") ? "" : "|destroyed=" + destroyed);
        System.out.println("ORIGIN " + GenericObjectPool.class.getProtectionDomain().getCodeSource().getLocation());
        System.out.println("RESULT " + result);
        System.out.flush();
    }

    static int count(ObjectReference deque) {
        return ((IntegerValue) deque.getValue(deque.referenceType().fieldByName("count"))).value();
    }

    /** Run the second JVM under this one's schedule and give its tuple, or why the schedule was not seen. */
    static String scheduled() throws Exception {
        String java = System.getProperty("java.home") + "/bin/java";
        Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx128m", "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:0",
                "-cp", System.getProperty("java.class.path"), OverlappingReturns.class.getName()).redirectErrorStream(true).start();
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

            EventRequestManager requests = vm.eventRequestManager();
            ClassPrepareRequest prepared = requests.createClassPrepareRequest();
            prepared.addClassFilter(DEQUE);
            prepared.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            prepared.enable();
            ThreadDeathRequest ends = requests.createThreadDeathRequest();
            ends.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            ends.enable();
            // A class the second JVM prepared before this one attached would give no event: it has not started yet.
            for (ReferenceType loaded : vm.classesByName(DEQUE)) hold(requests, loaded);
            vm.resume();

            Map<String, ThreadReference> held = new HashMap<>();
            List<String> unexpected = new ArrayList<>();
            ObjectReference deque = null;
            int phase = 0, countWhenBothHeld = -1, countAfterA = -1;
            boolean connected = true;
            try {
                while (connected) {
                    EventSet events = vm.eventQueue().remove(Math.max(1, TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime())));
                    if (events == null) return "unobserved(the schedule did not finish: phase=" + phase + " held=" + held.keySet() + ")";
                    boolean resume = true;
                    for (Event event : events) {
                        if (event instanceof ClassPrepareEvent) {
                            hold(requests, ((ClassPrepareEvent) event).referenceType());
                        } else if (event instanceof BreakpointEvent) {
                            ThreadReference thread = ((BreakpointEvent) event).thread();
                            Location at = thread.frame(0).location(), from = thread.frame(1).location();
                            String who = thread.name();
                            if (phase == 0 && (who.equals("A") || who.equals("B")) && !held.containsKey(who) && at.method().name().equals("addLast")
                                    && from.declaringType().name().equals(PublicCaller.POOL) && from.method().name().equals("returnObject")) {
                                held.put(who, thread);
                                deque = thread.frame(0).thisObject();
                                resume = false;
                            } else {
                                unexpected.add(who + " in " + at.method().name() + " from " + from.declaringType().name() + "." + from.method().name());
                            }
                        } else if (event instanceof ThreadDeathEvent) {
                            String who = ((ThreadDeathEvent) event).thread().name();
                            if (phase == 1 && who.equals("A")) {
                                countAfterA = count(deque);
                                phase = 2;
                                held.get("B").resume();
                            } else if (phase == 2 && who.equals("B")) {
                                phase = 3;
                            }
                        } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                            connected = false;
                        }
                    }
                    if (resume) events.resume();
                    if (phase == 0 && held.size() == 2) {
                        countWhenBothHeld = count(deque);
                        phase = 1;
                        held.get("A").resume();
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
            String mine = GenericObjectPool.class.getProtectionDomain().getCodeSource().getLocation().toString();
            if (phase != 3 || countWhenBothHeld != 0 || countAfterA != 1 || !unexpected.isEmpty())
                return "unobserved(schedule: phase=" + phase + " idleWhenBothHeld=" + countWhenBothHeld + " idleAfterA=" + countAfterA + " unexpected=" + unexpected + ")";
            if (result == null || !mine.equals(origin))
                return "unobserved(second JVM: result=" + result + " samePoolArchive=" + mine.equals(origin) + ")";
            return result + "|gate=both-admitted-at-idle-0";
        } finally {
            child.destroyForcibly();
        }
    }

    /** Hold every thread that enters an insertion at either end of the idle deque. */
    static void hold(EventRequestManager requests, ReferenceType deque) {
        for (String name : new String[] {"addLast", "addFirst"}) {
            for (Method method : deque.methodsByName(name, "(Ljava/lang/Object;)V")) {
                BreakpointRequest entry = requests.createBreakpointRequest(method.location());
                entry.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
                entry.enable();
            }
        }
    }
}
