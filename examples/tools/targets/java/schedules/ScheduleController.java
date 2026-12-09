import com.sun.jdi.AbsentInformationException;
import com.sun.jdi.ArrayType;
import com.sun.jdi.Bootstrap;
import com.sun.jdi.ClassType;
import com.sun.jdi.Field;
import com.sun.jdi.IncompatibleThreadStateException;
import com.sun.jdi.Location;
import com.sun.jdi.Method;
import com.sun.jdi.ObjectReference;
import com.sun.jdi.ReferenceType;
import com.sun.jdi.StackFrame;
import com.sun.jdi.StringReference;
import com.sun.jdi.ThreadReference;
import com.sun.jdi.VMDisconnectedException;
import com.sun.jdi.Value;
import com.sun.jdi.VirtualMachine;
import com.sun.jdi.connect.Connector;
import com.sun.jdi.connect.LaunchingConnector;
import com.sun.jdi.event.BreakpointEvent;
import com.sun.jdi.event.ClassPrepareEvent;
import com.sun.jdi.event.Event;
import com.sun.jdi.event.EventSet;
import com.sun.jdi.event.MonitorContendedEnterEvent;
import com.sun.jdi.event.StepEvent;
import com.sun.jdi.event.ThreadDeathEvent;
import com.sun.jdi.event.VMDeathEvent;
import com.sun.jdi.event.VMDisconnectEvent;
import com.sun.jdi.event.WatchpointEvent;
import com.sun.jdi.event.ModificationWatchpointEvent;
import com.sun.jdi.request.ClassPrepareRequest;
import com.sun.jdi.request.EventRequest;
import com.sun.jdi.request.EventRequestManager;
import com.sun.jdi.request.MonitorContendedEnterRequest;
import com.sun.jdi.request.StepRequest;
import com.sun.jdi.request.ThreadDeathRequest;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * One controlled run of a scenario's actors on the original classes, in a JVM launched here under the debugger
 * interface. No class is rewritten: the actors' threads are single-stepped, one instruction at a time and one actor
 * at a time, and the order is the schedule this run was given, then the first enabled actor.
 *
 * Every instruction that can touch what another thread sees is the head of a transition of its own: a field or
 * array access, a monitor instruction, every call, every return and every throw. The instructions after it, up to
 * the next such instruction, are local to the thread and are logged with the transition (`tail`), so that a reader
 * can check that none of them is one of those. What the head touched is its footprint: the object and field of a
 * field access (from a watchpoint set when the instruction is reached), the monitor entered or left (from the
 * thread's owned monitors), and for a call that ran no Java frame the registered effect of that native method. A
 * native method with no registered effect ends the run as a refusal, before any verdict.
 *
 * Class loading, class initialization, call-site linkage and the construction of an exception the JVM throws itself
 * are run whole, without a point at which another actor could be scheduled, and listed in the run's record.
 */
public final class ScheduleController {
    private static final int EVENT_TIMEOUT_MS = Integer.getInteger("schedules.eventTimeoutMs", 30000);

    /** A run that stops before a verdict: the first operation outside what the controller covers. */
    private static final class Refusal extends RuntimeException {
        final String kind;
        final String at;

        Refusal(String kind, String at, String why) {
            super(why);
            this.kind = kind;
            this.at = at;
        }
    }

    private enum State { RUNNABLE, BLOCKED, DONE }

    private static final class Ref {
        final String owner;
        final String name;
        final String descriptor;

        Ref(String owner, String name, String descriptor) {
            this.owner = owner;
            this.name = name;
            this.descriptor = descriptor;
        }

        @Override
        public String toString() {
            return owner.replace('/', '.') + "." + name + descriptor;
        }
    }

    private static final class Transition {
        int actor;
        String at;
        int op;
        final List<String> footprint = new ArrayList<>();
        final StringBuilder tail = new StringBuilder();
        String call;
        String note;
        int[] enabled;
    }

    private static final class Actor {
        int index;
        ThreadReference thread;
        StepRequest step;
        int base;
        int depth;
        State state = State.RUNNABLE;
        Location at;
        boolean permit;
        ObjectReference blockedOn;
        Transition inFlight;
        final Set<ObjectReference> owned = new HashSet<>();
        final StringBuilder prelude = new StringBuilder();
        long steps;
        // what the head of the next transition is, decided before it runs
        Ref pendingRef;
        boolean pendingPark;
        ObjectReference expected;
        ObjectReference target;
        ObjectReference source;
        final Map<Integer, Frame> frames = new HashMap<>();
    }

    /** One instruction a frame executed: how many operand entries it took and left, and what it is known to have left. */
    private static final class Done {
        int at;
        int op;
        int length;
        int pops;
        int pushes;
        int slot = -1;
        boolean poison;
        Ref ref;
        ObjectReference value;
    }

    /** What one frame executed since it was entered, or since the last point from which it is known. */
    private static final class Frame {
        final List<Done> done = new ArrayList<>();
        boolean partial;
    }

    private final VirtualMachine vm;
    private final EventRequestManager requests;
    private final Actor[] actors;
    private final String scenario;
    private final int[] schedule;
    private final long maxTransitions;
    private final boolean timedWaitsNeverExpire;
    private final Set<Integer> blind;
    private final Map<Method, byte[]> code = new HashMap<>();
    private final Map<ReferenceType, Object[]> pools = new HashMap<>();
    private final Map<Method, Boolean> synchronizedMethods = new HashMap<>();
    private final Set<Field> watchedReads = new HashSet<>();
    private final Set<Field> watchedWrites = new HashSet<>();
    private final List<EventRequest> watches = new ArrayList<>();
    private final List<Transition> trace = new ArrayList<>();
    private final List<Integer> choices = new ArrayList<>();
    private final List<String> bundles = new ArrayList<>();
    private ThreadReference observer;
    private Location reportAt;
    private int timeReads;
    private Actor stepping;
    private long identityChecks;
    private long identitiesKnown;
    private Done executing;

    private ScheduleController(VirtualMachine vm, String scenario, int count, int[] schedule, long maxTransitions,
                               boolean timedWaitsNeverExpire, Set<Integer> blind) {
        this.vm = vm;
        this.requests = vm.eventRequestManager();
        this.scenario = scenario;
        this.actors = new Actor[count];
        for (int i = 0; i < count; i++) {
            actors[i] = new Actor();
            actors[i].index = i;
        }
        this.schedule = schedule;
        this.maxTransitions = maxTransitions;
        this.timedWaitsNeverExpire = timedWaitsNeverExpire;
        this.blind = blind;
    }

    // ---------------------------------------------------------------- instructions

    private static boolean arrayLoad(int op) {
        return op >= 0x2e && op <= 0x35;
    }

    private static boolean arrayStore(int op) {
        return op >= 0x4f && op <= 0x56;
    }

    private static boolean fieldOp(int op) {
        return op >= 0xb2 && op <= 0xb5;
    }

    private static boolean invoke(int op) {
        return op >= 0xb6 && op <= 0xba;
    }

    private static boolean returns(int op) {
        return op >= 0xac && op <= 0xb1;
    }

    private boolean head(int op) {
        if (blind.contains(op)) {
            return false;
        }
        return arrayLoad(op) || arrayStore(op) || fieldOp(op) || invoke(op) || returns(op) || op == 0xbf || op == 0xc2 || op == 0xc3;
    }

    private byte[] codeOf(Method method) {
        return code.computeIfAbsent(method, Method::bytecodes);
    }

    private int opcode(Location location) {
        byte[] bytes = codeOf(location.method());
        long index = location.codeIndex();
        if (index < 0 || index >= bytes.length) {
            throw new Refusal("operation", where(location), "a location with no bytecode (a native frame)");
        }
        return bytes[(int) index] & 0xff;
    }

    /** A class name as every run gives it: a hidden class carries an address in its name, which differs from run to run. */
    private static String stable(String name) {
        return name.replaceAll("/0x[0-9a-f]+", "/hidden");
    }

    private static String where(Location location) {
        Method method = location.method();
        return stable(location.declaringType().name()) + "." + method.name() + stable(method.signature()) + ":" + location.codeIndex();
    }

    /** The constant pool of a class as the bytecode's indexes name it. Each entry is {tag, a, b} or a string. */
    private Object[] pool(ReferenceType type) {
        return pools.computeIfAbsent(type, t -> {
            byte[] raw = t.constantPool();
            Object[] entries = new Object[t.constantPoolCount()];
            int at = 0;
            for (int i = 1; i < entries.length; i++) {
                int tag = raw[at++] & 0xff;
                switch (tag) {
                    case 1: {
                        int length = ((raw[at] & 0xff) << 8) | (raw[at + 1] & 0xff);
                        entries[i] = new String(raw, at + 2, length, StandardCharsets.UTF_8);
                        at += 2 + length;
                        break;
                    }
                    case 3: case 4:
                        at += 4;
                        break;
                    case 5: case 6:
                        at += 8;
                        i++;
                        break;
                    case 7: case 8: case 16: case 19: case 20:
                        entries[i] = new int[] {tag, ((raw[at] & 0xff) << 8) | (raw[at + 1] & 0xff), 0};
                        at += 2;
                        break;
                    case 9: case 10: case 11: case 12: case 17: case 18:
                        entries[i] = new int[] {tag, ((raw[at] & 0xff) << 8) | (raw[at + 1] & 0xff),
                                ((raw[at + 2] & 0xff) << 8) | (raw[at + 3] & 0xff)};
                        at += 4;
                        break;
                    case 15:
                        at += 3;
                        break;
                    default:
                        throw new Refusal("harness", t.name(), "constant pool tag " + tag);
                }
            }
            return entries;
        });
    }

    /** The member a field or call instruction names. */
    private Ref member(Location location) {
        byte[] bytes = codeOf(location.method());
        int at = (int) location.codeIndex();
        int index = ((bytes[at + 1] & 0xff) << 8) | (bytes[at + 2] & 0xff);
        Object[] entries = pool(location.declaringType());
        int[] ref = (int[]) entries[index];
        int[] pair = (int[]) entries[ref[2]];
        String name = (String) entries[pair[1]];
        String descriptor = (String) entries[pair[2]];
        if (ref[0] == 18) {
            return new Ref("invokedynamic", name, descriptor);
        }
        String owner = (String) entries[((int[]) entries[ref[1]])[1]];
        return new Ref(owner, name, descriptor);
    }

    /** The loaded class a symbolic name means where `from` uses it, or null when that cannot be told apart. */
    private ReferenceType named(String internal, ReferenceType from) {
        List<ReferenceType> found = vm.classesByName(internal.replace('/', '.'));
        if (found.size() == 1) {
            return found.get(0);
        }
        for (ReferenceType type : found) {
            if (java.util.Objects.equals(type.classLoader(), from.classLoader())) {
                return type;
            }
        }
        return null;
    }

    // ---------------------------------------------------------------- which object an operand is

    private static int parameters(String descriptor) {
        int count = 0;
        for (int i = 1; descriptor.charAt(i) != ')'; i++) {
            while (descriptor.charAt(i) == '[') {
                i++;
            }
            if (descriptor.charAt(i) == 'L') {
                i = descriptor.indexOf(';', i);
            }
            count++;
        }
        return count;
    }

    /** The length of an instruction with a fixed length, 0 for the two switches and `wide`. */
    private static int length(int op) {
        if (op == 0x10 || op == 0x12 || (op >= 0x15 && op <= 0x19) || (op >= 0x36 && op <= 0x3a) || op == 0xbc || op == 0xa9) {
            return 2;
        }
        if (op == 0x11 || op == 0x13 || op == 0x14 || op == 0x84 || (op >= 0x99 && op <= 0xa8) || (op >= 0xb2 && op <= 0xb8)
                || op == 0xbb || op == 0xbd || op == 0xc0 || op == 0xc1 || op == 0xc6 || op == 0xc7) {
            return 3;
        }
        if (op == 0xc5) {
            return 4;
        }
        if (op == 0xb9 || op == 0xba || op == 0xc8 || op == 0xc9) {
            return 5;
        }
        return op == 0xaa || op == 0xab || op == 0xc4 ? 0 : 1;
    }

    private static boolean jumps(int op) {
        return (op >= 0x99 && op <= 0xab) || op == 0xc6 || op == 0xc7 || op == 0xc8 || op == 0xc9 || op == 0xbf || returns(op);
    }

    /** One executed instruction as operand entries taken and left (a long is one entry). */
    private Done done(Location at, int op, Ref ref) {
        Done d = new Done();
        d.at = (int) at.codeIndex();
        d.op = op;
        d.length = length(op);
        d.ref = ref;
        byte[] bytes = codeOf(at.method());
        if (op <= 0x14 || (op >= 0x15 && op <= 0x2d) || op == 0xbb || op == 0xb2) {
            d.pushes = op == 0 ? 0 : 1;
            if (op >= 0x15 && op <= 0x19) {
                d.slot = bytes[d.at + 1] & 0xff;
            } else if (op >= 0x1a && op <= 0x2d) {
                d.slot = (op - 0x1a) % 4;
            }
        } else if (arrayLoad(op) || (op >= 0x60 && op <= 0x73) || (op >= 0x78 && op <= 0x83) || (op >= 0x94 && op <= 0x98)) {
            d.pops = 2;
            d.pushes = 1;
        } else if ((op >= 0x36 && op <= 0x4e) || op == 0x57 || (op >= 0x99 && op <= 0x9e) || op == 0xaa || op == 0xab
                || (op >= 0xac && op <= 0xb0) || op == 0xb3 || op == 0xbf || op == 0xc2 || op == 0xc3 || op == 0xc6 || op == 0xc7) {
            d.pops = 1;
            if (op >= 0x36 && op <= 0x3a) {
                d.slot = bytes[d.at + 1] & 0xff;
            } else if (op >= 0x3b && op <= 0x4e) {
                d.slot = (op - 0x3b) % 4;
            }
        } else if (arrayStore(op)) {
            d.pops = 3;
        } else if (op == 0x59) {
            d.pops = 1;
            d.pushes = 2;
        } else if ((op >= 0x74 && op <= 0x77) || (op >= 0x85 && op <= 0x93) || op == 0xb4 || op == 0xbc || op == 0xbd || op == 0xbe
                || op == 0xc0 || op == 0xc1) {
            d.pops = 1;
            d.pushes = 1;
        } else if (op >= 0x9f && op <= 0xa6 || op == 0xb5) {
            d.pops = 2;
        } else if (invoke(op)) {
            d.pops = parameters(ref.descriptor) + (op == 0xb8 || op == 0xba ? 0 : 1);
            d.pushes = ref.descriptor.endsWith(")V") ? 0 : 1;
        } else if (op == 0xc5) {
            d.pops = bytes[d.at + 3] & 0xff;
            d.pushes = 1;
        } else if (op == 0x84 || op == 0xa7 || op == 0xc8 || op == 0xb1) {
            d.pops = 0;
        } else {
            d.poison = true;        // pop2, the dup forms that reorder, swap, jsr, ret, wide: what lies below is not told from counts
        }
        return d;
    }

    private Frame frame(Actor actor) {
        return actor.frames.computeIfAbsent(actor.depth, depth -> {
            Frame unknown = new Frame();
            unknown.partial = true;
            return unknown;
        });
    }

    private static int slotOfParameter(Method method, int slot) {
        int at = method.isStatic() ? 0 : 1;
        List<String> types = method.argumentTypeNames();
        for (int i = 0; i < types.size(); i++) {
            if (at == slot) {
                return i;
            }
            at += types.get(i).equals("long") || types.get(i).equals("double") ? 2 : 1;
        }
        return -1;
    }

    /**
     * The object that the operand `below` entries under the top is, when the instructions this frame executed tell
     * it: a parameter or the receiver that no store has replaced, the value a field read was reported to read, the
     * argument a cast or a null check hands back, or the current thread. Null when they do not tell.
     */
    private ObjectReference operand(Actor actor, int below) {
        Frame frame = frame(actor);
        try {
            return origin(actor, frame, frame.done.size() - 1, below, 0);
        } catch (IncompatibleThreadStateException wrong) {
            throw new Refusal("harness", where(actor.at), "an operand of a running thread");
        }
    }

    private ObjectReference origin(Actor actor, Frame frame, int from, int below, int depth) throws IncompatibleThreadStateException {
        if (depth > 8) {
            return null;
        }
        for (int i = from; i >= 0; i--) {
            Done d = frame.done.get(i);
            if (d.op == 0x5c && i + 1 < frame.done.size()) {
                // dup2 copies one long or double when the next instruction stores one: `b = this.count` as an argument
                int after = frame.done.get(i + 1).op;
                if (after == 0x37 || after == 0x39 || (after >= 0x3f && after <= 0x42) || (after >= 0x47 && after <= 0x4a)) {
                    if (below >= 2) {
                        below -= 1;
                        continue;
                    }
                    return null;        // the copied value is a number, no object
                }
            }
            if (d.poison) {
                return null;
            }
            if (below >= d.pushes) {
                below = below - d.pushes + d.pops;
                continue;
            }
            if (d.op == 0x59 || d.op == 0xc0) {
                return origin(actor, frame, i - 1, 0, depth + 1);       // a copy of the entry below, or the same reference cast
            }
            if (d.op == 0xb4 || d.op == 0xb2) {
                return d.value;
            }
            if (d.op == 0x19 || (d.op >= 0x2a && d.op <= 0x2d)) {
                for (int j = i - 1; j >= 0; j--) {
                    Done stored = frame.done.get(j);
                    if (stored.poison) {
                        return null;
                    }
                    if (stored.slot == d.slot && ((stored.op >= 0x36 && stored.op <= 0x3a) || (stored.op >= 0x3b && stored.op <= 0x4e))) {
                        return origin(actor, frame, j - 1, 0, depth + 1);
                    }
                }
                if (frame.partial) {
                    return null;
                }
                Method method = actor.at.method();
                StackFrame top = actor.thread.frame(0);
                if (d.slot == 0 && !method.isStatic()) {
                    return top.thisObject();
                }
                int parameter = slotOfParameter(method, d.slot);
                Value value = parameter < 0 ? null : top.getArgumentValues().get(parameter);
                return value instanceof ObjectReference ? (ObjectReference) value : null;
            }
            if (invoke(d.op) && d.ref != null) {
                String call = d.ref.owner + "." + d.ref.name + d.ref.descriptor;
                if (call.equals("java/lang/Class.cast(Ljava/lang/Object;)Ljava/lang/Object;")
                        || call.equals("java/util/Objects.requireNonNull(Ljava/lang/Object;)Ljava/lang/Object;")) {
                    return origin(actor, frame, i - 1, 0, depth + 1);
                }
                if (call.equals("java/lang/Thread.currentThread()Ljava/lang/Thread;")) {
                    return actor.thread;
                }
            }
            return null;
        }
        return null;
    }

    // ---------------------------------------------------------------- events

    private EventSet next(String doing) {
        try {
            EventSet set = vm.eventQueue().remove(EVENT_TIMEOUT_MS);
            if (set == null) {
                throw new Refusal("wait", doing, "no event within " + EVENT_TIMEOUT_MS + " ms: the thread is blocked or running where the debugger sees nothing");
            }
            return set;
        } catch (InterruptedException interrupted) {
            throw new Refusal("harness", doing, "interrupted");
        }
    }

    private Actor actorOf(ThreadReference thread) {
        for (Actor actor : actors) {
            if (thread.equals(actor.thread)) {
                return actor;
            }
        }
        return null;
    }

    private static String identity(ObjectReference object) {
        return Long.toString(object.uniqueID());
    }

    private void watched(WatchpointEvent event, Transition into) {
        Field field = event.field();
        String name = stable(field.declaringType().name()) + "." + field.name();
        String mode = event instanceof ModificationWatchpointEvent ? "w" : "r";
        ObjectReference object = event.object();
        if (into != null && executing != null && fieldOp(executing.op)) {
            if (mode.equals("r") && event.valueCurrent() instanceof ObjectReference) {
                executing.value = (ObjectReference) event.valueCurrent();
            }
            if (object != null && (executing.op == 0xb4 || executing.op == 0xb5)) {
                // the object the instructions said this access would use, against the one the JVM reports
                identityChecks++;
                ObjectReference said = stepping.expected;
                if (said != null) {
                    identitiesKnown++;
                    if (!said.equals(object)) {
                        throw new Refusal("harness", into.at, "the operand read from the frame's instructions is not the object the JVM accessed");
                    }
                }
            }
        }
        if (into != null) {
            into.footprint.add(object == null ? "[\"s\"," + quote(name) + ",\"" + mode + "\"]"
                    : "[\"f\"," + identity(object) + "," + quote(name) + ",\"" + mode + "\"]");
        }
    }

    /**
     * Resume the actor's thread and return the location of its next step event. A field access reported on the way
     * goes into the transition. Returns null when the thread blocked entering a monitor an actor holds.
     */
    private Location resumed(Actor actor, Transition into) {
        actor.thread.resume();
        while (true) {
            EventSet set = next(into == null ? "actor " + actor.index : into.at);
            Location reached = null;
            boolean blocked = false;
            for (Event event : set) {
                if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    throw new Refusal("harness", "the explored JVM", "it ended during the run");
                }
                if (event instanceof WatchpointEvent) {
                    WatchpointEvent seen = (WatchpointEvent) event;
                    watched(seen, seen.thread().equals(actor.thread) ? into : null);
                    seen.thread().resume();
                } else if (event instanceof StepEvent && ((StepEvent) event).thread().equals(actor.thread)) {
                    reached = ((StepEvent) event).location();
                } else if (event instanceof MonitorContendedEnterEvent) {
                    MonitorContendedEnterEvent contended = (MonitorContendedEnterEvent) event;
                    Actor owner = holder(contended.monitor(), actor);
                    if (!contended.thread().equals(actor.thread) || owner == null) {
                        contended.thread().resume();        // a lock of the JVM's own threads: it is released without us
                    } else {
                        actor.blockedOn = contended.monitor();
                        blocked = true;
                    }
                } else if (event instanceof ThreadDeathEvent) {
                    // an actor that had finished its call
                } else if (event instanceof BreakpointEvent || event instanceof StepEvent) {
                    throw new Refusal("harness", "event", "an unexpected stop of " + ((com.sun.jdi.event.LocatableEvent) event).thread().name());
                }
            }
            if (blocked) {
                return null;
            }
            if (reached != null) {
                actor.steps++;
                return reached;
            }
        }
    }

    private Actor holder(ObjectReference monitor, Actor asking) {
        for (Actor other : actors) {
            if (other != asking && other.owned.contains(monitor)) {
                return other;
            }
        }
        return null;
    }

    // ---------------------------------------------------------------- one instruction

    private boolean isSynchronized(Method method) {
        return synchronizedMethods.computeIfAbsent(method, Method::isSynchronized);
    }

    private void monitors(Actor actor, Transition into) {
        int had = into.footprint.size();
        monitorsChanged(actor, into);
        if (into.footprint.size() == had && (into.op == 0xc2 || into.op == 0xc3)
                && into.footprint.stream().noneMatch(f -> f.startsWith("[\"m\""))) {
            into.footprint.add("[\"m\",-1,\"re\"]");        // a monitor the actor holds already: nothing another actor can see
        }
    }

    private void monitorsChanged(Actor actor, Transition into) {
        List<ObjectReference> now;
        try {
            now = actor.thread.ownedMonitors();
        } catch (IncompatibleThreadStateException wrong) {
            throw new Refusal("harness", into.at, "owned monitors of a running thread");
        }
        Set<ObjectReference> current = new HashSet<>(now);
        for (ObjectReference monitor : current) {
            if (!actor.owned.contains(monitor)) {
                into.footprint.add("[\"m\"," + identity(monitor) + ",\"acq\"]");
            }
        }
        for (ObjectReference monitor : actor.owned) {
            if (!current.contains(monitor)) {
                into.footprint.add("[\"m\"," + identity(monitor) + ",\"rel\"]");
            }
        }
        actor.owned.clear();
        actor.owned.addAll(current);
    }

    private static boolean polymorphic(Ref ref) {
        return ref.owner.equals("invokedynamic") || ref.owner.equals("java/lang/invoke/MethodHandle") || ref.owner.equals("java/lang/invoke/VarHandle");
    }

    private boolean upcallRoot(Method method) {
        String type = method.declaringType().name();
        String name = method.name();
        if (name.equals("<clinit>") || type.equals("java.lang.invoke.MethodHandleNatives")) {
            return true;
        }
        ReferenceType declaring = method.declaringType();
        if (declaring instanceof ClassType) {
            for (ClassType up = (ClassType) declaring; up != null; up = up.superclass()) {
                if (up.name().equals("java.lang.ClassLoader") && (name.equals("loadClass") || name.equals("checkPackageAccess") || name.equals("findNative"))) {
                    return true;
                }
                if (up.name().equals("java.lang.Throwable") && name.equals("<init>")) {
                    return true;
                }
            }
        }
        return false;
    }

    /** Run what the JVM called by itself (loading, initialization, linkage, its own exception) whole. */
    private Location bundle(Actor actor, Transition into, Location root) {
        bundles.add("[" + actor.index + "," + quote(where(root)) + "," + quote(into == null ? "prelude" : into.at) + "]");
        requests.deleteEventRequest(actor.step);
        StepRequest out = requests.createStepRequest(actor.thread, StepRequest.STEP_MIN, StepRequest.STEP_OUT);
        out.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        out.enable();
        Location back = resumed(actor, into);
        requests.deleteEventRequest(out);
        actor.step = requests.createStepRequest(actor.thread, StepRequest.STEP_MIN, StepRequest.STEP_INTO);
        actor.step.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        actor.step.enable();
        if (back == null) {
            throw new Refusal("lock", where(root), "what the JVM called by itself waits for a monitor an actor holds");
        }
        return back;
    }

    private int frames(Actor actor) {
        try {
            return actor.thread.frameCount();
        } catch (IncompatibleThreadStateException wrong) {
            throw new Refusal("harness", "actor " + actor.index, "frame count of a running thread");
        }
    }

    /**
     * Execute the instruction the actor stands at and settle where it stands next. `op` and `ref` describe the
     * instruction, `into` the transition it belongs to (null in the prelude, which has local instructions only).
     */
    private void execute(Actor actor, int op, Ref ref, Transition into) {
        Location from = actor.at;
        Method method = from.method();
        int before = actor.depth;
        boolean leavesSynchronized = returns(op) && isSynchronized(method);
        Frame frame = frame(actor);
        if (frame.done.size() >= 4000) {
            frame.done.clear();
            frame.partial = true;
        }
        Done d = done(from, op, ref);
        frame.done.add(d);
        executing = d;
        Location reached = resumed(actor, into);
        executing = null;
        if (reached == null) {
            actor.state = State.BLOCKED;
            if (into != null) {
                into.footprint.add("[\"m\"," + identity(actor.blockedOn) + ",\"try\"]");
                into.note = "blocked";
            }
            return;
        }
        settle(actor, op, ref, into, from, method, before, leavesSynchronized, reached);
    }

    private void settle(Actor actor, int op, Ref ref, Transition into, Location from, Method method, int before,
                        boolean leavesSynchronized, Location reached) {
        while (true) {
            int depth = reached.method().equals(method) && !invoke(op) && !returns(op) && op != 0xbf ? before : frames(actor);
            if (depth < actor.base) {
                actor.state = State.DONE;
                actor.depth = depth;
                if (into != null && (leavesSynchronized || !returns(op) || !actor.owned.isEmpty())) {
                    monitors(actor, into);
                }
                finish(actor);
                return;
            }
            if (depth > before) {
                Method entered = reached.method();
                boolean called = invoke(op) && ref != null && entered.name().equals(ref.name) && entered.signature().equals(ref.descriptor);
                if (!called && upcallRoot(entered)) {
                    reached = bundle(actor, into, reached);
                    continue;
                }
                if (!called && !(invoke(op) && ref != null && polymorphic(ref))) {
                    throw new Refusal("operation", where(from), "the JVM entered " + where(reached) + ", which this instruction does not call");
                }
                if (depth != before + 1 && !polymorphic(ref)) {
                    throw new Refusal("operation", where(from), "a call entered through a frame the debugger does not step: " + where(reached));
                }
                Frame fresh = new Frame();
                fresh.partial = reached.codeIndex() != 0 || depth != before + 1;
                actor.frames.keySet().removeIf(key -> key >= depth);
                actor.frames.put(depth, fresh);
                if (into != null) {
                    into.call = "java";
                    if (isSynchronized(entered)) {
                        monitors(actor, into);
                    }
                }
            } else if (invoke(op) && depth == before && into != null && into.call == null) {
                effect(actor, ref, into, from);
            } else if (depth < before && !returns(op) && into != null) {
                monitors(actor, into);          // an exception left frames, and with them the monitors of synchronized methods
            }
            if (into != null && (op == 0xc2 || op == 0xc3 || leavesSynchronized)) {
                monitors(actor, into);
            }
            if (depth <= before) {
                // back in a frame that was already running: is this where its last instruction leads?
                actor.frames.keySet().removeIf(key -> key > depth);
                Frame landed = actor.frames.get(depth);
                Done last = landed == null || landed.done.isEmpty() ? null : landed.done.get(landed.done.size() - 1);
                boolean next = last != null && last.length > 0 && reached.codeIndex() == last.at + last.length;
                boolean follows;
                if (depth == before) {
                    follows = op == 0xbf ? false : jumps(op) || next;      // a branch may go anywhere; anything else goes on
                } else {
                    follows = returns(op) && next;                           // a return comes back behind the call
                }
                if (landed != null && !follows) {
                    landed.done.clear();        // an exception handler: its operands start again
                    landed.partial = true;
                }
            }
            actor.depth = depth;
            actor.at = reached;
            return;
        }
    }

    private void finish(Actor actor) {
        requests.deleteEventRequest(actor.step);
        actor.step = null;
        ThreadDeathRequest death = requests.createThreadDeathRequest();
        death.addThreadFilter(actor.thread);
        death.setSuspendPolicy(EventRequest.SUSPEND_NONE);
        death.enable();
        actor.thread.resume();
        while (true) {
            EventSet set = next("the end of actor " + actor.index);
            boolean ended = false;
            for (Event event : set) {
                if (event instanceof ThreadDeathEvent && ((ThreadDeathEvent) event).thread().equals(actor.thread)) {
                    ended = true;
                } else if (event instanceof WatchpointEvent) {
                    ((WatchpointEvent) event).thread().resume();
                } else if (event instanceof MonitorContendedEnterEvent) {
                    ((MonitorContendedEnterEvent) event).thread().resume();
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    throw new Refusal("harness", "the explored JVM", "it ended during the run");
                }
            }
            if (ended) {
                requests.deleteEventRequest(death);
                return;
            }
        }
    }

    // ---------------------------------------------------------------- calls that run no Java frame

    private static final Set<String> PURE_UNSAFE = Set.of("allocateInstance", "objectFieldOffset0", "objectFieldOffset1",
            "staticFieldOffset0", "staticFieldBase0", "arrayBaseOffset0", "arrayIndexScale0", "addressSize0", "isBigEndian0",
            "unalignedAccess0", "shouldBeInitialized0", "ensureClassInitialized0", "storeFence", "loadFence", "fullFence",
            "allocateUninitializedArray0", "pageSize");
    private static final Set<String> PURE_OWNERS = Set.of("java.lang.Class", "java.lang.Math", "java.lang.StrictMath", "java.lang.Float",
            "java.lang.Double", "java.lang.StackTraceElement", "java.lang.Runtime", "java.lang.StringCoding", "java.lang.StringLatin1",
            "java.lang.StringUTF16", "jdk.internal.misc.VM", "jdk.internal.misc.CDS", "jdk.internal.reflect.Reflection",
            "jdk.internal.util.ArraysSupport",
            // the JVM's side of resolving a member name or a call site: linkage, which is the same whoever asks first
            "java.lang.invoke.MethodHandleNatives");
    private static final Map<String, Set<String>> PURE = Map.of(
            "java.lang.Object", Set.of("hashCode", "getClass", "notify", "notifyAll"),
            "java.lang.System", Set.of("identityHashCode"),
            "java.lang.Thread", Set.of("currentThread", "currentCarrierThread", "onSpinWait", "yield0", "holdsLock", "scopedValueCache",
                    "setScopedValueCache", "ensureMaterializedForStackWalk", "getNextThreadIdOffset", "setCurrentThread"),
            "java.lang.Throwable", Set.of("fillInStackTrace"),
            "java.lang.String", Set.of("intern"),
            "java.lang.reflect.Array", Set.of("newArray", "getLength", "multiNewArray"));

    /** The declared owner of a call's target where the classes loaded tell, else the name the instruction gives. */
    private String declared(Ref ref, Location from) {
        ReferenceType type = named(ref.owner, from.declaringType());
        if (type != null) {
            List<Method> found = type.methodsByName(ref.name, ref.descriptor);
            if (found.size() == 1) {
                return found.get(0).declaringType().name();
            }
        }
        return ref.owner.replace('/', '.');
    }

    private static String memoryMode(String name) {
        if (name.startsWith("compareAnd") || name.startsWith("weakCompareAnd") || name.startsWith("getAnd")) {
            return "rw";
        }
        if (name.startsWith("get")) {
            return "r";
        }
        if (name.startsWith("put") || name.startsWith("set")) {
            return "w";
        }
        return null;
    }

    /** A read or write of one object's memory through the JDK's unsafe access, with the object where it is known. */
    private static String memory(ObjectReference object, String name, String mode) {
        String what = object == null ? "" : object instanceof com.sun.jdi.ArrayReference ? "array"
                : object instanceof com.sun.jdi.ClassObjectReference ? "class:" + ((com.sun.jdi.ClassObjectReference) object).reflectedType().name() : "object";
        return "[\"u\"," + (object == null ? "-1" : identity(object)) + "," + quote(name) + ",\"" + mode + "\"," + quote(what) + "]";
    }

    /**
     * The native member that the form of a direct method handle linked to in the frame the actor stands in: its class,
     * name and descriptor. Null when the frame is no such form, when its first argument is no direct method handle, or
     * when the class has a method of that name that is not native: the call is then refused as before.
     */
    private String[] linked(Actor actor) {
        try {
            StackFrame frame = actor.thread.frame(0);
            String form = frame.location().declaringType().name();
            if (!form.equals("java.lang.invoke.DirectMethodHandle$Holder") && !form.startsWith("java.lang.invoke.LambdaForm$DMH")) {
                return null;
            }
            List<Value> arguments = frame.getArgumentValues();
            if (arguments.isEmpty() || !(arguments.get(0) instanceof ObjectReference)) {
                return null;
            }
            ObjectReference handle = (ObjectReference) arguments.get(0);
            Field held = handle.referenceType().fieldByName("member");
            Value member = held == null ? null : handle.getValue(held);
            if (!(member instanceof ObjectReference) || !((ObjectReference) member).referenceType().name().equals("java.lang.invoke.MemberName")) {
                return null;
            }
            ReferenceType memberName = ((ObjectReference) member).referenceType();
            Value owner = ((ObjectReference) member).getValue(memberName.fieldByName("clazz"));
            Value name = ((ObjectReference) member).getValue(memberName.fieldByName("name"));
            if (!(owner instanceof com.sun.jdi.ClassObjectReference) || !(name instanceof StringReference)) {
                return null;
            }
            ReferenceType type = ((com.sun.jdi.ClassObjectReference) owner).reflectedType();
            List<Method> named = type.methodsByName(((StringReference) name).value());
            if (named.isEmpty() || named.stream().anyMatch(method -> !method.isNative())) {
                return null;
            }
            return new String[] {type.name(), ((StringReference) name).value(), named.size() == 1 ? named.get(0).signature() : ""};
        } catch (IncompatibleThreadStateException wrong) {
            throw new Refusal("harness", where(actor.at), "the frame of a method handle's form");
        }
    }

    /** What a call did that entered no Java frame: a registered effect, or a refusal that names it. */
    private void effect(Actor actor, Ref ref, Transition into, Location from) {
        String owner = declared(ref, from);
        String name = ref.name;
        into.call = "native " + owner + "." + name + ref.descriptor;
        if (owner.equals("java.lang.invoke.MethodHandle") && name.startsWith("linkTo")) {
            // A method handle's linker that entered no Java frame ran a native method, and the effect is that method's own.
            // The form of a direct method handle holds the handle as its first argument, and the handle names its member.
            String[] member = linked(actor);
            if (member != null) {
                into.call = "native " + member[0] + "." + member[1] + member[2] + " linked by " + owner + "." + name;
                if (PURE_OWNERS.contains(member[0]) || PURE.getOrDefault(member[0], Set.of()).contains(member[1])) {
                    return;
                }
                throw new Refusal(member[0].startsWith("java.") || member[0].startsWith("jdk.") || member[0].startsWith("sun.") ? "jdk-summary" : "operation",
                        where(from), "the method handle's call to " + member[0] + "." + member[1] + member[2] + " ran no Java frame and has no registered effect");
            }
        }
        if (owner.equals("jdk.internal.misc.Unsafe")) {
            if (PURE_UNSAFE.contains(name)) {
                return;
            }
            if (name.equals("park")) {
                actor.permit = false;
                into.footprint.add("[\"p\"," + actor.index + ",\"park\"]");
                return;
            }
            if (name.equals("unpark")) {
                return;         // the permit and the footprint were settled before the call ran
            }
            String mode = memoryMode(name);
            if (mode != null && (name.contains("Int") || name.contains("Long") || name.contains("Reference") || name.contains("Boolean")
                    || name.contains("Byte") || name.contains("Short") || name.contains("Char") || name.contains("Float") || name.contains("Double"))) {
                into.footprint.add(memory(actor.target, name, mode));
                return;
            }
            if (name.equals("copyMemory0") || name.equals("setMemory0")) {
                into.footprint.add(memory(null, name, "rw"));
                return;
            }
        }
        if (owner.equals("java.lang.invoke.VarHandle")) {
            String mode = memoryMode(name);
            if (mode != null) {
                into.footprint.add(memory(null, "VarHandle." + name, mode));
                return;
            }
        }
        if (owner.equals("java.lang.System") && (name.equals("nanoTime") || name.equals("currentTimeMillis"))
                || owner.equals("jdk.internal.misc.VM") && name.equals("getNanoTimeAdjustment")) {
            timeReads++;   // a clock: no effect on what actors share, and counted, since a branch on it is no schedule's doing
            return;
        }
        if (PURE_OWNERS.contains(owner) || PURE.getOrDefault(owner, Set.of()).contains(name)) {
            return;
        }
        if (owner.equals("java.lang.System") && name.equals("arraycopy")) {
            into.footprint.add("[\"a\",\"*\",\"r\"," + (actor.source == null ? "-1" : identity(actor.source)) + "]");
            into.footprint.add("[\"a\",\"*\",\"w\"," + (actor.target == null ? "-1" : identity(actor.target)) + "]");
            return;
        }
        if (name.equals("clone") && ref.descriptor.equals("()Ljava/lang/Object;")) {
            // Object.clone, or an array's: it reads every field or element of its receiver
            into.footprint.add(ref.owner.startsWith("[") ? "[\"a\",\"*\",\"r\"," + (actor.target == null ? "-1" : identity(actor.target)) + "]"
                    : memory(actor.target, "clone", "r"));
            return;
        }
        if (owner.equals("java.lang.ref.Reference") && (name.equals("get") || name.equals("get0") || name.equals("refersTo0") || name.equals("clear0"))) {
            into.footprint.add("[\"F\",\"java.lang.ref.Reference.referent\",\"" + (name.equals("clear0") ? "w" : "r") + "\"]");
            return;
        }
        throw new Refusal(owner.startsWith("java.") || owner.startsWith("jdk.") || owner.startsWith("sun.") ? "jdk-summary" : "operation",
                where(from), "the call to " + owner + "." + name + ref.descriptor + " ran no Java frame and has no registered effect");
    }

    // ---------------------------------------------------------------- one transition

    private static final String[] FAMILY = {"i", "l", "f", "d", "a", "b", "c", "s"};

    /** Decide, before the head runs, what must be known before it: the field to watch, a park, an unpark, a wait. */
    private void arrive(Actor actor) {
        Location at = actor.at;
        int op = opcode(at);
        actor.pendingRef = null;
        actor.pendingPark = false;
        if (fieldOp(op) || invoke(op)) {
            actor.pendingRef = member(at);
        }
        if (invoke(op)) {
            Ref ref = actor.pendingRef;
            if (ref.owner.equals("jdk/internal/misc/Unsafe") && ref.name.equals("park")) {
                Method caller = at.method();
                boolean lockSupport = at.declaringType().name().equals("java.util.concurrent.locks.LockSupport");
                boolean untimed = lockSupport && caller.name().equals("park");
                if (!untimed && !(lockSupport && timedWaitsNeverExpire)) {
                    throw new Refusal("wait", where(at), "a timed park, or a park outside LockSupport: " + caller.name());
                }
                actor.pendingPark = true;
            }
            String owner = ref.owner;
            if ((owner.equals("java/lang/Object") && ref.name.startsWith("wait"))
                    || (owner.equals("java/lang/Thread") && (ref.name.equals("start") || ref.name.equals("start0") || ref.name.startsWith("join")
                    || ref.name.startsWith("sleep") || ref.name.equals("interrupt") || ref.name.equals("interrupt0") || ref.name.equals("stop")))) {
                throw new Refusal(ref.name.startsWith("start") ? "startup" : "wait", where(at), "the call to " + ref + " is outside what this route schedules");
            }
        }
    }

    private boolean enabled(Actor actor) {
        if (actor.state == State.DONE) {
            return false;
        }
        if (actor.state == State.BLOCKED) {
            return holder(actor.blockedOn, actor) == null;
        }
        return !(actor.pendingPark && !actor.permit);
    }

    /** Step over local instructions until the actor stands at a head, has finished, or (never here) blocks. */
    private void advance(Actor actor, Transition into) {
        while (actor.state == State.RUNNABLE) {
            int op = opcode(actor.at);
            if (head(op)) {
                arrive(actor);
                return;
            }
            (into == null ? actor.prelude : into.tail).append(String.format("%02x", op));
            execute(actor, op, null, into);
            if (actor.state == State.BLOCKED) {
                throw new Refusal("lock", where(actor.at), "a local instruction waits for a monitor");
            }
        }
    }

    private void watch(Location at, int op, Ref ref) {
        ReferenceType type = named(ref.owner, at.declaringType());
        if (type == null && at.declaringType().name().replace('/', '+').equals(ref.owner.replace('/', '.'))) {
            // a hidden class (a lambda's) is named in its own instructions with '+' before the suffix the JVM gave it and
            // by the debugger with '/', so no search by name finds it: the field is the instruction's own class's
            type = at.declaringType();
        }
        Field field = type == null ? null : type.fieldByName(ref.name);
        if (field == null) {
            return;         // not loaded yet: the access is reported without its object
        }
        boolean write = op == 0xb3 || op == 0xb5;
        if ((write ? watchedWrites : watchedReads).add(field)) {
            EventRequest request = write ? requests.createModificationWatchpointRequest(field) : requests.createAccessWatchpointRequest(field);
            request.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            request.enable();
            watches.add(request);
        }
    }

    private void transition(Actor actor, int[] enabledNow) {
        Transition tr = actor.inFlight;
        if (actor.state == State.BLOCKED) {
            // the monitor it waited for is free: entering it is this transition
            tr = new Transition();
            tr.actor = actor.index;
            tr.at = where(actor.at);
            tr.op = opcode(actor.at);
            tr.enabled = enabledNow;
            tr.note = "entered";
            trace.add(tr);
            choices.add(actor.index);
            Location from = actor.at;
            int op = tr.op;
            Ref ref = actor.pendingRef;
            int before = actor.depth;
            actor.state = State.RUNNABLE;
            Location reached = resumed(actor, tr);
            if (reached == null) {
                throw new Refusal("lock", tr.at, "a monitor that was free is held again");
            }
            settle(actor, op, ref, tr, from, from.method(), before, false, reached);
            if (!tr.footprint.stream().anyMatch(f -> f.startsWith("[\"m\""))) {
                monitors(actor, tr);
            }
            advance(actor, tr);
            return;
        }
        Location at = actor.at;
        int op = opcode(at);
        Ref ref = actor.pendingRef;
        tr = new Transition();
        tr.actor = actor.index;
        tr.at = where(at);
        tr.op = op;
        tr.enabled = enabledNow;
        trace.add(tr);
        choices.add(actor.index);
        actor.expected = null;
        actor.target = null;
        actor.source = null;
        if (fieldOp(op)) {
            watch(at, op, ref);
            if (op == 0xb4 || op == 0xb5) {
                actor.expected = operand(actor, op == 0xb4 ? 0 : 1);
            }
        } else if (arrayLoad(op)) {
            ObjectReference array = operand(actor, 1);
            tr.footprint.add("[\"a\",\"" + FAMILY[op - 0x2e] + "\",\"r\"," + (array == null ? "-1" : identity(array)) + "]");
        } else if (arrayStore(op)) {
            ObjectReference array = operand(actor, 2);
            tr.footprint.add("[\"a\",\"" + FAMILY[op - 0x4f] + "\",\"w\"," + (array == null ? "-1" : identity(array)) + "]");
        } else if (invoke(op) && ref.owner.equals("jdk/internal/misc/Unsafe") && ref.name.equals("unpark")) {
            unpark(actor, at, tr);
        } else if (invoke(op) && ref.owner.equals("jdk/internal/misc/Unsafe") && memoryMode(ref.name) != null && parameters(ref.descriptor) >= 2) {
            actor.target = operand(actor, parameters(ref.descriptor) - 1);     // the object is the first argument
        } else if (invoke(op) && ref.owner.equals("java/lang/System") && ref.name.equals("arraycopy")) {
            actor.source = operand(actor, 4);
            actor.target = operand(actor, 2);
        } else if (invoke(op) && ref.name.equals("clone") && ref.descriptor.equals("()Ljava/lang/Object;")) {
            actor.target = operand(actor, 0);
        }
        execute(actor, op, ref, tr);
        if (fieldOp(op) && actor.state != State.BLOCKED && tr.footprint.stream().noneMatch(f -> f.startsWith("[\"f\"") || f.startsWith("[\"s\""))) {
            // no watchpoint spoke (the class was not loaded when the instruction was reached, or the access threw)
            tr.footprint.add("[\"F\"," + quote(ref.owner.replace('/', '.') + "." + ref.name) + ",\"" + (op == 0xb3 || op == 0xb5 ? "w" : "r") + "\"]");
        }
        if (actor.state == State.RUNNABLE) {
            advance(actor, tr);
        }
    }

    private void unpark(Actor actor, Location at, Transition tr) {
        if (!at.declaringType().name().equals("java.util.concurrent.locks.LockSupport") || !at.method().name().equals("unpark")) {
            throw new Refusal("wait", where(at), "an unpark outside LockSupport.unpark(Thread): its target is not known");
        }
        try {
            Value target = actor.thread.frame(0).getArgumentValues().get(0);
            Actor woken = target instanceof ThreadReference ? actorOf((ThreadReference) target) : null;
            if (woken != null) {
                woken.permit = true;
                tr.footprint.add("[\"p\"," + woken.index + ",\"unpark\"]");
            } else if (target instanceof ThreadReference) {
                ThreadReference other = (ThreadReference) target;
                String group = other.threadGroup() == null ? "" : other.threadGroup().name();
                if (!other.name().equals("itl-observer") && !other.name().equals("main") && !group.equals("system") && !group.equals("InnocuousThreadGroup")) {
                    throw new Refusal("actors", where(at), "an unpark of the thread " + other.name() + ", which is no registered actor");
                }
            }
        } catch (IncompatibleThreadStateException wrong) {
            throw new Refusal("harness", where(at), "arguments of a running thread");
        }
    }

    // ---------------------------------------------------------------- the run

    private String run() {
        bringUp();
        for (Actor actor : actors) {
            actor.base = frames(actor);
            actor.depth = actor.base;
            actor.frames.put(actor.base, new Frame());
            try {
                actor.at = actor.thread.frame(0).location();
            } catch (IncompatibleThreadStateException wrong) {
                throw new Refusal("harness", "actor " + actor.index, "its first frame");
            }
            actor.step = requests.createStepRequest(actor.thread, StepRequest.STEP_MIN, StepRequest.STEP_INTO);
            actor.step.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            actor.step.enable();
            MonitorContendedEnterRequest contended = requests.createMonitorContendedEnterRequest();
            contended.addThreadFilter(actor.thread);
            contended.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            contended.enable();
        }
        for (Actor actor : actors) {
            stepping = actor;
            advance(actor, null);
        }
        int last = -1;
        while (true) {
            List<Integer> can = new ArrayList<>();
            for (Actor actor : actors) {
                if (enabled(actor)) {
                    can.add(actor.index);
                }
            }
            if (can.isEmpty()) {
                break;
            }
            int position = choices.size();
            int chosen;
            if (position < schedule.length) {
                chosen = schedule[position];
                if (!can.contains(chosen)) {
                    throw new Refusal("harness", "schedule position " + position, "actor " + chosen + " is not enabled there: the run is not the one the schedule was taken from");
                }
            } else {
                chosen = can.contains(last) ? last : can.get(0);
            }
            if (position >= maxTransitions) {
                throw new Refusal("budget", "transition " + position, "more transitions than the run allows: a loop that waits for another actor does not end under one schedule");
            }
            last = chosen;
            stepping = actors[chosen];
            transition(actors[chosen], can.stream().mapToInt(Integer::intValue).toArray());
        }
        return terminal();
    }

    private void bringUp() {
        ClassPrepareRequest prepare = requests.createClassPrepareRequest();
        prepare.addClassFilter("ScheduleMain");
        prepare.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        prepare.enable();
        ClassPrepareRequest prepareScenario = requests.createClassPrepareRequest();
        prepareScenario.addClassFilter(scenario);
        prepareScenario.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        prepareScenario.enable();
        List<EventRequest> starts = new ArrayList<>();
        vm.resume();
        int arrived = 0;
        while (arrived < actors.length || observer == null) {
            EventSet set = next("the start of the scenario");
            boolean resume = true;
            for (Event event : set) {
                if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    throw new Refusal("harness", "the explored JVM", "it ended before the actors started: see its output");
                }
                if (event instanceof ClassPrepareEvent) {
                    ReferenceType type = ((ClassPrepareEvent) event).referenceType();
                    if (type.name().equals("ScheduleMain")) {
                        starts.add(breakpoint(type.methodsByName("atTerminal").get(0).locationOfCodeIndex(0)));
                        reportAt = type.methodsByName("report").get(0).locationOfCodeIndex(0);
                        breakpoint(reportAt);
                    } else {
                        for (int i = 0; i < actors.length; i++) {
                            List<Method> found = type.methodsByName("actor" + i);
                            if (found.size() != 1) {
                                throw new Refusal("harness", scenario, "no single method actor" + i);
                            }
                            starts.add(breakpoint(found.get(0).locationOfCodeIndex(0)));
                        }
                    }
                } else if (event instanceof BreakpointEvent) {
                    ThreadReference thread = ((BreakpointEvent) event).thread();
                    String name = thread.name();
                    if (name.equals("itl-observer")) {
                        observer = thread;
                    } else if (name.startsWith("itl-actor-")) {
                        actors[Integer.parseInt(name.substring("itl-actor-".length()))].thread = thread;
                        arrived++;
                    } else {
                        throw new Refusal("harness", name, "a thread that is no actor reached an actor's call");
                    }
                    resume = false;         // held where it stopped
                }
            }
            if (resume) {
                set.resume();
            }
        }
        requests.deleteEventRequests(starts);
        requests.deleteEventRequest(prepare);
        requests.deleteEventRequest(prepareScenario);
        for (ThreadReference thread : vm.allThreads()) {
            String group = thread.threadGroup() == null ? "" : thread.threadGroup().name();
            String name = thread.name();
            if (actorOf(thread) == null && !thread.equals(observer) && !name.equals("main") && !group.equals("system") && !group.equals("InnocuousThreadGroup")) {
                throw new Refusal("actors", "thread " + name, "a thread the scenario started that is no registered actor");
            }
        }
    }

    private EventRequest breakpoint(Location location) {
        EventRequest request = requests.createBreakpointRequest(location);
        request.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        request.enable();
        return request;
    }

    private String terminal() {
        boolean complete = true;
        StringBuilder waiting = new StringBuilder();
        for (Actor actor : actors) {
            if (actor.state != State.DONE) {
                complete = false;
                waiting.append(waiting.length() == 0 ? "" : ",").append(blocked(actor));
            }
        }
        requests.deleteEventRequests(watches);
        observer.resume();
        String observation = null;
        String ends = null;
        while (observation == null) {
            EventSet set = next("the observer");
            for (Event event : set) {
                if (event instanceof BreakpointEvent && ((BreakpointEvent) event).location().equals(reportAt)) {
                    try {
                        List<Value> values = ((BreakpointEvent) event).thread().frame(0).getArgumentValues();
                        observation = values.get(0) == null ? "null" : ((StringReference) values.get(0)).value();
                        ends = ((StringReference) values.get(1)).value();
                    } catch (IncompatibleThreadStateException wrong) {
                        throw new Refusal("harness", "the observer", "its arguments");
                    }
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    throw new Refusal("harness", "the observer", "the explored JVM ended before it reported");
                } else if (event instanceof WatchpointEvent) {
                    ((WatchpointEvent) event).thread().resume();
                }
            }
        }
        return "{\"kind\":\"" + (complete ? "complete" : "blocked") + "\",\"observation\":" + quote(observation) + ",\"ends\":" + quote(ends)
                + ",\"waiting\":[" + waiting + "]}";
    }

    private String blocked(Actor actor) {
        StringBuilder out = new StringBuilder("{\"actor\":" + actor.index + ",\"at\":" + quote(where(actor.at)));
        if (actor.state == State.BLOCKED) {
            Actor owner = holder(actor.blockedOn, actor);
            out.append(",\"on\":\"monitor\",\"object\":").append(identity(actor.blockedOn)).append(",\"type\":").append(quote(stable(actor.blockedOn.referenceType().name())))
                    .append(",\"heldBy\":").append(owner == null ? -1 : owner.index);
        } else {
            out.append(",\"on\":\"park\"");
            Field blocker = actor.thread.referenceType().fieldByName("parkBlocker");
            Value value = blocker == null ? null : actor.thread.getValue(blocker);
            if (value instanceof ObjectReference) {
                out.append(",\"object\":").append(identity((ObjectReference) value)).append(",\"type\":").append(quote(stable(((ObjectReference) value).referenceType().name())));
            }
        }
        out.append(",\"frames\":[");
        try {
            List<StackFrame> frames = actor.thread.frames();
            int shown = Math.min(frames.size() - actor.base + 1, 24);
            for (int i = 0; i < shown; i++) {
                StackFrame frame = frames.get(i);
                ObjectReference self = frame.location().method().isStatic() || frame.location().method().isNative() ? null : frame.thisObject();
                out.append(i == 0 ? "" : ",").append("[").append(quote(where(frame.location()))).append(",").append(self == null ? "null" : identity(self)).append("]");
            }
        } catch (IncompatibleThreadStateException wrong) {
            throw new Refusal("harness", "actor " + actor.index, "its frames");
        }
        return out.append("]}").toString();
    }

    // ---------------------------------------------------------------- output

    private static String quote(String text) {
        StringBuilder out = new StringBuilder("\"");
        for (char c : text.toCharArray()) {
            if (c == '"' || c == '\\') {
                out.append('\\').append(c);
            } else if (c < 0x20) {
                out.append(String.format("\\u%04x", (int) c));
            } else {
                out.append(c);
            }
        }
        return out.append('"').toString();
    }

    private String record(String terminal, long millis) {
        StringBuilder out = new StringBuilder("{\"schema\":\"schedule-run/v1\",\"scenario\":" + quote(scenario) + ",\"actors\":" + actors.length);
        out.append(",\"jvm\":").append(quote(vm.name() + " " + vm.version())).append(",\"given\":").append(java.util.Arrays.toString(schedule).replace(" ", ""));
        out.append(",\"choices\":").append(choices.toString().replace(" ", ""));
        out.append(",\"preludes\":[");
        for (Actor actor : actors) {
            out.append(actor.index == 0 ? "" : ",").append(quote(actor.prelude.toString()));
        }
        out.append("],\"events\":[");
        for (int i = 0; i < trace.size(); i++) {
            Transition tr = trace.get(i);
            out.append(i == 0 ? "" : ",").append("\n{\"a\":").append(tr.actor).append(",\"at\":").append(quote(tr.at)).append(",\"op\":").append(tr.op)
                    .append(",\"fp\":[").append(String.join(",", tr.footprint)).append("],\"en\":").append(java.util.Arrays.toString(tr.enabled).replace(" ", ""))
                    .append(",\"tail\":").append(quote(tr.tail.toString()));
            if (tr.call != null) {
                out.append(",\"call\":").append(quote(tr.call));
            }
            if (tr.note != null) {
                out.append(",\"note\":").append(quote(tr.note));
            }
            out.append("}");
        }
        out.append("],\n\"bundles\":[").append(String.join(",", bundles)).append("],\"timeReads\":").append(timeReads).append(",\"identityChecks\":[").append(identityChecks).append(",").append(identitiesKnown).append("]").append(",\"steps\":[");
        for (Actor actor : actors) {
            out.append(actor.index == 0 ? "" : ",").append(actor.steps);
        }
        out.append("],\"millis\":").append(millis).append(",\"terminal\":").append(terminal).append("}\n");
        return out.toString();
    }

    private static void drain(InputStream from, OutputStream to) {
        Thread copier = new Thread(() -> {
            try {
                from.transferTo(to);
            } catch (IOException ignored) {
                // the explored JVM is gone
            }
        });
        copier.setDaemon(true);
        copier.start();
    }

    public static void main(String[] args) throws Exception {
        Map<String, String> options = new HashMap<>();
        List<String> vmOptions = new ArrayList<>();
        Set<Integer> blind = new HashSet<>();
        for (int i = 0; i < args.length; i += 2) {
            if (args[i].equals("--vm-option")) {
                vmOptions.add(args[i + 1]);
            } else if (args[i].equals("--blind")) {
                blind.add(Integer.decode(args[i + 1]));
            } else {
                options.put(args[i], args[i + 1]);
            }
        }
        String given = options.getOrDefault("--schedule", "");
        int[] schedule = given.isEmpty() ? new int[0] : java.util.Arrays.stream(given.split(",")).mapToInt(Integer::parseInt).toArray();
        int count = Integer.parseInt(options.get("--actors"));
        LaunchingConnector connector = Bootstrap.virtualMachineManager().defaultConnector();
        Map<String, Connector.Argument> arguments = connector.defaultArguments();
        arguments.get("main").setValue("ScheduleMain " + options.get("--scenario") + " " + count);
        arguments.get("options").setValue("-Xint -cp \"" + options.get("--classpath") + "\"" + (vmOptions.isEmpty() ? "" : " " + String.join(" ", vmOptions)));
        if (options.containsKey("--java-home")) {
            arguments.get("home").setValue(options.get("--java-home"));
        }
        VirtualMachine vm = connector.launch(arguments);
        Path log = Paths.get(options.get("--out") + ".jvm.txt");
        OutputStream output = Files.newOutputStream(log);
        drain(vm.process().getInputStream(), output);
        drain(vm.process().getErrorStream(), output);
        ScheduleController controller = new ScheduleController(vm, options.get("--scenario"), count, schedule,
                Long.parseLong(options.getOrDefault("--max-transitions", "200000")), "never-expire".equals(options.get("--timed-waits")), blind);
        long started = System.nanoTime();
        String terminal;
        try {
            terminal = controller.run();
        } catch (Refusal refusal) {
            terminal = "{\"kind\":\"refused\",\"class\":" + quote(refusal.kind) + ",\"at\":" + quote(refusal.at) + ",\"why\":" + quote(String.valueOf(refusal.getMessage())) + "}";
        } catch (VMDisconnectedException gone) {
            terminal = "{\"kind\":\"refused\",\"class\":\"harness\",\"at\":\"the explored JVM\",\"why\":\"it disconnected\"}";
        }
        Files.writeString(Paths.get(options.get("--out")), controller.record(terminal, (System.nanoTime() - started) / 1_000_000));
        try {
            vm.exit(0);
        } catch (VMDisconnectedException gone) {
            // already ended
        }
        output.close();
    }
}
