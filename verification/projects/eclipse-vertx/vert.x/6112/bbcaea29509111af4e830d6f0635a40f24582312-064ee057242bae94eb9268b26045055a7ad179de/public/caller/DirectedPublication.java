import com.sun.jdi.ArrayReference;
import com.sun.jdi.Bootstrap;
import com.sun.jdi.ClassType;
import com.sun.jdi.Field;
import com.sun.jdi.IntegerValue;
import com.sun.jdi.LocalVariable;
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
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

/**
 * The histories that need one actor held inside the original releasePooled or acquirePooled.
 *
 * The pool offers no call that pauses a release between its compare-and-set and its next instruction. So a history
 * runs in a second JVM on the same ordered class path, and this JVM holds its two actors at instructions of the
 * original methods through the JDK's debugger interface (JDWP on 127.0.0.1). The bytecode that runs is the original
 * one: nothing is rewritten, and a stop is a breakpoint at a bytecode index, for one thread.
 *
 * The stops, by bytecode index, the same in both bindings. In releasePooled(BufferRecycler)V, for P:
 *   0        the entry: P has read nothing;
 *   30       the start of a loop round: P has read the head it will compare against (its local "next");
 *   64 / 70  parent / landing: the ifeq that follows the return of AtomicReferenceArray.compareAndSet (the
 *            invokevirtual at 61 / 67). P stands here with the comparison done and nothing after it executed. On the
 *            parent the store to the new node's link (putfield at 70) is still ahead; on the landing it is behind (53);
 *   67 / 73  parent / landing: the instruction the ifeq falls through to when the compare-and-set returned true;
 *   74       the instruction the ifeq jumps to when it returned false, before the head is read again.
 * In acquirePooled()BufferRecycler, for Q:
 *   0        the entry;
 *   24       the allocation of a new recycler: Q found the head empty;
 *   40       the getfield of the head node's link, about to execute: Q has read the head (its local "currentHead");
 *   49       the instruction the ifeq at 46 falls through to when Q's compare-and-set (43) returned true;
 *   59       the instruction it jumps to when that compare-and-set returned false.
 * Which pin is loaded is read from the bytes of the loaded release method: the opcodes at 61, 64 and 70, or at 53, 67
 * and 70, must be the invokevirtual, ifeq and putfield above, and the acquire's at 24, 40, 43 and 46 the new,
 * getfield, invokevirtual and ifeq. The branch targets are decoded from the same bytes.
 *
 * An actor that is not being run stands at its last stop. Every stop of both actors is installed in every history,
 * so the line's "schedule" is the whole path each actor took, in the order this JVM let them go. A stop named in
 * the schedule may carry what was read through the debugger while the actor stood there:
 *   head     the recycler the head cell's node holds, or "empty"; "(another node)" when that node is not P's own;
 *   expects  the recycler of the node the actor read as head and will compare against, or "null";
 *   link     the recycler of the node the new head (for P) or the read head (for Q) links to, or "null".
 * "X-returned" is the end of the actor's thread, whose one statement is the call. Anything not seen as scripted gives
 * "unobserved(...)".
 */
public class DirectedPublication {
    static final long LIMIT_SECONDS = 25;

    // The second JVM's fixture. The first JVM reads a, b and stage through the debugger, and sets stage to 1.
    static volatile Pools.Pool pool;
    static volatile Object a, b, taken;
    static volatile int stage;

    /** The second JVM: the fixture, the two actors and the quiescent readback of one history. */
    public static void main(String[] args) throws Exception {
        String binding = args[0], history = args[1];
        Class<?> striped = Class.forName(Pools.className(binding));  // prepared before an actor starts
        String line;
        try {
            line = history.startsWith("singleton") ? singleton() : twoActors(binding, history);
        } catch (Throwable failure) {
            line = "unobserved(" + failure + ")";
        }
        System.out.println("ORIGIN " + striped.getProtectionDomain().getCodeSource().getLocation());
        System.out.println("RESULT " + line);
        System.out.flush();
    }

    /**
     * P and Q are running and waiting before the pool is made. The pool is a fresh StripedLockFreePool(1). A and B are
     * acquired from it, A is released unless the history is "empty-stack", and the latch hands the fixture to both
     * actors. P releases B once. Q acquires once. After both threads have ended, the chain is walked and the pool is
     * drained with one more acquire (two for "stale-release-retries").
     */
    static String twoActors(String binding, String history) throws Exception {
        CountDownLatch started = new CountDownLatch(2), go = new CountDownLatch(1);
        Thread p = new Thread(() -> {
            started.countDown();
            PublicCaller.await(go);
            pool.release(b);
        }, "P");
        Thread q = new Thread(() -> {
            started.countDown();
            PublicCaller.await(go);
            taken = pool.acquire();
        }, "Q");
        p.start();
        q.start();
        PublicCaller.await(started);
        Pools.Pool made = Pools.striped(binding, 1);
        Object first = made.acquire(), second = made.acquire();
        if (first == null || second == null || first == second) return "unobserved(the two initial acquires did not give two recyclers)";
        if (!history.equals("empty-stack")) made.release(first);
        Pools.Names names = new Pools.Names().name(first, "A").name(second, "B");
        String initial = names.chain(Pools.chain(made.striped(), 0));
        a = first;
        b = second;
        pool = made;
        go.countDown();
        p.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
        q.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
        if (p.isAlive() || q.isAlive()) return "unobserved(a call did not end)";
        String chain = names.chain(Pools.chain(made.striped(), 0));
        String line = "initial=" + initial + "|acquire=" + names.of(taken) + "|chain=" + chain + "|drain=" + names.of(made.acquire());
        return history.equals("stale-release-retries") ? line + "|extra=" + names.of(made.acquire()) : line;
    }

    /**
     * The shipped singleton. One virtual thread V makes every acquire and the release of A, so all select one stack.
     * The platform thread P releases B. V acquires again when the first JVM says P is held (stage 1), says so
     * (stage 2), waits for P's thread to end, walks the stack B was released to and drains it.
     */
    static String singleton() throws Exception {
        Pools.Pool shipped = Pools.singleton();
        CountDownLatch primed = new CountDownLatch(1);
        String[] line = new String[1];
        Thread p = new Thread(() -> {
            PublicCaller.await(primed);
            shipped.release(b);
        }, "P");
        p.start();
        Thread v = Thread.ofVirtual().name("V").start(() -> {
            try {
                Object first = shipped.acquire(), second = shipped.acquire();
                if (first == null || second == null || first == second) {
                    line[0] = "unobserved(the two initial acquires did not give two recyclers)";
                    return;
                }
                shipped.release(first);
                Pools.Names names = new Pools.Names().name(first, "A").name(second, "B");
                Object striped = shipped.striped();
                int cell = Pools.cell(second);
                String initial = names.chain(Pools.chain(striped, cell));
                a = first;
                b = second;
                primed.countDown();
                long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(LIMIT_SECONDS);
                while (stage != 1) {
                    if (System.nanoTime() > deadline) {
                        line[0] = "unobserved(nobody said the release was held)";
                        return;
                    }
                    Thread.sleep(1);
                }
                taken = shipped.acquire();
                stage = 2;
                p.join(TimeUnit.SECONDS.toMillis(LIMIT_SECONDS));
                if (p.isAlive()) {
                    line[0] = "unobserved(the release did not end)";
                    return;
                }
                String chain = names.chain(Pools.chain(striped, cell));
                line[0] = PublicCaller.entry(first) + "|initial=" + initial + "|acquire=" + names.of(taken) + "|chain=" + chain
                        + "|drain=" + names.of(shipped.acquire());
            } catch (Throwable failure) {
                line[0] = "unobserved(" + failure + ")";
            } finally {
                primed.countDown();
            }
        });
        v.join(TimeUnit.SECONDS.toMillis(2 * LIMIT_SECONDS));
        return line[0] == null ? "unobserved(the virtual thread did not end)" : line[0];
    }

    static final class Unobserved extends Exception {
        Unobserved(String why) {
            super(why);
        }
    }

    /** The stops of one loaded pool class, checked against the bytes of its two methods. */
    static final class Sites {
        final Method release, acquire;
        final String pin;
        final long loop = 30, casNext, success, fail;
        final long fresh = 24, linkRead = 40, popped, retry;

        Sites(ReferenceType type, String binding) throws Unobserved {
            String recycler = binding.equals("v3") ? "Ltools/jackson/core/util/BufferRecycler;" : "Lcom/fasterxml/jackson/core/util/BufferRecycler;";
            List<Method> releases = type.methodsByName("releasePooled", "(" + recycler + ")V"), acquires = type.methodsByName("acquirePooled", "()" + recycler);
            if (releases.size() != 1 || acquires.size() != 1) throw new Unobserved("the loaded pool class does not declare the two entries once each");
            release = releases.get(0);
            acquire = acquires.get(0);
            byte[] r = release.bytecodes(), q = acquire.bytecodes();
            boolean parent = at(r, 61) == 0xb6 && at(r, 64) == 0x99 && at(r, 70) == 0xb5;
            boolean landing = at(r, 53) == 0xb5 && at(r, 67) == 0xb6 && at(r, 70) == 0x99;
            if (parent == landing || at(r, 30) != 0x2d) throw new Unobserved("the loaded release method is neither registered shape");
            pin = parent ? "parent" : "fix";
            casNext = parent ? 64 : 70;
            success = casNext + 3;
            fail = casNext + branch(r, (int) casNext);
            if (at(q, 24) != 0xbb || at(q, 40) != 0xb4 || at(q, 43) != 0xb6 || at(q, 46) != 0x99)
                throw new Unobserved("the loaded acquire method is not the registered shape");
            popped = 49;
            retry = 46 + branch(q, 46);
            if (fail != 74 || retry != 59) throw new Unobserved("a branch of the loaded methods goes elsewhere than registered: " + fail + ", " + retry);
        }

        static int at(byte[] code, int index) {
            return index < code.length ? code[index] & 0xff : -1;
        }

        static int branch(byte[] code, int index) {
            return (short) ((at(code, index + 1) << 8) | at(code, index + 2));
        }

        long[] stops(String who) {
            return who.equals("P") ? new long[] {0, loop, casNext, success, fail} : new long[] {0, fresh, linkRead, popped, retry};
        }
    }

    /** One attached second JVM: its events, the actors' stops, and the schedule let through so far. */
    static final class Session {
        final VirtualMachine vm;
        final EventRequestManager requests;
        final String binding;
        final long deadline;
        final Map<String, ThreadReference> actors = new HashMap<>();
        final Map<String, Deque<Long>> stops = new HashMap<>();
        final Set<String> ended = new HashSet<>();
        final List<String> schedule = new ArrayList<>();
        Sites sites;
        boolean connected = true;

        Session(VirtualMachine vm, String binding, long deadline) {
            this.vm = vm;
            this.requests = vm.eventRequestManager();
            this.binding = binding;
            this.deadline = deadline;
        }

        void start() {
            ClassPrepareRequest prepared = requests.createClassPrepareRequest();
            prepared.addClassFilter(Pools.className(binding));
            prepared.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            prepared.enable();
            ThreadStartRequest starts = requests.createThreadStartRequest();
            starts.addPlatformThreadsOnlyFilter();
            starts.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            starts.enable();
            ThreadDeathRequest ends = requests.createThreadDeathRequest();
            ends.addPlatformThreadsOnlyFilter();
            ends.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            ends.enable();
            vm.resume();
        }

        /** Take one set of events. A breakpoint leaves its thread held; everything else is let go at once. */
        void pump() throws Exception {
            long left = TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime());
            EventSet events = left <= 0 ? null : vm.eventQueue().remove(left);
            if (events == null) throw new Unobserved("the schedule did not finish in time");
            boolean resume = true;
            for (Event event : events) {
                if (event instanceof ClassPrepareEvent) {
                    sites = new Sites(((ClassPrepareEvent) event).referenceType(), binding);
                } else if (event instanceof ThreadStartEvent) {
                    ThreadReference thread = ((ThreadStartEvent) event).thread();
                    String who = thread.name();
                    if (who.equals("P") || who.equals("Q")) {
                        if (sites == null) throw new Unobserved(who + " started before the pool class was prepared");
                        actors.put(who, thread);
                        for (long index : sites.stops(who)) {
                            BreakpointRequest stop = requests.createBreakpointRequest((who.equals("P") ? sites.release : sites.acquire).locationOfCodeIndex(index));
                            stop.addThreadFilter(thread);
                            stop.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
                            stop.enable();
                        }
                    }
                } else if (event instanceof BreakpointEvent) {
                    BreakpointEvent hit = (BreakpointEvent) event;
                    stops.computeIfAbsent(hit.thread().name(), who -> new ArrayDeque<>()).add(hit.location().codeIndex());
                    resume = false;
                } else if (event instanceof ThreadDeathEvent) {
                    ended.add(((ThreadDeathEvent) event).thread().name());
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    connected = false;
                }
            }
            if (resume) events.resume();
        }

        /** The next stop of an actor that is running. */
        long stop(String who) throws Exception {
            Deque<Long> mine = stops.computeIfAbsent(who, name -> new ArrayDeque<>());
            while (mine.isEmpty()) {
                if (ended.contains(who)) throw new Unobserved(who + " returned where a stop was expected");
                if (!connected) throw new Unobserved("the second JVM ended early");
                pump();
            }
            return mine.remove();
        }

        /** An actor's first stop is its method's entry: it stands there until the script runs it. */
        void entry(String who) throws Exception {
            long at = stop(who);
            if (at != 0) throw new Unobserved(who + " first stopped at " + at);
        }

        /** Let a held actor run to its next stop, which must be this one, and note what is read there. */
        void to(String who, long index, String read) throws Exception {
            actors.get(who).resume();
            long at = stop(who);
            if (at != index) throw new Unobserved(who + " stopped at " + at + ", not at " + index);
            schedule.add(who + "@" + at + note(who, read));
        }

        /** Read again at the stop an actor still stands at. */
        void still(String who, long index, String read) throws Exception {
            schedule.add(who + "-held@" + index + note(who, read));
        }

        /** Let a held actor run to the end of its thread. */
        void end(String who) throws Exception {
            actors.get(who).resume();
            while (!ended.contains(who)) {
                Deque<Long> mine = stops.get(who);
                if (mine != null && !mine.isEmpty()) throw new Unobserved(who + " stopped at " + mine.peek() + " where its return was expected");
                if (!connected) throw new Unobserved("the second JVM ended early");
                pump();
            }
            schedule.add(who + "-returned");
        }

        ReferenceType fixture() throws Unobserved {
            List<ReferenceType> types = vm.classesByName(DirectedPublication.class.getName());
            if (types.size() != 1) throw new Unobserved("the second JVM's fixture class is not loaded once");
            return types.get(0);
        }

        /** A, B or "other": the fixture's name for a recycler, by identity. */
        String name(ObjectReference recycler) throws Unobserved {
            ReferenceType fixture = fixture();
            if (recycler == null) return "null";
            if (recycler.equals(fixture.getValue(fixture.fieldByName("a")))) return "A";
            if (recycler.equals(fixture.getValue(fixture.fieldByName("b")))) return "B";
            return "other";
        }

        static ObjectReference field(ObjectReference object, String name) {
            return (ObjectReference) object.getValue(object.referenceType().fieldByName(name));
        }

        String node(ObjectReference node, String whenNone) throws Unobserved {
            return node == null ? whenNone : name(field(node, "value"));
        }

        static ObjectReference local(StackFrame frame, String name) throws Exception {
            LocalVariable variable = frame.visibleVariableByName(name);
            if (variable == null) throw new Unobserved("the local " + name + " is not visible at " + frame.location().codeIndex());
            return (ObjectReference) frame.getValue(variable);
        }

        /** The node in one cell of the pool's head array, read from the array object itself. */
        static ObjectReference head(ObjectReference striped, int cell) {
            return (ObjectReference) ((ArrayReference) field(field(striped, "topStacks"), "array")).getValue(cell);
        }

        String note(String who, String read) throws Exception {
            if (read == null) return "";
            StackFrame frame = actors.get(who).frame(0);
            ObjectReference striped = frame.thisObject();
            if (who.equals("P")) {
                ObjectReference recycler = (ObjectReference) frame.getArgumentValues().get(0);
                int cell = ((IntegerValue) recycler.getValue(recycler.referenceType().fieldByName("slot"))).value();
                ObjectReference head = head(striped, cell);
                if (read.equals("expected")) return "[head=" + node(head, "empty") + ",expects=" + node(local(frame, "next"), "null") + "]";
                ObjectReference mine = local(frame, "newHead");
                return "[head=" + node(head, "empty") + (head != null && !head.equals(mine) ? "(another node)" : "")
                        + ",link=" + node(field(mine, "next"), "null") + "]";
            }
            LocalVariable index = frame.visibleVariableByName("index");
            if (index == null) throw new Unobserved("the local index is not visible at " + frame.location().codeIndex());
            ObjectReference head = head(striped, ((IntegerValue) frame.getValue(index)).value());
            if (read.equals("head")) return "[head=" + node(head, "empty") + "]";
            ObjectReference current = local(frame, "currentHead");
            return "[head=" + node(head, "empty") + ",expects=" + node(current, "null") + ",link=" + node(field(current, "next"), "null") + "]";
        }

        /** Tell the second JVM's virtual thread that P is held, and wait until it says its acquire returned. */
        void virtualAcquire() throws Exception {
            ClassType fixture = (ClassType) fixture();
            Field stage = fixture.fieldByName("stage");
            fixture.setValue(stage, vm.mirrorOf(1));
            while (((IntegerValue) fixture.getValue(stage)).value() != 2) {
                if (System.nanoTime() > deadline) throw new Unobserved("V's acquire did not return while P was held");
                Thread.sleep(2);
            }
            schedule.add("V-acquired");
        }

        void play(String history) throws Exception {
            entry("P");
            if (!history.startsWith("singleton")) entry("Q");
            Sites s = sites;
            switch (history) {
                case "acquire-inside-window":   // T5.1, and T5.5 on an empty stack
                case "empty-stack":
                    to("P", s.loop, "expected");
                    to("P", s.casNext, "published");
                    to("Q", s.linkRead, "link");
                    to("Q", s.popped, null);
                    end("Q");
                    to("P", s.success, null);
                    end("P");
                    break;
                case "release-returns-first":   // T5.2
                    to("P", s.loop, "expected");
                    to("P", s.casNext, "published");
                    to("P", s.success, null);
                    end("P");
                    to("Q", s.linkRead, "link");
                    to("Q", s.popped, null);
                    end("Q");
                    break;
                case "stale-release-retries":   // T5.6
                    to("P", s.loop, "expected");
                    to("Q", s.linkRead, "link");
                    to("Q", s.popped, null);
                    end("Q");
                    to("P", s.casNext, "published");
                    to("P", s.fail, null);
                    to("P", s.loop, "expected");
                    to("P", s.casNext, "published");
                    to("P", s.success, null);
                    end("P");
                    break;
                case "stale-acquire-retries":   // T5.18
                    to("Q", s.linkRead, "link");
                    to("P", s.loop, "expected");
                    to("P", s.casNext, "published");
                    to("P", s.success, null);
                    end("P");
                    to("Q", s.retry, "head");
                    to("Q", s.linkRead, "link");
                    to("Q", s.popped, null);
                    end("Q");
                    break;
                case "link-read-after-store":   // T5.19
                    to("P", s.loop, "expected");
                    to("P", s.casNext, "published");
                    to("Q", s.linkRead, "link");
                    to("P", s.success, null);
                    end("P");
                    still("Q", s.linkRead, "link");
                    to("Q", s.popped, null);
                    end("Q");
                    break;
                case "singleton-acquire-inside-window":   // T5.20
                    to("P", s.loop, "expected");
                    to("P", s.casNext, "published");
                    virtualAcquire();
                    to("P", s.success, null);
                    end("P");
                    break;
                default:
                    throw new Unobserved("no schedule for " + history);
            }
            requests.deleteAllBreakpoints();
        }

        /** After the script: let the second JVM read back, print and end. */
        void untilGone() throws Exception {
            try {
                while (connected) pump();
            } catch (VMDisconnectedException gone) {
                connected = false;
            }
        }
    }

    /** Run the second JVM under this one's schedule and give its line, or why the schedule was not seen. */
    static String scheduled(String binding, String history) throws Exception {
        String java = System.getProperty("java.home") + "/bin/java";
        Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx128m", "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:0",
                "-cp", System.getProperty("java.class.path"), DirectedPublication.class.getName(), binding, history).redirectErrorStream(true).start();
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
            if (!vm.canGetBytecodes()) return "unobserved(this JVM does not give a debugger a method's bytecodes)";
            Session session = new Session(vm, binding, deadline);
            String pin;
            try {
                session.start();
                session.play(history);
                pin = session.sites.pin;
                session.untilGone();
            } catch (Unobserved why) {
                return "unobserved(" + why.getMessage() + "; seen: " + String.join(";", session.schedule) + ")";
            } catch (VMDisconnectedException gone) {
                return "unobserved(the second JVM went away; seen: " + String.join(";", session.schedule) + ")";
            }
            String origin = null, result = null;
            for (String line = lines.poll(5, TimeUnit.SECONDS); line != null && !line.equals("EOF"); line = lines.poll(5, TimeUnit.SECONDS)) {
                seen.add(line);
                if (line.startsWith("ORIGIN ")) origin = line.substring(7);
                if (line.startsWith("RESULT ")) result = line.substring(7);
            }
            String mine = Class.forName(Pools.className(binding)).getProtectionDomain().getCodeSource().getLocation().toString();
            if (result == null || !mine.equals(origin))
                return "unobserved(second JVM: result=" + result + " sameArchive=" + mine.equals(origin) + " output=" + seen + ")";
            return result + "|schedule=" + String.join(";", session.schedule);
        } finally {
            child.destroyForcibly();
        }
    }
}
