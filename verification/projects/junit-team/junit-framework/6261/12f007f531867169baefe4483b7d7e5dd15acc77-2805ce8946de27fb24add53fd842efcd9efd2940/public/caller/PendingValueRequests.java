import com.sun.jdi.ArrayReference;
import com.sun.jdi.Bootstrap;
import com.sun.jdi.ClassType;
import com.sun.jdi.Field;
import com.sun.jdi.IncompatibleThreadStateException;
import com.sun.jdi.IntegerValue;
import com.sun.jdi.Location;
import com.sun.jdi.Method;
import com.sun.jdi.ObjectCollectedException;
import com.sun.jdi.ObjectReference;
import com.sun.jdi.ReferenceType;
import com.sun.jdi.StackFrame;
import com.sun.jdi.StringReference;
import com.sun.jdi.ThreadReference;
import com.sun.jdi.VMDisconnectedException;
import com.sun.jdi.Value;
import com.sun.jdi.VirtualMachine;
import com.sun.jdi.connect.AttachingConnector;
import com.sun.jdi.connect.Connector;
import com.sun.jdi.event.BreakpointEvent;
import com.sun.jdi.event.ClassPrepareEvent;
import com.sun.jdi.event.Event;
import com.sun.jdi.event.EventSet;
import com.sun.jdi.event.ExceptionEvent;
import com.sun.jdi.event.ThreadDeathEvent;
import com.sun.jdi.event.ThreadStartEvent;
import com.sun.jdi.event.VMDeathEvent;
import com.sun.jdi.event.VMDisconnectEvent;
import com.sun.jdi.request.BreakpointRequest;
import com.sun.jdi.request.ClassPrepareRequest;
import com.sun.jdi.request.EventRequest;
import com.sun.jdi.request.EventRequestManager;
import com.sun.jdi.request.ExceptionRequest;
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
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.platform.engine.support.store.NamespacedHierarchicalStore;

/**
 * The histories in which a thread asks the store for a value that is still being created.
 *
 * Whether a caller waits, and on what, is not something the store's public calls report: on the parent the creator
 * that asks for its own value never returns. So a history runs in a second JVM on the same ordered class path, and
 * this JVM watches its actors through the JDK's debugger interface (JDWP on 127.0.0.1). The bytecode that runs is the
 * original one: nothing is rewritten. A stop is a breakpoint for one thread, and the thread stands there until the
 * script lets it go on; the first throw of a tracked exception is a stop as well. The observer calls no method of
 * the second JVM and never formats a key.
 *
 * A history's line is every stop of every actor in the order the script took them, then the outcome:
 *   creator(K)[S1,runner=A]   the first statement of the creator for K, running inside DeferredSupplier.run() of the
 *                             supplier S1 (suppliers are numbered as the script meets them); runner is that
 *                             supplier's field, a thread's name or null. The parent's supplier has no such field.
 *   get[S1,runner=A]          the entry of DeferredSupplier.get() or getOrThrow() on S1, the store's two reads of a
 *   getOrThrow[S1,runner=..]  deferred value.
 *   task.get[T1:NEW,runner=A] the invokevirtual of FutureTask.get() inside that read (bytecode index 4 on the parent,
 *                             8 on the fix), about to execute: the guard, where there is one, has passed. T1 is S1's
 *                             task, with its state, and while it is NEW the thread FutureTask records as its runner.
 *   threw[e1=Type@a<b<c]      the first throw of a PreconditionViolationException (e1, e2, ...) or of the fixture's
 *                             own exception E: the throwing method, then the frames of DeferredSupplier and of
 *                             Commons' Preconditions under it, down to the supplier's read or run.
 *   inner[call threw e1]      what a public call made by the fixture returned (V, W, X, null) or threw, by identity:
 *   outer[call->V] read[..]   the nested call, the first call, a later call.
 *   parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]
 *                             the actor was sampled waiting: its thread is in the WAITING state inside
 *                             FutureTask.awaitDone of T1 and Thread.parkBlocker is T1. waiters are the threads in T1's
 *                             own wait list, inside the tasks whose FutureTask.run is on this thread's stack, map the
 *                             store's entries as its ConcurrentHashMap holds them (S1, or Value(X) for a stored value).
 *   end                       the actor's thread ended.
 * outcome is "completed" (every actor ended), "self-wait" (the one parked actor is the runner of the unfinished task
 * it waits on) or "wait-cycle" (two parked actors, each the runner of the task the other waits on). fallback is how
 * often a fallback creator ran, and message(e1) the first precondition violation's message with each thread shown as
 * its name. A history whose stops were not seen as scripted gives "unobserved(...)", which matches no prediction.
 *
 * In the history "two-creators" the supplier's runner field is left out of every stop, on both pins: creator(K)[S1],
 * get[S2]. That history is registered to give the same line on both revisions, and the parent's supplier has no such
 * field to show. The runner FutureTask itself records, which both pins have, stays in task.get[..] and parked[..].
 */
public class PendingValueRequests {
    static final long LIMIT_SECONDS = 25;
    static final String STORE = "org.junit.platform.engine.support.store.NamespacedHierarchicalStore";
    static final String SUPPLIER = STORE + "$DeferredSupplier";
    static final String PRECONDITIONS = "org.junit.platform.commons.util.Preconditions";
    static final String VIOLATION = "org.junit.platform.commons.PreconditionViolationException";
    static final String NS = "extensions";

    /** An immutable key: equal by its label, hash code 42, displayed as its label. */
    static class Key {
        final String label;

        Key(String label) {
            this.label = label;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Key && ((Key) other).label.equals(label);
        }

        @Override
        public int hashCode() {
            return 42;
        }

        @Override
        public String toString() {
            return label;
        }
    }

    /** The same key, except that asking for its display throws NO_DISPLAY. */
    static final class UndisplayableKey extends Key {
        UndisplayableKey(String label) {
            super(label);
        }

        @Override
        public String toString() {
            throw NO_DISPLAY;
        }
    }

    static final class CreatorFailure extends RuntimeException {
        CreatorFailure() {
            super("the creator's own failure");
        }
    }

    // The second JVM's fixture. The first JVM reads these through the debugger and compares references.
    static final Object V = new Object(), W = new Object(), X = new Object();
    static final Key K = new Key("K"), L = new Key("L");
    static final UndisplayableKey U = new UndisplayableKey("U");
    static final RuntimeException FAILURE = new CreatorFailure();
    static final IllegalStateException NO_DISPLAY = new IllegalStateException("this key has no display");
    static final AtomicInteger FALLBACKS = new AtomicInteger();
    static volatile NamespacedHierarchicalStore<String> store, child;

    // What the first JVM stops at. The bodies are empty: the arguments are read through the debugger.
    static void ready(String actor) {
    }

    static void creator(String key) {
    }

    static void seen(String kind, String call, Object returned, Throwable thrown) {
    }

    static void counted(int fallbacks) {
    }

    interface Call {
        Object make();
    }

    /** One public call. Its outcome is shown to the first JVM and handed on unchanged. */
    static Object shown(String kind, String call, Call body) {
        Object returned;
        try {
            returned = body.make();
        } catch (RuntimeException | Error thrown) {
            seen(kind, call, null, thrown);
            throw thrown;
        }
        seen(kind, call, returned, null);
        return returned;
    }

    /** The same for a call after which the actor goes on, whatever the call did. */
    static void tried(String kind, String call, Call body) {
        try {
            shown(kind, call, body);
        } catch (RuntimeException | Error shownAlready) {
            // the actor's next statement follows
        }
    }

    static Function<Object, Object> fallback(Object value) {
        return key -> {
            FALLBACKS.incrementAndGet();
            return value;
        };
    }

    static Object fail() {
        throw FAILURE;
    }

    @SuppressWarnings("deprecation")
    static Object call(String api, NamespacedHierarchicalStore<String> target, Object key) {
        switch (api) {
            case "computeIfAbsent": return target.computeIfAbsent(NS, key, fallback(W));
            case "getOrComputeIfAbsent": return target.getOrComputeIfAbsent(NS, key, fallback(W));
            case "get": return target.get(NS, key);
            case "remove": return target.remove(NS, key);
            case "put": return target.put(NS, key, X);
            default: throw new IllegalArgumentException("no such call: " + api);
        }
    }

    /** A creator that makes one more public call for a key before it returns V, and lets that call's failure through. */
    static Function<Object, Object> asking(String name, String text, Call inner) {
        return key -> {
            creator(name);
            shown("inner", text, inner);
            return V;
        };
    }

    /** One outer call for a key whose creator makes the inner call for the same key on the same store. */
    @SuppressWarnings("deprecation")
    static void nested(String outer, String inner, Key key) {
        String name = key.label;
        Function<Object, Object> creator = asking(name, inner + "(" + name + (inner.equals("put") ? ",X" : "") + ")", () -> call(inner, store, key));
        tried("outer", outer + "(" + name + ")", () -> outer.equals("computeIfAbsent") ? store.computeIfAbsent(NS, key, creator) : store.getOrComputeIfAbsent(NS, key, creator));
    }

    static Runnable[] actors(Runnable... bodies) {
        return bodies;
    }

    /** What each actor does in one history. A is the first actor, B the second where there is one. */
    static Runnable[] bodies(String history) {
        switch (history) {
            case "compute-asks-compute":                // T6.1
                return actors(() -> nested("computeIfAbsent", "computeIfAbsent", K));
            case "compute-asks-older-compute":          // T6.9
                return actors(() -> nested("computeIfAbsent", "getOrComputeIfAbsent", K));
            case "compute-asks-get":
                return actors(() -> nested("computeIfAbsent", "get", K));
            case "older-compute-asks-compute":
                return actors(() -> nested("getOrComputeIfAbsent", "computeIfAbsent", K));
            case "older-compute-asks-older-compute":
                return actors(() -> nested("getOrComputeIfAbsent", "getOrComputeIfAbsent", K));
            case "older-compute-asks-get":              // T6.6
                return actors(() -> {
                    nested("getOrComputeIfAbsent", "get", K);
                    tried("read", "get(K)", () -> store.get(NS, K));
                    tried("read", "remove(K)", () -> store.remove(NS, K));
                    tried("read", "get(K)", () -> store.get(NS, K));
                });
            case "undisplayable-key":                   // T6.7
                return actors(() -> {
                    NamespacedHierarchicalStore<String> other = new NamespacedHierarchicalStore<>(null);
                    tried("ordinary", "computeIfAbsent(U)", () -> other.computeIfAbsent(NS, U, key -> V));
                    tried("ordinary", "get(U)", () -> other.get(NS, U));
                    nested("computeIfAbsent", "computeIfAbsent", U);
                });
            case "child-asks-for-root-value":           // T6.10
                return actors(() -> {
                    child = store.newChild();
                    tried("outer", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K,
                            asking("K", "child.computeIfAbsent(K)", () -> child.computeIfAbsent(NS, K, fallback(W)))));
                });
            case "two-levels":                          // T6.11
                return actors(() -> tried("outer", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K,
                        asking("K", "computeIfAbsent(L)", () -> store.computeIfAbsent(NS, L, key -> {
                            creator("L");
                            shown("inner", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K, fallback(W)));
                            return W;
                        })))));
            case "compute-puts":                        // T6.12
                return actors(() -> {
                    nested("computeIfAbsent", "put", K);
                    tried("read", "get(K)", () -> store.get(NS, K));
                });
            case "creator-returns":                     // T6.5
                return actors(() -> {
                    tried("outer", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K, key -> {
                        creator("K");
                        return V;
                    }));
                    tried("read", "get(K)", () -> store.get(NS, K));
                });
            case "creator-throws":
                return actors(() -> {
                    tried("outer", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K, key -> {
                        creator("K");
                        return fail();
                    }));
                    tried("read", "get(K)", () -> store.get(NS, K));
                    tried("retry", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K, key -> {
                        creator("K");
                        return V;
                    }));
                    tried("read", "get(K)", () -> store.get(NS, K));
                });
            case "second-waiter-creator-first":         // T6.4
            case "second-waiter-waiter-first":
                return actors(() -> tried("outer", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K, key -> {
                    creator("K");
                    return V;
                })), () -> tried("outer", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K, fallback(W))));
            case "two-creators":                        // T6.13
                return actors(() -> tried("outer", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K,
                        asking("K", "computeIfAbsent(L)", () -> store.computeIfAbsent(NS, L, fallback(W))))),
                        () -> tried("outer", "computeIfAbsent(L)", () -> store.computeIfAbsent(NS, L, key -> {
                            creator("L");
                            shown("inner", "computeIfAbsent(K)", () -> store.computeIfAbsent(NS, K, fallback(V)));
                            return W;
                        })));
            default:
                throw new IllegalArgumentException("no such history: " + history);
        }
    }

    /**
     * The second JVM. The actors are running and waiting before the store is made: a new
     * NamespacedHierarchicalStore<String>(null), no close action. Each actor stops at ready() before its first
     * statement. A history that never ends is ended by the first JVM.
     */
    public static void main(String[] args) throws Exception {
        String history = args[0];
        Class<?> supplier = Class.forName(SUPPLIER);  // prepared before an actor starts, so that its stops exist then
        System.out.println("ORIGIN " + supplier.getProtectionDomain().getCodeSource().getLocation());
        System.out.flush();
        Runnable[] bodies = bodies(history);
        CountDownLatch started = new CountDownLatch(bodies.length), go = new CountDownLatch(1);
        Thread[] actors = new Thread[bodies.length];
        for (int i = 0; i < bodies.length; i++) {
            Runnable body = bodies[i];
            String name = i == 0 ? "A" : "B";
            actors[i] = new Thread(() -> {
                started.countDown();
                PublicCaller.await(go);
                ready(name);
                body.run();
            }, name);
            actors[i].start();
        }
        PublicCaller.await(started);
        store = new NamespacedHierarchicalStore<>(null);
        go.countDown();
        for (Thread actor : actors) actor.join();
        if (history.startsWith("second-waiter")) tried("read", "get(K)", () -> store.get(NS, K));
        counted(FALLBACKS.get());
        System.out.println("RESULT completed");
        System.out.flush();
    }

    static final class Unobserved extends Exception {
        Unobserved(String why) {
            super(why);
        }
    }

    /** One attached second JVM: its events, the stops its threads stand at, and the line so far. */
    static final class Session {
        static final long SAMPLE_NANOS = TimeUnit.MILLISECONDS.toNanos(120);
        static final String[] STATES = {"NEW", "COMPLETING", "NORMAL", "EXCEPTIONAL", "CANCELLED", "INTERRUPTING", "INTERRUPTED"};
        final VirtualMachine vm;
        final EventRequestManager requests;
        final long deadline;
        final Map<String, ThreadReference> threads = new HashMap<>();
        final Map<String, Deque<Event>> standing = new HashMap<>();
        final Set<String> held = new HashSet<>(), ended = new HashSet<>();
        final Set<Long> thrown = new HashSet<>();
        final Map<Long, String> suppliers = new HashMap<>(), tasks = new HashMap<>(), failures = new HashMap<>();
        final Map<String, String[]> parked = new LinkedHashMap<>();
        final List<String> line = new ArrayList<>();
        ReferenceType fixture;
        Method ready, creator, seen, counted, get, getOrThrow;
        boolean fix, connected = true, fields = true;
        long taskGet;
        int violations;
        Integer fallbacks;
        String message, outcome;

        Session(VirtualMachine vm, long deadline) {
            this.vm = vm;
            this.requests = vm.eventRequestManager();
            this.deadline = deadline;
        }

        void start() {
            for (String name : new String[] {PendingValueRequests.class.getName(), SUPPLIER}) {
                ClassPrepareRequest prepared = requests.createClassPrepareRequest();
                prepared.addClassFilter(name);
                prepared.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
                prepared.enable();
            }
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

        static Method only(ReferenceType type, String name, String signature) throws Unobserved {
            List<Method> found = type.methodsByName(name, signature);
            if (found.size() != 1) throw new Unobserved(type.name() + " does not declare " + name + signature + " once");
            return found.get(0);
        }

        static int at(byte[] code, int index) {
            return index < code.length ? code[index] & 0xff : -1;
        }

        void stopAt(Location location, ThreadReference thread) {
            BreakpointRequest stop = requests.createBreakpointRequest(location);
            if (thread != null) stop.addThreadFilter(thread);
            stop.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            stop.enable();
        }

        void fixturePrepared(ReferenceType type) throws Unobserved {
            fixture = type;
            ready = only(type, "ready", "(Ljava/lang/String;)V");
            creator = only(type, "creator", "(Ljava/lang/String;)V");
            seen = only(type, "seen", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Object;Ljava/lang/Throwable;)V");
            counted = only(type, "counted", "(I)V");
            for (Method hook : new Method[] {ready, creator, seen, counted}) stopAt(hook.locationOfCodeIndex(0), null);
        }

        /**
         * The supplier's two reads, checked against their loaded bytes. Parent: getfield task at 1, invokevirtual
         * FutureTask.get at 4. Fix: invokevirtual rejectSimpleDeadlock at 1, getfield task at 5, invokevirtual
         * FutureTask.get at 8. The fix's supplier is the one that declares the field runner.
         */
        void supplierPrepared(ReferenceType type) throws Unobserved {
            get = only(type, "get", "()Ljava/lang/Object;");
            getOrThrow = only(type, "getOrThrow", "()Ljava/lang/Object;");
            fix = type.fieldByName("runner") != null;
            for (Method read : new Method[] {get, getOrThrow}) {
                byte[] code = read.bytecodes();
                boolean registered = fix ? at(code, 1) == 0xb6 && at(code, 5) == 0xb4 && at(code, 8) == 0xb6 : at(code, 1) == 0xb4 && at(code, 4) == 0xb6;
                if (!registered) throw new Unobserved("the loaded " + read.name() + " is not the registered shape of the " + (fix ? "fix" : "parent"));
            }
            taskGet = fix ? 8 : 4;
        }

        void actorStarted(ThreadReference thread) throws Unobserved {
            if (get == null) throw new Unobserved(thread.name() + " started before the supplier class was prepared");
            for (Method read : new Method[] {get, getOrThrow}) {
                stopAt(read.locationOfCodeIndex(0), thread);
                stopAt(read.locationOfCodeIndex(taskGet), thread);
            }
            ExceptionRequest throwing = requests.createExceptionRequest(null, true, true);
            throwing.addThreadFilter(thread);
            throwing.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            throwing.enable();
        }

        boolean tracked(ObjectReference exception) {
            return exception.referenceType().name().equals(VIOLATION) || exception.equals(constant("FAILURE")) || exception.equals(constant("NO_DISPLAY"));
        }

        /** Take one set of events, waiting at most this long. A stop leaves its thread standing; the rest is let go. */
        boolean pump(long millis) throws Exception {
            EventSet events = vm.eventQueue().remove(Math.max(1, millis));
            if (events == null) return false;
            boolean resume = true;
            for (Event event : events) {
                if (event instanceof ClassPrepareEvent) {
                    ReferenceType type = ((ClassPrepareEvent) event).referenceType();
                    if (type.name().equals(SUPPLIER)) supplierPrepared(type);
                    else fixturePrepared(type);
                } else if (event instanceof ThreadStartEvent) {
                    ThreadReference thread = ((ThreadStartEvent) event).thread();
                    String who = thread.name();
                    if (who.equals("A") || who.equals("B")) {
                        threads.put(who, thread);
                        actorStarted(thread);
                    }
                } else if (event instanceof BreakpointEvent) {
                    ThreadReference thread = ((BreakpointEvent) event).thread();
                    threads.put(thread.name(), thread);
                    standing.computeIfAbsent(thread.name(), who -> new ArrayDeque<>()).add(event);
                    resume = false;
                } else if (event instanceof ExceptionEvent) {
                    ExceptionEvent raised = (ExceptionEvent) event;
                    if (fixture != null && tracked(raised.exception()) && thrown.add(raised.exception().uniqueID())) {
                        standing.computeIfAbsent(raised.thread().name(), who -> new ArrayDeque<>()).add(event);
                        resume = false;
                    }
                } else if (event instanceof ThreadDeathEvent) {
                    ended.add(((ThreadDeathEvent) event).thread().name());
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    connected = false;
                }
            }
            if (resume) events.resume();
            return true;
        }

        /** A field of an object, found in the class that declares it, private or not. */
        static Value read(ObjectReference object, String name) throws Unobserved {
            for (ReferenceType type = object.referenceType(); type != null; type = type instanceof ClassType ? ((ClassType) type).superclass() : null)
                for (Field field : type.fields())
                    if (field.name().equals(name)) return object.getValue(field);
            throw new Unobserved(object.referenceType().name() + " has no field " + name);
        }

        ObjectReference constant(String name) {
            return (ObjectReference) fixture.getValue(fixture.fieldByName(name));
        }

        static String simple(String type) {
            return type.substring(Math.max(type.lastIndexOf('.'), type.lastIndexOf('$')) + 1);
        }

        static String thread(Value thread) {
            return thread == null ? "null" : ((ThreadReference) thread).name();
        }

        String value(ObjectReference object) {
            if (object == null) return "null";
            for (String name : new String[] {"V", "W", "X"})
                if (object.equals(constant(name))) return name;
            return "other";
        }

        String key(ObjectReference object) {
            for (String name : new String[] {"K", "L", "U"})
                if (object != null && object.equals(constant(name))) return name;
            return "other";
        }

        String supplier(ObjectReference supplier) throws Unobserved {
            String label = suppliers.get(supplier.uniqueID());
            if (label == null) {
                int number = suppliers.size() + 1;
                suppliers.put(supplier.uniqueID(), label = "S" + number);
                tasks.put(((ObjectReference) read(supplier, "task")).uniqueID(), "T" + number);
            }
            return label;
        }

        String taskName(ObjectReference task) {
            return tasks.getOrDefault(task.uniqueID(), "T?");
        }

        /** A task as "T1:STATE", and while it is NEW the thread FutureTask itself records as running it. */
        String task(ObjectReference task) throws Unobserved {
            int state = ((IntegerValue) read(task, "state")).value();
            return taskName(task) + ":" + STATES[state] + (state == 0 ? ",runner=" + thread(read(task, "runner")) : "");
        }

        String failure(ObjectReference exception) {
            String label = failures.get(exception.uniqueID());
            return label != null ? label : "unseen:" + simple(exception.referenceType().name());
        }

        /** The supplier whose run() is nearest on the thread's stack. */
        ObjectReference running(ThreadReference thread) throws Exception {
            for (StackFrame frame : thread.frames()) {
                Method method = frame.location().method();
                if (method.declaringType().name().equals(SUPPLIER) && method.name().equals("run")) return frame.thisObject();
            }
            throw new Unobserved("no DeferredSupplier.run on the stack of " + thread.name());
        }

        /** Where a tracked exception was first thrown: the throwing method and the supplier and Commons frames under it. */
        String origin(ThreadReference thread) throws Exception {
            StringBuilder text = new StringBuilder();
            boolean top = true;
            for (StackFrame frame : thread.frames()) {
                Method method = frame.location().method();
                String type = method.declaringType().name();
                boolean supplier = type.equals(SUPPLIER);
                if (top || supplier || type.equals(PRECONDITIONS)) text.append(top ? "" : "<").append(simple(type)).append('.').append(method.name());
                top = false;
                if (supplier && (method.name().equals("get") || method.name().equals("getOrThrow") || method.name().equals("run"))) break;
            }
            return text.toString();
        }

        String runnerOf(ObjectReference supplier) throws Unobserved {
            return thread(read(supplier, "runner"));
        }

        /** What stands at a stop, read while its thread stands there. */
        String render(String who, Event event) throws Exception {
            ThreadReference thread = threads.get(who);
            if (event instanceof ExceptionEvent) {
                ObjectReference exception = ((ExceptionEvent) event).exception();
                boolean violation = exception.referenceType().name().equals(VIOLATION);
                String label = violation ? "e" + ++violations : "E";
                failures.put(exception.uniqueID(), label);
                if (violation && message == null) {
                    Value text = read(exception, "detailMessage");
                    message = text == null ? "null" : ((StringReference) text).value().replaceAll("Thread\\[#\\d+,([^,\\]]+),\\d+,[^\\]]*\\]", "<$1>");
                }
                return "threw[" + label + "=" + simple(exception.referenceType().name()) + "@" + origin(thread) + "]";
            }
            Location location = ((BreakpointEvent) event).location();
            Method method = location.method();
            StackFrame frame = thread.frame(0);
            List<Value> arguments = frame.getArgumentValues();
            if (method.equals(ready)) return "ready";
            if (method.equals(counted)) {
                fallbacks = ((IntegerValue) arguments.get(0)).value();
                return "counted";
            }
            if (method.equals(creator)) {
                ObjectReference supplier = running(thread);
                return "creator(" + ((StringReference) arguments.get(0)).value() + ")[" + supplier(supplier)
                        + (!fields ? "" : fix ? ",runner=" + runnerOf(supplier) : ",no runner field") + "]";
            }
            if (method.equals(seen)) {
                ObjectReference failed = (ObjectReference) arguments.get(3);
                return ((StringReference) arguments.get(0)).value() + "[" + ((StringReference) arguments.get(1)).value()
                        + (failed != null ? " threw " + failure(failed) : "->" + value((ObjectReference) arguments.get(2))) + "]";
            }
            ObjectReference supplier = frame.thisObject();
            if (location.codeIndex() == 0) return method.name() + "[" + supplier(supplier) + (fix && fields ? ",runner=" + runnerOf(supplier) : "") + "]";
            supplier(supplier);
            return "task.get[" + task((ObjectReference) read(supplier, "task")) + "]";
        }

        /** The measured store's entries, read from its ConcurrentHashMap's table. */
        String map() throws Exception {
            ObjectReference table = (ObjectReference) read((ObjectReference) read(constant("store"), "storedValues"), "table");
            Map<String, String> entries = new TreeMap<>();
            if (table != null)
                for (Value bin : ((ArrayReference) table).getValues())
                    for (ObjectReference node = (ObjectReference) bin; node != null; node = (ObjectReference) read(node, "next")) {
                        if (((IntegerValue) read(node, "hash")).value() < 0) throw new Unobserved("a bin of the store's map is not a plain list");
                        ObjectReference stored = (ObjectReference) read(node, "val");
                        entries.put(key((ObjectReference) read((ObjectReference) read(node, "key"), "key")), stored.referenceType().name().endsWith("$Value")
                                ? "Value(" + value((ObjectReference) read(stored, "value")) + ")" : supplier((ObjectReference) read(stored, "delegate")));
                    }
            StringBuilder text = new StringBuilder("{");
            for (Map.Entry<String, String> entry : entries.entrySet()) text.append(text.length() == 1 ? "" : ",").append(entry.getKey()).append(':').append(entry.getValue());
            return text.append('}').toString();
        }

        /**
         * The actor's wait, or null when it is not waiting on an unfinished task now: its thread is WAITING, a
         * frame of FutureTask.awaitDone is on its stack, that task is the thread's park blocker and is still NEW.
         */
        String sample(String who) throws Exception {
            ThreadReference thread = threads.get(who);
            thread.suspend();
            try {
                if (thread.status() != ThreadReference.THREAD_STATUS_WAIT) return null;
                ObjectReference awaited = null;
                List<String> inside = new ArrayList<>();
                for (StackFrame frame : thread.frames()) {
                    Method method = frame.location().method();
                    if (!method.declaringType().name().equals("java.util.concurrent.FutureTask")) continue;
                    if (method.name().equals("awaitDone") && awaited == null) awaited = frame.thisObject();
                    if (method.name().equals("run")) inside.add(taskName(frame.thisObject()));
                }
                if (awaited == null || !awaited.equals(read(thread, "parkBlocker")) || ((IntegerValue) read(awaited, "state")).value() != 0) return null;
                List<String> waiters = new ArrayList<>();
                for (ObjectReference node = (ObjectReference) read(awaited, "waiters"); node != null; node = (ObjectReference) read(node, "next"))
                    waiters.add(thread(read(node, "thread")));
                parked.put(who, new String[] {taskName(awaited), thread(read(awaited, "runner"))});
                return "parked[on=" + task(awaited) + ",waiters=" + String.join("+", waiters) + ",inside=" + (inside.isEmpty() ? "none" : String.join("+", inside))
                        + ",map=" + map() + "]";
            } finally {
                thread.resume();
            }
        }

        /** What an actor does next: a stop, the end of its thread, or a wait on an unfinished task. */
        String next(String who) throws Exception {
            if (held.remove(who)) threads.get(who).resume();
            long sampleAt = System.nanoTime() + SAMPLE_NANOS;
            for (;;) {
                Deque<Event> mine = standing.computeIfAbsent(who, name -> new ArrayDeque<>());
                if (!mine.isEmpty()) {
                    String note = render(who, mine.remove());
                    held.add(who);
                    parked.remove(who);
                    return note;
                }
                if (ended.contains(who)) {
                    parked.remove(who);
                    return "end";
                }
                if (!connected) throw new Unobserved("the second JVM ended early");
                if (System.nanoTime() > deadline) throw new Unobserved("the history did not finish in time");
                if (pump(15) || System.nanoTime() < sampleAt || !threads.containsKey(who)) continue;
                String note;
                try {
                    note = sample(who);
                } catch (IllegalThreadStateException | IncompatibleThreadStateException | ObjectCollectedException ending) {
                    note = null;  // the thread is ending: its end is the next event
                }
                if (note != null) return note;
                sampleAt = System.nanoTime() + SAMPLE_NANOS;
            }
        }

        String step(String who) throws Exception {
            String note = next(who);
            if (!note.equals("ready") && !note.equals("counted")) line.add(who + ":" + note);
            return note;
        }

        /** Let an actor go on until its thread ends or it is seen waiting. */
        void follow(String who, String scripted) throws Exception {
            for (;;) {
                String note = step(who);
                boolean waiting = note.startsWith("parked[");
                if (!waiting && !note.equals("end")) continue;
                if (waiting != scripted.equals("parked")) throw new Unobserved(who + " reached " + note + " where " + scripted + " was scripted");
                return;
            }
        }

        /** Let an actor go on to its next stop of this kind, and leave it standing there. */
        void until(String who, String kind) throws Exception {
            for (;;) {
                String note = step(who);
                if (note.startsWith(kind)) return;
                if (note.equals("end") || note.startsWith("parked[")) throw new Unobserved(who + " reached " + note + " before " + kind);
            }
        }

        void play(String history) throws Exception {
            boolean two = history.startsWith("second-waiter") || history.equals("two-creators");
            fields = !history.equals("two-creators");
            for (String who : two ? new String[] {"A", "B"} : new String[] {"A"})
                if (!next(who).equals("ready")) throw new Unobserved(who + " did not first stop where it starts");
            switch (history) {
                case "second-waiter-creator-first":   // A stands in its creator while B asks; then A returns before B goes on
                    until("A", "creator(");
                    follow("B", "parked");
                    follow("A", "end");
                    follow("B", "end");
                    break;
                case "second-waiter-waiter-first":    // the same, but B returns while A stands before reading its own result
                    until("A", "creator(");
                    follow("B", "parked");
                    until("A", "getOrThrow[");
                    follow("B", "end");
                    follow("A", "end");
                    break;
                case "two-creators":                  // each stands in its creator before either asks for the other's key
                    until("A", "creator(");
                    until("B", "creator(");
                    follow("A", "parked");
                    follow("B", "parked");
                    break;
                default:
                    for (String note = step("A"); !note.equals("end") && !note.startsWith("parked["); ) note = step("A");
            }
            if (parked.isEmpty()) {
                for (String note = step("main"); !note.equals("counted"); note = step("main"))
                    if (note.equals("end") || note.startsWith("parked[")) throw new Unobserved("the second JVM's main thread reached " + note);
                outcome = "completed";
            } else {
                fallbacks = ((IntegerValue) read(constant("FALLBACKS"), "value")).value();
                String[] names = parked.keySet().toArray(new String[0]);
                if (names.length == 1 && parked.get(names[0])[1].equals(names[0])) outcome = "self-wait";
                else if (names.length == 2 && parked.get(names[0])[1].equals(names[1]) && parked.get(names[1])[1].equals(names[0])) outcome = "wait-cycle";
                else throw new Unobserved("a wait that is neither a self-wait nor a cycle of two");
            }
        }

        String result() {
            return String.join(";", line) + "|outcome=" + outcome + "|fallback=" + fallbacks + (message == null ? "" : "|message(e1)=" + message);
        }

        /** After a completed history: let the second JVM print and end. */
        void untilGone() throws Exception {
            requests.deleteAllBreakpoints();
            for (ExceptionRequest throwing : new ArrayList<>(requests.exceptionRequests())) requests.deleteEventRequest(throwing);
            try {
                for (String who : held) threads.get(who).resume();
                held.clear();
                while (connected && System.nanoTime() < deadline) pump(50);
            } catch (VMDisconnectedException gone) {
                connected = false;
            }
        }
    }

    /** Run one history in a second JVM under this one's script and give its line, or why it was not seen. */
    static String scheduled(String history) throws Exception {
        String java = System.getProperty("java.home") + "/bin/java";
        Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx128m", "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:0",
                "-cp", System.getProperty("java.class.path"), PendingValueRequests.class.getName(), history).redirectErrorStream(true).start();
        BlockingQueue<String> lines = new LinkedBlockingQueue<>();
        Thread reader = new Thread(() -> {
            try (BufferedReader in = new BufferedReader(new InputStreamReader(child.getInputStream(), StandardCharsets.UTF_8))) {
                for (String text = in.readLine(); text != null; text = in.readLine()) lines.add(text);
            } catch (Exception closed) {
                lines.add("READER " + closed);
            }
            lines.add("EOF");
        }, "second-jvm-output");
        reader.setDaemon(true);
        reader.start();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(LIMIT_SECONDS);
        List<String> output = new ArrayList<>();
        try {
            String port = null;
            while (port == null) {
                String text = lines.poll(Math.max(1, deadline - System.nanoTime()), TimeUnit.NANOSECONDS);
                if (text == null || text.equals("EOF")) return "unobserved(the second JVM gave no debugger address: " + output + ")";
                output.add(text);
                String marker = "Listening for transport dt_socket at address: ";
                if (text.startsWith(marker)) port = text.substring(marker.length()).trim();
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
            Session session = new Session(vm, deadline);
            try {
                session.start();
                session.play(history);
                if (session.outcome.equals("completed")) session.untilGone();
            } catch (Unobserved why) {
                return "unobserved(" + why.getMessage() + "; seen: " + String.join(";", session.line) + ")";
            } catch (VMDisconnectedException gone) {
                return "unobserved(the second JVM went away; seen: " + String.join(";", session.line) + ")";
            }
            String origin = null, result = null;
            long wait = session.outcome.equals("completed") ? 5000 : 200;
            for (String text = lines.poll(wait, TimeUnit.MILLISECONDS); text != null && !text.equals("EOF"); text = lines.poll(wait, TimeUnit.MILLISECONDS)) {
                output.add(text);
                if (text.startsWith("ORIGIN ")) origin = text.substring(7);
                if (text.startsWith("RESULT ")) result = text.substring(7);
            }
            String mine = Class.forName(SUPPLIER).getProtectionDomain().getCodeSource().getLocation().toString();
            if (!mine.equals(origin) || session.outcome.equals("completed") != "completed".equals(result))
                return "unobserved(second JVM: result=" + result + " sameArchive=" + mine.equals(origin) + " output=" + output + ")";
            return session.result();
        } finally {
            child.destroyForcibly();
        }
    }
}
