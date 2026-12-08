import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

/**
 * Runs inside the JVM whose schedules are explored. It builds the scenario's initial state, starts one thread an
 * actor and never chooses an order itself: the controller (ScheduleController) holds each actor at the first
 * instruction of its call and decides every step from there.
 *
 * A scenario is a class with static methods: an optional setup(), actor0() to actorN-1(), each one call an actor
 * makes, and observe(), which returns the terminal observation as a string and is called when every actor has
 * finished or none can move.
 */
public final class ScheduleMain {
    private ScheduleMain() {
    }

    public static void main(String[] args) throws Exception {
        Class<?> scenario = Class.forName(args[0]);
        int actors = Integer.parseInt(args[1]);
        Method[] calls = new Method[actors];
        for (int i = 0; i < actors; i++) {
            calls[i] = scenario.getDeclaredMethod("actor" + i);
            calls[i].setAccessible(true);
        }
        Method observe = scenario.getDeclaredMethod("observe");
        observe.setAccessible(true);
        try {
            Method setup = scenario.getDeclaredMethod("setup");
            setup.setAccessible(true);
            setup.invoke(null);
        } catch (NoSuchMethodException none) {
            // a scenario may build its state in its static initializer
        }
        String[] ends = new String[actors];
        Thread observer = new Thread(new Observer(observe, ends), "itl-observer");
        observer.setDaemon(true);
        observer.start();
        for (int i = 0; i < actors; i++) {
            new Thread(new Call(calls[i], ends, i), "itl-actor-" + i).start();
        }
        observer.join();
    }

    /** The observer waits here, held by the controller, until the run has reached a terminal state. */
    static void atTerminal() {
    }

    /** The controller reads both arguments here. */
    static void report(String observation, String ends) {
    }

    private static final class Call implements Runnable {
        private final Method call;
        private final String[] ends;
        private final int index;

        Call(Method call, String[] ends, int index) {
            this.call = call;
            this.ends = ends;
            this.index = index;
        }

        @Override
        public void run() {
            try {
                call.invoke(null);
                ends[index] = "returned";
            } catch (InvocationTargetException thrown) {
                ends[index] = thrown.getCause().getClass().getName();
            } catch (Throwable other) {
                ends[index] = "launcher:" + other.getClass().getName();
            }
        }
    }

    private static final class Observer implements Runnable {
        private final Method observe;
        private final String[] ends;

        Observer(Method observe, String[] ends) {
            this.observe = observe;
            this.ends = ends;
        }

        @Override
        public void run() {
            atTerminal();
            String seen;
            try {
                seen = String.valueOf(observe.invoke(null));
            } catch (InvocationTargetException thrown) {
                seen = "observer threw " + thrown.getCause();
            } catch (Throwable other) {
                seen = "observer failed " + other;
            }
            StringBuilder all = new StringBuilder();
            for (int i = 0; i < ends.length; i++) {
                all.append(i == 0 ? "" : ",").append(ends[i] == null ? "unfinished" : ends[i]);
            }
            report(seen, all.toString());
        }
    }
}
