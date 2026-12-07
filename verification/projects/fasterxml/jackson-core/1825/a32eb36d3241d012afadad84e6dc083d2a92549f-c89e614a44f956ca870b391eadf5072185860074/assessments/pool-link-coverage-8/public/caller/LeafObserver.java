import com.sun.jdi.Bootstrap;
import com.sun.jdi.ObjectReference;
import com.sun.jdi.ReferenceType;
import com.sun.jdi.VirtualMachine;
import com.sun.jdi.event.*;
import com.sun.jdi.request.EventRequest;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import tools.jackson.core.util.BufferRecycler;

public final class LeafObserver {
    private static final String RECEIVER = "tools.jackson.core.util.BufferRecycler";
    private static final String TYPED = "(Ltools/jackson/core/util/BufferRecycler;)V";
    private final List<String> entries = new ArrayList<>(), trace = new ArrayList<>();
    private final List<Integer> returns = new ArrayList<>();

    private static Path source(Class<?> type) throws Exception {
        return Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
    }

    private static void enable(EventRequest request) {
        request.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
        request.enable();
    }

    private static ReferenceType only(VirtualMachine vm, String name) {
        var types = vm.classesByName(name);
        LeafHistory.require(types.size() == 1, "ambiguous loaded class " + name);
        return types.get(0);
    }

    private static String identity(ReferenceType history, ObjectReference value) {
        for (String field : List.of("a", "b", "r", "s")) {
            if (value != null && value.equals(history.getValue(history.fieldByName(field)))) return field;
        }
        throw new AssertionError("an object outside the registered domain");
    }

    private void events(VirtualMachine vm) throws Exception {
        var manager = vm.eventRequestManager();
        var prepare = manager.createClassPrepareRequest();
        prepare.addClassFilter("Round8LeafPool");
        enable(prepare);
        var exits = manager.createMethodExitRequest();
        exits.addClassFilter(RECEIVER);
        enable(exits);
        boolean done = false;
        while (!done) {
            var set = vm.eventQueue().remove(15_000);
            if (set == null) throw new AssertionError("timed out waiting for JVM observation");
            for (var event : set) {
                if (event instanceof ClassPrepareEvent prepared) {
                    var leaf = prepared.referenceType();
                    for (String name : List.of("releasePooled", "toString")) {
                        String signature = name.equals("toString") ? "()Ljava/lang/String;" : TYPED;
                        var method = leaf.methodsByName(name, signature).get(0);
                        LeafHistory.require(!method.isBridge() && method.declaringType().equals(leaf), "descriptor");
                        enable(manager.createBreakpointRequest(method.locationOfCodeIndex(0)));
                    }
                } else if (event instanceof BreakpointEvent hit) {
                    var location = hit.location();
                    var history = only(vm, "LeafHistory");
                    var loader = history.classLoader();
                    LeafHistory.require(loader != null && loader.equals(only(vm, RECEIVER).classLoader())
                            && loader.equals(location.declaringType().classLoader()) && location.codeIndex() == 0
                            && hit.thread().name().equals("leaf-caller"), "typed observer loader, site or thread");
                    var frame = hit.thread().frame(0);
                    String pool = identity(history, frame.thisObject()).toUpperCase(java.util.Locale.ROOT);
                    if (location.method().name().equals("toString")) {
                        trace.add("format=" + pool);
                    } else {
                        var argument = (ObjectReference) frame.getArgumentValues().get(0);
                        String call = pool + "(" + identity(history, argument) + ")";
                        LeafHistory.require(location.method().signature().equals(TYPED), "bridge counted");
                        entries.add(call);
                        trace.add("typed=" + call + "@leaf-caller");
                    }
                } else if (event instanceof MethodExitEvent exit && exit.method().name().equals("releaseToPool")
                        && exit.method().signature().equals("()V")) {
                    LeafHistory.require(exit.method().declaringType().equals(only(vm, RECEIVER))
                            && exit.thread().name().equals("leaf-caller"), "wrong public return");
                    returns.add(entries.size());
                    trace.add("release-exit=" + entries.size());
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    done = true;
                }
            }
            if (!done) set.resume();
        }
    }

    private String run(String question) throws Exception {
        var connector = Bootstrap.virtualMachineManager().defaultConnector();
        var options = connector.defaultArguments();
        Path product = source(BufferRecycler.class);
        Path fixture = source(Round8LeafPool.class);
        Path dependency = source(Class.forName("ch.randelshofer.fastdoubleparser.JavaDoubleParser"));
        String cp = String.join(File.pathSeparator, product.toString(), dependency.toString(), fixture.toString());
        options.get("home").setValue(System.getProperty("java.home"));
        options.get("options").setValue("-Xint -Xmx80m -XX:-UsePerfData -cp \"" + cp + "\"");
        options.get("main").setValue("LeafHistory " + question);
        var vm = connector.launch(options);
        var process = vm.process();
        try {
            events(vm);
            LeafHistory.require(process.waitFor(10, TimeUnit.SECONDS), "missing target exit");
            String stderr = new String(process.getErrorStream().readAllBytes(), StandardCharsets.UTF_8);
            LeafHistory.require(process.exitValue() == 0, "target JVM " + stderr);
            var lines = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8).lines().toList();
            LeafHistory.require(lines.size() == 3 && lines.get(0).equals("BufferRecycler=" + product)
                    && lines.get(1).equals("Round8LeafPool=" + fixture), "target origins");
            String typed = String.join(",", entries);
            if (question.equals("q19")) {
                LeafHistory.require(returns.size() == 3, "three public exits");
                return "entries=empty:" + returns.get(0) + ",first:" + returns.get(1) + ",second:" + returns.get(2)
                        + "|typed=" + typed + "|" + lines.get(2);
            }
            LeafHistory.require(returns.size() == 4, "four public exits");
            return "links=r,s|emptyEntries=" + returns.get(0) + "|typed=" + typed
                    + "|secondReleaseSilent=" + returns.get(2).equals(returns.get(1)) + "|" + lines.get(2);
        } finally {
            if (process.isAlive()) process.destroyForcibly();
        }
    }

    public static String observe(String question) throws Exception {
        return new LeafObserver().run(question);
    }

    public static void main(String[] args) throws Exception {
        var observer = new LeafObserver();
        System.out.println(observer.run(args[0]));
        for (String event : observer.trace) System.out.println(event);
    }
}
