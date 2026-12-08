import java.util.concurrent.FutureTask;

/** A task whose body asks for its own result: the one actor parks on the task it is running. */
public final class SelfWait {
    static FutureTask<String> task;

    static void setup() throws Exception {
        FutureTask<String> warm = new FutureTask<>(() -> "the JDK's own first-use work happens here, before the actors");
        warm.run();
        warm.get();
        task = new FutureTask<>(() -> task.get());
    }

    static void actor0() {
        task.run();
    }

    static String observe() {
        return "done=" + task.isDone();
    }
}
