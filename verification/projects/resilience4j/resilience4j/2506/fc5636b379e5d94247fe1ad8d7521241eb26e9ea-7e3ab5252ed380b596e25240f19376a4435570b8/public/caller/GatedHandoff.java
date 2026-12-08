import com.sun.jdi.Bootstrap;
import com.sun.jdi.ClassType;
import com.sun.jdi.Field;
import com.sun.jdi.IntegerValue;
import com.sun.jdi.Method;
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
import com.sun.jdi.event.VMDeathEvent;
import com.sun.jdi.event.VMDisconnectEvent;
import com.sun.jdi.request.BreakpointRequest;
import com.sun.jdi.request.ClassPrepareRequest;
import com.sun.jdi.request.EventRequest;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Delayed;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/**
 * The histories in which one contender for W1 stands inside its own call while the others run.
 *
 * No public call lies between the drain's poll of W1 and its grant decision, between a cancel's or an expiry's
 * decision and the completion of the future, so these histories run in a second JVM on the same ordered class path
 * and this JVM schedules its actors through the JDK's debugger interface (JDWP on 127.0.0.1). The bytecode that runs
 * is the original one: nothing is rewritten and the observer calls no method of the second JVM. Each actor is a
 * running thread that makes one public call:
 *   H   releasePermission(), the holder's return of the only permit, which runs the drain;
 *   C   W1.cancel(false);
 *   T   the run() of W1's own timeout task, the object SemaphoreBulkhead scheduled for W1 and the scheduler's queue
 *       holds, at the point the script names: the logical deadline. W2's task is never run. A task W1's settlement
 *       has cancelled is still run, as the scheduler would at its delay, and then runs no action.
 * An actor stands at a hook before its call and after it; the script lets one actor go at a time. A gate is a
 * breakpoint for one actor at the entry of the method that makes or completes W1's decision, armed for one hit:
 *   at tryGrant(W1) in the drain of releasePermission        the drain has taken the permit and polled W1;
 *   at super.cancel(W1)                                      W1.cancel won the decision and has not completed W1;
 *   at completeExceptionally(W1) in the timeout action       the expiry won the decision and has not completed W1.
 * At a gate the observer reads, as the second JVM's fields hold them: state (W1's own decision field), queued (the
 * requests in the bulkhead's queue, by identity) and permits (the semaphore's count).
 *
 * A history's line is the stops in the order the script took them, joined by ";":
 *   queued[snapshot]            both requests queued behind the holder (PermitHistories describes a snapshot);
 *   H:release[..]  C:cancel->true[..]  T:expiry(scheduled task)[..]     an actor's call returned, with the snapshot
 *                               it then read; T says whether the task was still scheduled when it ran it;
 *   H:at tryGrant(W1) ..[state=PENDING queued=W2 permits=0]             an actor standing at a gate;
 *   drained[owners=W2 available=0]   every actor's call has returned: the retained futures that hold a permit;
 *   return(W2)[..]              a grant's owner returns its permit, in waiter order;
 *   end[owners=none available=1].
 * A history whose stops were not seen as scripted gives "unobserved(...)", which matches no prediction.
 */
public final class GatedHandoff {
    static final String SEMAPHORE = "io.github.resilience4j.bulkhead.internal.SemaphoreBulkhead";
    static final String PENDING = SEMAPHORE + "$PendingPermission";
    static final String FUTURE = "java.util.concurrent.CompletableFuture";
    static final String FIX_BLOB = "63765076dafeb7dd414a2a316ea1dc210f88d63a";
    static final long LIMIT_SECONDS = 12;
    /** The statement of the drain that returns the reserved permit when the polled request cannot be granted. */
    static final String RETURNS = "                if (permission == null || !permission.tryGrant()) {\n"
            + "                    semaphore.release();\n"
            + "                    continue;\n"
            + "                }\n";
    /** The same statement with the return left out for a polled request that lost its grant. */
    static final String LOSES = "                if (permission == null) {\n"
            + "                    semaphore.release();\n"
            + "                    continue;\n"
            + "                }\n"
            + "                if (!permission.tryGrant()) {\n"
            + "                    continue;\n"
            + "                }\n";

    // ------------------------------------------------------------------ the second JVM

    static volatile Object BULKHEAD, W1, W2;
    static volatile Runnable TIMEOUT;

    /** A stop of the observer: the actor stands here until the script lets it go on. */
    static void at(String who, String note) {
    }

    public static void main(String[] args) throws Exception {
        Thread.currentThread().setName("M");
        PermitHistories.Run r = new PermitHistories.Run(PermitHistories.DAY);
        r.b.acquirePermission();
        r.record();
        CompletableFuture<Void> w1 = AsyncHistories.queued(r, 1), w2 = AsyncHistories.queued(r, 2);
        BULKHEAD = r.b;
        W1 = w1;
        W2 = w2;
        String task;
        try {
            TIMEOUT = firstScheduled();
            task = "found";
        } catch (Throwable thrown) {
            task = "not found: " + thrown;
        }
        at("M", "subject " + sha256(resource(r.b.getClass())) + " timeout task of W1 " + task);
        at("M", "queued[" + r.snap() + "]");
        List<Thread> actors = new ArrayList<>();
        for (char letter : args[0].toCharArray()) {
            String who = String.valueOf(letter);
            Thread actor = new Thread(() -> {
                at(who, "ready");
                String note;
                if (who.equals("H")) {
                    Throwable thrown = PermitHistories.thrownBy(r.b::releasePermission);
                    note = "release" + (thrown == null ? "" : "->" + PermitHistories.outcome(thrown, null));
                } else if (who.equals("C")) {
                    note = "cancel->" + w1.cancel(false);
                } else {
                    Future<?> scheduled = (Future<?>) TIMEOUT;
                    String was = scheduled.isCancelled() ? "cancelled task: no action" : scheduled.isDone() ? "finished task: no action" : "scheduled task";
                    TIMEOUT.run();
                    note = "expiry(" + was + ")";
                }
                at(who, note + "[" + r.snap() + "]");
            }, who);
            actor.setDaemon(true);
            actors.add(actor);
            actor.start();
        }
        for (Thread actor : actors) actor.join();
        at("M", "drained[owners=" + r.owners() + " available=" + r.available() + "]");
        for (int i = 1; i <= 2; i++) {
            if (!PermitHistories.state(r.w[i]).equals("granted")) continue;
            r.b.releasePermission();
            r.returned[i] = true;
            at("M", "return(W" + i + ")[" + r.snap() + "]");
        }
        at("M", "end[owners=" + r.owners() + " available=" + r.available() + "]");
        at("M", "done");
    }

    /**
     * W1's timeout task: of the two tasks in the queue of the scheduler SchedulerFactory holds, the one due first.
     * Executors.newSingleThreadScheduledExecutor wraps its pool, so the pool is read from the wrapper's field, which
     * this JVM is started to allow (--add-opens java.base/java.util.concurrent=ALL-UNNAMED).
     */
    static Runnable firstScheduled() throws Exception {
        Class<?> factory = Class.forName("io.github.resilience4j.bulkhead.internal.SchedulerFactory");
        java.lang.reflect.Method instance = factory.getDeclaredMethod("getInstance");
        instance.setAccessible(true);
        java.lang.reflect.Field held = factory.getDeclaredField("scheduler");
        held.setAccessible(true);
        Object scheduler = held.get(instance.invoke(null));
        if (!(scheduler instanceof ScheduledThreadPoolExecutor)) {
            java.lang.reflect.Field wrapped = Class.forName("java.util.concurrent.Executors$DelegatedExecutorService").getDeclaredField("e");
            wrapped.setAccessible(true);
            scheduler = wrapped.get(scheduler);
        }
        List<Runnable> tasks = new ArrayList<>(((ScheduledThreadPoolExecutor) scheduler).getQueue());
        if (tasks.size() != 2) throw new IllegalStateException(tasks.size() + " scheduled tasks, not the two requests' timeouts");
        tasks.sort((one, other) -> ((Delayed) one).compareTo((Delayed) other));
        return tasks.get(0);
    }

    static byte[] resource(Class<?> type) throws Exception {
        try (InputStream in = type.getResourceAsStream(type.getSimpleName() + ".class")) {
            return in.readAllBytes();
        }
    }

    static String sha256(byte[] data) throws Exception {
        StringBuilder text = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(data)) text.append(String.format("%02x", b));
        return text.toString();
    }

    // ------------------------------------------------------------------ this JVM: the observer

    static final class Unobserved extends Exception {
        Unobserved(String why) {
            super(why);
        }
    }

    /** One attached second JVM: the stops its threads stand at, and the line so far. */
    static final class Session {
        final VirtualMachine vm;
        final long deadline;
        final Map<String, ThreadReference> threads = new HashMap<>();
        final Map<String, Deque<BreakpointEvent>> standing = new HashMap<>();
        final List<String> line = new ArrayList<>();
        ReferenceType fixture;
        Method hook;
        boolean connected = true;
        String subject;

        Session(VirtualMachine vm, long deadline) {
            this.vm = vm;
            this.deadline = deadline;
            ClassPrepareRequest prepared = vm.eventRequestManager().createClassPrepareRequest();
            prepared.addClassFilter(GatedHandoff.class.getName());
            prepared.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            prepared.enable();
            vm.resume();
        }

        void pump(long millis) throws Exception {
            EventSet events = vm.eventQueue().remove(Math.max(1, millis));
            if (events == null) return;
            boolean resume = true;
            for (Event event : events) {
                if (event instanceof ClassPrepareEvent) {
                    fixture = ((ClassPrepareEvent) event).referenceType();
                    hook = fixture.methodsByName("at").get(0);
                    BreakpointRequest stop = vm.eventRequestManager().createBreakpointRequest(hook.locationOfCodeIndex(0));
                    stop.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
                    stop.enable();
                } else if (event instanceof BreakpointEvent) {
                    ThreadReference thread = ((BreakpointEvent) event).thread();
                    threads.put(thread.name(), thread);
                    standing.computeIfAbsent(thread.name(), who -> new ArrayDeque<>()).add((BreakpointEvent) event);
                    resume = false;
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    connected = false;
                }
            }
            if (resume) events.resume();
        }

        /** The stop this thread stands at, waited for; its thread stays where it is. */
        BreakpointEvent stand(String who) throws Exception {
            Deque<BreakpointEvent> mine = standing.computeIfAbsent(who, name -> new ArrayDeque<>());
            while (mine.isEmpty()) {
                if (!connected) throw new Unobserved("the second JVM ended while " + who + " was awaited");
                if (System.nanoTime() > deadline) throw new Unobserved(who + " reached no stop in time");
                pump(50);
            }
            return mine.peek();
        }

        void go(String who) {
            standing.get(who).remove();
            threads.get(who).resume();
        }

        static Value read(ObjectReference object, String name) throws Unobserved {
            for (ReferenceType type = object.referenceType(); type != null; type = type instanceof ClassType ? ((ClassType) type).superclass() : null)
                for (Field field : type.fields())
                    if (field.name().equals(name)) return object.getValue(field);
            throw new Unobserved(object.referenceType().name() + " has no field " + name);
        }

        ObjectReference constant(String name) {
            return (ObjectReference) fixture.getValue(fixture.fieldByName(name));
        }

        String waiter(ObjectReference request) {
            return request == null ? "null" : request.equals(constant("W1")) ? "W1" : request.equals(constant("W2")) ? "W2" : "another";
        }

        /** The decision field of a request, by the name its class gives the value. */
        String decision(ObjectReference request) throws Unobserved {
            int value = ((IntegerValue) read((ObjectReference) read(request, "state"), "value")).value();
            for (String name : new String[] {"PENDING", "GRANTED", "EXPIRED", "CANCELLED"}) {
                Field constant = request.referenceType().fieldByName(name);
                if (constant != null && ((IntegerValue) request.referenceType().getValue(constant)).value() == value) return name;
            }
            return String.valueOf(value);
        }

        /** What the private fields hold while an actor stands at a gate. */
        String inside() throws Unobserved {
            ObjectReference bulkhead = constant("BULKHEAD");
            List<String> queued = new ArrayList<>();
            ObjectReference node = (ObjectReference) read((ObjectReference) read(bulkhead, "pendingPermissions"), "head");
            for (int steps = 0; node != null && steps < 16; steps++) {
                ObjectReference item = (ObjectReference) read(node, "item");
                if (item != null) queued.add(waiter(item));
                ObjectReference next = (ObjectReference) read(node, "next");
                node = node.equals(next) ? null : next;
            }
            int permits = ((IntegerValue) read((ObjectReference) read((ObjectReference) read(bulkhead, "semaphore"), "sync"), "state")).value();
            return "[state=" + decision(constant("W1")) + " queued=" + (queued.isEmpty() ? "none" : String.join(",", queued)) + " permits=" + permits + "]";
        }

        /** The label of the stop an actor stands at: a hook's own note, or a gate with what is read there. */
        String label(String who, BreakpointEvent event) throws Exception {
            ThreadReference thread = event.thread();
            StackFrame frame = thread.frame(0);
            Method method = event.location().method();
            if (method.equals(hook)) {
                List<Value> arguments = frame.getArgumentValues();
                if (!((StringReference) arguments.get(0)).value().equals(who)) throw new Unobserved("a hook of another actor on " + who);
                return ((StringReference) arguments.get(1)).value();
            }
            String owner = method.declaringType().name(), on = waiter(frame.thisObject());
            String caller = thread.frame(1).location().method().name(), callerOwner = thread.frame(1).location().declaringType().name();
            if (owner.equals(PENDING) && method.name().equals("tryGrant")) {
                String entry = thread.frame(2).location().method().name();
                if (!caller.equals("grantPendingPermissions") || !callerOwner.equals(SEMAPHORE)) throw new Unobserved("tryGrant called from " + caller);
                return "at tryGrant(" + on + ") in the drain of " + entry + inside();
            }
            if (owner.equals(FUTURE) && method.name().equals("cancel")) {
                if (!caller.equals("cancel") || !callerOwner.equals(PENDING)) throw new Unobserved("CompletableFuture.cancel called from " + caller);
                return "at super.cancel(" + on + ")" + inside();
            }
            if (owner.equals(FUTURE) && method.name().equals("completeExceptionally")) {
                if (!caller.startsWith("lambda$acquirePermissionAsync$") || !callerOwner.equals(SEMAPHORE))
                    throw new Unobserved("completeExceptionally called from " + caller);
                return "at completeExceptionally(" + on + ") in the timeout action" + inside();
            }
            throw new Unobserved("a stop in " + owner + "." + method.name());
        }

        /** Arm a gate for one actor and one hit: the entry of a method of the request or of its future. */
        void gate(String who, String gate) throws Unobserved {
            String owner = gate.equals("tryGrant") ? PENDING : FUTURE;
            String signature = gate.equals("tryGrant") ? "()Z" : gate.equals("cancel") ? "(Z)Z" : "(Ljava/lang/Throwable;)Z";
            List<ReferenceType> loaded = vm.classesByName(owner);
            if (loaded.size() != 1) throw new Unobserved(owner + " is loaded " + loaded.size() + " times");
            List<Method> methods = loaded.get(0).methodsByName(gate, signature);
            if (methods.size() != 1) throw new Unobserved(owner + " declares " + gate + signature + " " + methods.size() + " times");
            BreakpointRequest stop = vm.eventRequestManager().createBreakpointRequest(methods.get(0).locationOfCodeIndex(0));
            stop.addThreadFilter(threads.get(who));
            stop.addCountFilter(1);
            stop.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            stop.enable();
        }

        /** Follow a script of steps "H", "C", "T" (let that actor go to its next stop) and "H@tryGrant" (arm, then go). */
        void play(String actors, String[] script) throws Exception {
            String first = label("M", stand("M"));
            if (!first.startsWith("subject ") || !first.endsWith(" timeout task of W1 found")) throw new Unobserved(first);
            subject = first.split(" ")[1];
            go("M");
            line.add(label("M", stand("M")));
            go("M");
            for (char actor : actors.toCharArray())
                if (!label(String.valueOf(actor), stand(String.valueOf(actor))).equals("ready")) throw new Unobserved(actor + " did not start at its hook");
            for (String step : script) {
                String who = step.substring(0, 1);
                if (step.length() > 1) gate(who, step.substring(2));
                go(who);
                String label = label(who, stand(who));
                boolean gated = label.startsWith("at ");
                if (gated != step.length() > 1) throw new Unobserved(who + " stands " + label + " where the script has " + step);
                line.add(who + ":" + label);
            }
            for (char actor : actors.toCharArray()) {
                String who = String.valueOf(actor);
                if (standing.get(who).isEmpty()) throw new Unobserved(who + " was let go past its last hook");
                if (label(who, stand(who)).startsWith("at ")) throw new Unobserved("the script leaves " + who + " at a gate");
                go(who);
            }
            for (String label = label("M", stand("M")); !label.equals("done"); label = label("M", stand("M"))) {
                line.add(label);
                go("M");
            }
            go("M");
        }
    }

    /** Run one scripted history in a second JVM; `first` goes before the class path this JVM runs on. */
    static String scheduled(String actors, String[] script, Path first, String expected) throws Exception {
        String java = System.getProperty("java.home") + "/bin/java";
        String classPath = (first == null ? "" : first + System.getProperty("path.separator")) + System.getProperty("java.class.path");
        Process child = new ProcessBuilder(java, "-XX:-UsePerfData", "-Xmx128m", "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "--add-opens", "java.base/java.util.concurrent=ALL-UNNAMED",
                "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:0",
                "-cp", classPath, GatedHandoff.class.getName(), actors).redirectErrorStream(true).start();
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
            Session session = new Session(socket.attach(arguments), deadline);
            try {
                session.play(actors, script);
                while (session.connected && System.nanoTime() < deadline) session.pump(50);
            } catch (Unobserved why) {
                return "unobserved(" + why.getMessage() + "; seen: " + String.join(";", session.line) + ")";
            } catch (VMDisconnectedException gone) {
                if (session.line.isEmpty() || !session.line.get(session.line.size() - 1).startsWith("end["))
                    return "unobserved(the second JVM went away; seen: " + String.join(";", session.line) + ")";
            }
            if (!expected.equals(session.subject)) return "unobserved(the second JVM loaded SemaphoreBulkhead " + session.subject + ", not " + expected + ")";
            return String.join(";", session.line);
        } finally {
            child.destroyForcibly();
        }
    }

    static String joined(List<String> parts) {
        return String.join(" || ", parts);
    }

    /** X4.4: W1's expiry as the third contender, in three serial orders and with each winner held at its decision. */
    static String expiryHistories() throws Exception {
        String original = sha256(resource(Class.forName(SEMAPHORE)));
        String[][] histories = {
                {"expiry, cancel, release", "T", "C", "H"},
                {"cancel, expiry, release", "C", "T", "H"},
                {"release, expiry, cancel", "H", "T", "C"},
                {"expiry decided, then cancel and release, then expiry completes", "T@completeExceptionally", "C", "H", "T"},
                {"release polled W1, then expiry and cancel, then release resumes", "H@tryGrant", "T", "C", "H"},
                {"cancel decided, then expiry and release, then cancel completes", "C@cancel", "T", "H", "C"}};
        List<String> parts = new ArrayList<>();
        for (String[] history : histories) {
            String[] script = new String[history.length - 1];
            System.arraycopy(history, 1, script, 0, script.length);
            parts.add(history[0] + ": " + scheduled("HCT", script, null, original));
        }
        return joined(parts);
    }

    /** Compile one text of SemaphoreBulkhead.java against this JVM's class path; the folder of its classes. */
    static Path compiled(String name, String source) throws Exception {
        Path folder = Files.createTempDirectory(Path.of(System.getProperty("java.io.tmpdir")), name + "-");
        Path file = folder.resolve("src/io/github/resilience4j/bulkhead/internal/SemaphoreBulkhead.java");
        Files.createDirectories(file.getParent());
        Files.write(file, source.getBytes(StandardCharsets.UTF_8));
        Path classes = Files.createDirectories(folder.resolve("classes"));
        StringWriter said = new StringWriter();
        int status = javax.tools.ToolProvider.getSystemJavaCompiler().getTask(new PrintWriter(said), null, null,
                List.of("-proc:none", "-g", "-nowarn", "-encoding", "UTF-8", "-cp", System.getProperty("java.class.path"), "-d", classes.toString()), null,
                javax.tools.ToolProvider.getSystemJavaCompiler().getStandardFileManager(null, null, StandardCharsets.UTF_8).getJavaFileObjects(file)).call() ? 0 : 1;
        if (status != 0) throw new IllegalStateException("javac refused " + name + ": " + said);
        return classes;
    }

    static String classDigest(Path classes) throws Exception {
        return sha256(Files.readAllBytes(classes.resolve("io/github/resilience4j/bulkhead/internal/SemaphoreBulkhead.class")));
    }

    /**
     * The three subjects of X4.7: the original class of the bulkhead archive; the pinned source of the fix compiled
     * here unchanged; and the same source with one statement changed (RETURNS to LOSES), compiled the same way. The
     * source is the fixture fixtures/fix-source/SemaphoreBulkhead.java, held to the fix's git blob id.
     */
    static List<Object[]> subjects() throws Exception {
        byte[] pinned = Files.readAllBytes(Path.of("fixtures/fix-source/SemaphoreBulkhead.java"));
        MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
        sha1.update(("blob " + pinned.length + "\0").getBytes(StandardCharsets.UTF_8));
        StringBuilder blob = new StringBuilder();
        for (byte b : sha1.digest(pinned)) blob.append(String.format("%02x", b));
        if (!blob.toString().equals(FIX_BLOB)) throw new IllegalStateException("the source fixture is blob " + blob + ", not the fix's " + FIX_BLOB);
        String source = new String(pinned, StandardCharsets.UTF_8);
        int once = source.indexOf(RETURNS);
        if (once < 0 || source.indexOf(RETURNS, once + 1) >= 0) throw new IllegalStateException("the drain's return of a lost grant is not in the source once");
        Path unchanged = compiled("recompiled-unchanged", source);
        Path mutant = compiled("lost-reserved-permit", source.substring(0, once) + LOSES + source.substring(once + RETURNS.length()));
        List<Object[]> subjects = new ArrayList<>();
        subjects.add(new Object[] {"original", null, sha256(resource(Class.forName(SEMAPHORE)))});
        subjects.add(new Object[] {"recompiled-unchanged", unchanged, classDigest(unchanged)});
        subjects.add(new Object[] {"lost-reserved-permit", mutant, classDigest(mutant)});
        return subjects;
    }

    /** The subjects' class digests alone: what the registration binds each line of X4.7 to. Runs no history. */
    static String subjectDigests() throws Exception {
        List<String> parts = new ArrayList<>();
        for (Object[] subject : subjects()) parts.add(subject[0] + " SemaphoreBulkhead.class=" + subject[2]);
        return joined(parts);
    }

    /** X4.7: W1 withdrawn while the drain stands between its poll of W1 and W1's grant decision, on each subject. */
    static String lostGrantSubjects() throws Exception {
        List<String> parts = new ArrayList<>();
        for (Object[] subject : subjects())
            parts.add(subject[0] + " SemaphoreBulkhead.class=" + subject[2] + ": "
                    + scheduled("HC", new String[] {"H@tryGrant", "C", "H"}, (Path) subject[1], (String) subject[2]));
        return joined(parts);
    }
}
