import com.sun.jdi.*;
import com.sun.jdi.connect.LaunchingConnector;
import com.sun.jdi.event.*;
import com.sun.jdi.request.*;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.TimeUnit;
import tools.jackson.core.util.BufferRecycler;

/** A scheduling fixture around unchanged product instructions. The receipt keeps raw object identities. */
public final class PoolSchedule {
    private static final String RECYCLER = "tools.jackson.core.util.BufferRecycler";
    private static final String POOL = "Ltools/jackson/core/util/RecyclerPool;";
    private static final String BR = "Ltools/jackson/core/util/BufferRecycler;";
    private static final String FIX = "83e1d794db03ea9ee86bd9efc7a4947108069e2c579f3963817ec7c2b62098e5";
    private static final String PARENT = "369b60c43617e05c52700a90cd6fbbb5a0725cd8f580a9b906d774ba457a85a1";

    static String productHash() throws Exception {
        try (var file = BufferRecycler.class.getResourceAsStream("BufferRecycler.class")) {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(file.readAllBytes()));
        }
    }

    private final VirtualMachine vm;
    private final boolean fixed;
    private final String first;
    private final List<String> trace = new ArrayList<>();
    private ClassType actors;
    private EventSet suspended;
    private ThreadReference releasing;
    private boolean scheduled;
    private final String order;
    private EventSet secondSet;
    private ThreadReference secondThread;
    private ObjectReference marker;
    private ObjectReference recycler;
    private ArrayReference slots;
    private ObjectReference a, b;

    private PoolSchedule(VirtualMachine vm, boolean fixed, String first, String order) {
        this.vm = vm;
        this.fixed = fixed;
        this.first = first;
        this.order = order;
    }

    private static long id(Value value) { return value == null ? 0 : ((ObjectReference) value).uniqueID(); }
    private static Value field(ObjectReference obj, String name) {
        return obj.getValue(obj.referenceType().fieldByName(name));
    }

    private void points(ReferenceType type, String name, String signature, String label, int... pcs) {
        Method method = type.methodsByName(name, signature).getFirst();
        for (int pc : pcs) {
            BreakpointRequest request = vm.eventRequestManager().createBreakpointRequest(method.locationOfCodeIndex(pc));
            request.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            request.putProperty("label", label);
            request.enable();
        }
    }

    private void prepare(ReferenceType type) {
        switch (type.name()) {
            case "ScheduledActors" -> {
                actors = (ClassType) type;
                points(type, "firstPublished", "()V", "first-done", 0);
                points(type, "linkPublished", "()V", "ready", 0);
            }
            case "PoolFixture$Pool" -> {
                points(type, "releasePooled", "(" + BR + ")V", "entry", 0);
                points(type, "releasePooled", "(Ltools/jackson/core/util/RecyclerPool$WithPool;)V", "bridge", 0);
            }
            case RECYCLER -> {
                points(type, "withPool", "(" + POOL + ")" + BR, "link",
                    fixed ? new int[]{18, 21, 24, 41} : new int[]{8, 12, 41, 42});
                points(type, "releaseToPool", "()V", "release",
                    fixed ? new int[]{12, 15, 16, 17, 20, 21, 22, 27} : new int[]{8, 13, 26, 27, 29, 34});
                points(type, "isLinkedWithPool", "()Z", "query", fixed ? 11 : 8);
            }
            default -> throw new AssertionError(type.name());
        }
    }

    private void bind() {
        ObjectReference fixture = (ObjectReference) actors.getValue(actors.fieldByName("fixture"));
        recycler = (ObjectReference) field(fixture, "r");
        slots = (ArrayReference) field(recycler, "_slots");
        int index = ((IntegerValue) field(recycler, "_poolSlot")).value();
        marker = (ObjectReference) field(fixture, "marker");
        a = (ObjectReference) field(fixture, "a");
        b = (ObjectReference) field(fixture, "b");
        PoolFixture.check(index == 32 && slots.length() == 73 && !a.equals(b), "default layout");
        ReferenceType owner = recycler.referenceType();
        ObjectReference handle = (ObjectReference) owner.getValue(owner.fieldByName("SLOTS"));
        trace.add("bind r=" + id(recycler) + " array=" + id(slots) + " index=" + index + " length=" + slots.length()
                + " A=" + id(a) + " B=" + id(b) + " handle=" + handle.referenceType().name());
    }

    private void invoke(ThreadReference thread, String method) throws Exception {
        actors.invokeMethod(thread, actors.methodsByName(method, "()V").getFirst(), List.of(),
                ObjectReference.INVOKE_SINGLE_THREADED);
    }

    private boolean hit(BreakpointEvent e, EventSet set) throws Exception {
        String label = (String) e.request().getProperty("label");
        ThreadReference thread = e.thread();
        if (label.equals("first-done")) {
            if (secondSet != null) {
                invoke(secondThread, "acquireFirst");
                secondSet.resume();
                secondSet = null;
            }
            return false;
        }
        if (label.equals("ready")) {
            PoolFixture.check(suspended != null && !scheduled, "missing suspended first release");
            invoke(releasing, "acquireLink");
            scheduled = true;
            suspended.resume();
            suspended = null;
            return false;
        }
        if (recycler == null) bind();
        int pc = (int) e.location().codeIndex();
        StackFrame frame = thread.frame(0);
        ObjectReference self = frame.thisObject();
        boolean callback = label.equals("entry") || label.equals("bridge");
        if (!callback) PoolFixture.check(self.equals(recycler) && slots.equals(field(self, "_slots")), "wrong receiver or backing array");
        // javac omits slot 1 from the synthetic bridge's local-variable table.
        // Its actual argument is read at the typed entry, after the bridge's forwarding cast.
        long argument = switch (label) {
            case "bridge" -> -1;
            case "link" -> id(frame.getValue(frame.visibleVariableByName("pool")));
            case "entry" -> id(frame.getValue(frame.visibleVariableByName("argument")));
            default -> 0;
        };
        LocalVariable local = label.equals("release") ? frame.visibleVariableByName("tmpPool") : null;
        long saved = local == null ? -1 : id(frame.getValue(local));
        int dispatch = -1;
        if (callback) {
            StackFrame bridge = thread.frame(label.equals("entry") ? 1 : 0);
            Method forward = bridge.location().method();
            byte[] code = forward.bytecodes();
            PoolFixture.check(forward.isBridge() && forward.signature().equals("(Ltools/jackson/core/util/RecyclerPool$WithPool;)V")
                    && bridge.thisObject().equals(self) && code.length == 9 && code[0] == 0x2a && code[1] == 0x2b
                    && code[2] == (byte) 0xc0 && code[5] == (byte) 0xb6 && code[8] == (byte) 0xb1
                    && bridge.location().codeIndex() == (label.equals("entry") ? 5 : 0), "unexpected forwarding bridge");
            StackFrame caller = thread.frame(label.equals("entry") ? 2 : 1);
            PoolFixture.check(caller.location().method().name().equals("releaseToPool")
                    && caller.thisObject().equals(recycler), "wrong callback caller");
            dispatch = (int) caller.location().codeIndex();
            PoolFixture.check(dispatch == (fixed ? 22 : 29), "wrong dispatch instruction");
            saved = id(caller.getValue(caller.visibleVariableByName("tmpPool")));
        }
        trace.add("step " + thread.name() + " " + label + " " + pc + " this=" + id(self)
                + " arg=" + argument + " cell=" + id(slots.getValue(32))
                + " local=" + saved + " dispatch=" + dispatch);
        if (label.equals("release") && pc == (fixed ? 16 : 13) && thread.name().equals(first) && !scheduled) {
            PoolFixture.check(saved == id(a) && suspended == null, "cut did not capture installation A");
            releasing = thread;
            suspended = set;
            invoke(thread, "publishCut");
            return true;
        }
        if (fixed && order.equals("both-first") && label.equals("release") && pc == 16
                && !thread.name().equals(first) && !scheduled) {
            PoolFixture.check(suspended != null && saved != 0, "second actor has no captured installation");
            invoke(thread, "publishSecond");
            invoke(releasing, "acquireLink");
            secondSet = set;
            secondThread = thread;
            scheduled = true;
            suspended.resume();
            suspended = null;
            return true;
        }
        return false;
    }

    private void observe() throws Exception {
        for (String name : List.of("ScheduledActors", "PoolFixture$Pool", RECYCLER)) {
            ClassPrepareRequest r = vm.eventRequestManager().createClassPrepareRequest();
            r.addClassFilter(name);
            r.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            r.enable();
        }
        var exits = vm.eventRequestManager().createMethodExitRequest();
        exits.addClassFilter("PoolFixture$Pool");
        exits.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        exits.enable();
        var throwsAt = vm.eventRequestManager().createExceptionRequest(null, true, true);
        throwsAt.addClassFilter("PoolFixture$Pool");
        throwsAt.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        throwsAt.enable();
        boolean ended = false;
        while (!ended) {
            EventSet set = vm.eventQueue().remove(12_000);
            if (set == null) throw new IOException("debuggee timed out after " + trace.stream().reduce((x,y) -> y).orElse("start"));
            boolean hold = false;
            for (Event e : set) {
                if (e instanceof ClassPrepareEvent ready) prepare(ready.referenceType());
                else if (e instanceof BreakpointEvent bp) hold |= hit(bp, set);
                else if (e instanceof MethodExitEvent exit && exit.method().name().equals("releasePooled")
                        && exit.method().signature().equals("(" + BR + ")V")) {
                    trace.add("exit " + exit.thread().name() + " return " + exit.location().codeIndex()
                            + " cell=" + id(slots.getValue(32)));
                } else if (e instanceof ExceptionEvent thrown) {
                    PoolFixture.check(thrown.exception().equals(marker) && thrown.catchLocation() != null
                            && thrown.catchLocation().declaringType().name().equals("ScheduledActors")
                            && thrown.catchLocation().method().name().equals("release"), "callback marker/catch");
                    trace.add("exit " + thrown.thread().name() + " throw " + thrown.location().codeIndex()
                            + " cell=" + id(slots.getValue(32)) + " catchPC=" + thrown.catchLocation().codeIndex());
                }
                else if (e instanceof VMDeathEvent || e instanceof VMDisconnectEvent) ended = true;
            }
            if (!hold && !ended) set.resume();
        }
        PoolFixture.check(scheduled, "the registered cut was never taken");
    }

    public static String run(boolean same, String order, String first, String throwing, Path receipt) throws Exception {
        String hash = productHash();
        PoolFixture.check(hash.equals(FIX) || hash.equals(PARENT), "unexpected BufferRecycler bytes " + hash);
        LaunchingConnector connector = Bootstrap.virtualMachineManager().defaultConnector();
        var opts = connector.defaultArguments();
        opts.get("home").setValue(System.getProperty("java.home"));
        opts.get("options").setValue("-Xint -Xmx96m -XX:-UsePerfData -cp \"" + System.getProperty("java.class.path") + "\"");
        opts.get("main").setValue("ScheduledActors " + same + " " + order + " " + first + " " + throwing);
        VirtualMachine vm = connector.launch(opts);
        PoolSchedule fixture = new PoolSchedule(vm, hash.equals(FIX), first, order);
        try {
            fixture.observe();
            Process proc = vm.process();
            if (!proc.waitFor(5, TimeUnit.SECONDS)) throw new IOException("debuggee did not exit");
            String output = new String(proc.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            String error = new String(proc.getErrorStream().readAllBytes(), StandardCharsets.UTF_8);
            PoolFixture.check(proc.exitValue() == 0, error);
            List<String> lines = output.lines().toList();
            PoolFixture.check(lines.contains("class " + hash) && lines.contains("product " +
                    BufferRecycler.class.getProtectionDomain().getCodeSource().getLocation()), "debuggee deployment");
            fixture.trace.addAll(lines);
            return lines.stream().filter(s -> s.startsWith("answer ")).findFirst().orElseThrow().substring(7);
        } finally {
            if (receipt != null) Files.write(receipt, fixture.trace, StandardCharsets.UTF_8);
            if (vm.process().isAlive()) vm.process().destroyForcibly();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(run(Boolean.parseBoolean(args[0]), args[1], args[2], args[3], Path.of(args[4])));
    }
}
