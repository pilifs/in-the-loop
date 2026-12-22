import java.lang.management.ThreadInfo;

import org.springframework.boot.actuate.management.ThreadDumpEndpoint;

public class PublicCaller {
    static final String OBJECT = " (a java.lang.Object)";

    static final String WAIT = "state=WAITING top=java.lang.Object.wait0 lock=<target>" + OBJECT;

    /**
     * The worker's block of the text dump: its state line, its top frame and the line below that frame. The block
     * is found by the worker's name and id. The target's identity is written as <target> and the caller's own
     * thread as <holder>, so that the text is the same in every JVM.
     */
    static String block(String dump, ThreadFixture fixture, Thread holder) {
        String[] lines = dump.split("\n", -1);
        String header = "\"" + fixture.worker.getName() + "\" - Thread t@" + fixture.worker.threadId();
        int at = -1;
        int blocks = 0;
        for (int i = 0; i < lines.length; i++) {
            if (lines[i].equals(header)) {
                at = i;
                blocks++;
            }
        }
        if (blocks != 1 || at + 3 >= lines.length) {
            return "blocks=" + blocks;
        }
        StackTraceElement[] stack = ThreadFixture.BEAN.getThreadInfo(fixture.worker.threadId(), 1).getStackTrace();
        String frame = (stack.length == 1 && lines[at + 2].equals("\tat " + stack[0]))
                ? stack[0].getClassName() + "." + stack[0].getMethodName() : "differs: " + Recorder.text(lines[at + 2]);
        String below = lines[at + 3].startsWith("\t- ") ? lines[at + 3] : "no line";
        below = below.replace("<" + fixture.targetHex() + ">", "<target>")
            .replace(" owned by \"" + holder.getName() + "\" t@" + holder.threadId(), " owned by <holder>");
        return "blocks=1 state line=\"" + Recorder.text(lines[at + 1]) + "\" top frame=" + frame + " line below=\""
                + Recorder.text(below) + "\"";
    }

    static ThreadInfo structured(ThreadDumpEndpoint endpoint, ThreadFixture fixture) {
        for (ThreadInfo info : endpoint.threadDump().getThreads()) {
            if (info.getThreadId() == fixture.worker.threadId()) {
                return info;
            }
        }
        return null;
    }

    /**
     * One history. The worker is first brought to the state the JDK's own management bean must report, three
     * samples in a row. Only then is the endpoint read, and the bean is asked again afterwards. If the state is
     * not reached, the row says so and reads no dump.
     */
    static String history(String kind) throws InterruptedException {
        Thread me = Thread.currentThread();
        String worker = kind.equals("timed-wait") || kind.equals("park") || kind.equals("enter") ? kind : "wait";
        ThreadFixture fixture = new ThreadFixture(worker, "u25-" + kind + "-" + Long.toHexString(System.nanoTime()));
        ThreadDumpEndpoint endpoint = new ThreadDumpEndpoint();
        try {
            if (kind.equals("enter")) {
                synchronized (fixture.target) {
                    fixture.worker.start();
                    return read(endpoint, fixture, me, false,
                            "state=BLOCKED top=ThreadFixture.enterMonitor lock=<target>" + OBJECT + " owner=holder");
                }
            }
            fixture.worker.start();
            String first = switch (kind) {
                case "timed-wait" -> "state=TIMED_WAITING top=java.lang.Object.wait0 lock=<target>" + OBJECT + " owner=none";
                case "park" -> "state=WAITING top=jdk.internal.misc.Unsafe.park lock=<target>" + OBJECT + " owner=none";
                default -> WAIT + " owner=none";
            };
            String unmet = fixture.await(first, me);
            if (unmet != null) {
                return "unmet fixture condition: wanted " + first + ", observed " + unmet;
            }
            switch (kind) {
                case "wait", "timed-wait", "park":
                    return read(endpoint, fixture, me, false, first);
                case "structured":
                    return read(endpoint, fixture, me, true, first);
                case "held":
                    synchronized (fixture.target) {
                        return read(endpoint, fixture, me, false, WAIT + " owner=holder");
                    }
                case "notified":
                    synchronized (fixture.target) {
                        fixture.target.notifyAll();
                        return read(endpoint, fixture, me, false,
                                "state=BLOCKED top=java.lang.Object.wait0 lock=<target>" + OBJECT + " owner=holder");
                    }
                default:
                    throw new IllegalArgumentException(kind);
            }
        }
        finally {
            fixture.release();
        }
    }

    static String read(ThreadDumpEndpoint endpoint, ThreadFixture fixture, Thread me, boolean structured, String wanted)
            throws InterruptedException {
        String unmet = fixture.await(wanted, me);
        if (unmet != null) {
            return "unmet fixture condition: wanted " + wanted + ", observed " + unmet;
        }
        StringBuilder out = new StringBuilder("fixture: " + wanted);
        if (structured) {
            out.append(" / structured: ").append(fixture.describe(structured(endpoint, fixture), me));
        }
        out.append(" / text: ").append(block(endpoint.textThreadDump(), fixture, me));
        String after = fixture.describe(ThreadFixture.BEAN.getThreadInfo(fixture.worker.threadId(), 4), me);
        return out.append(" / fixture unchanged after the dump=").append(after.equals(wanted)).toString();
    }

    public static String observe(String[] args) throws InterruptedException {
        return history(args[0]);
    }
}
