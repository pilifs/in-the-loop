import java.io.IOException;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Proxy;
import java.util.concurrent.Callable;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

import org.springframework.boot.buildpack.platform.json.MappedObject;

/**
 * Projects a JSON object onto an interface through the buildpack module's MappedObject, as a subclass in another
 * package does: the constructor and the two wrappers below are the whole of the protected API that is used, and
 * nothing reaches the invocation handler by reflection. The buildpack module on the class path is the wiring
 * examples/647-boot-buildpack-cache-selection started from; the projection interfaces are this caller's own.
 */
public class PublicCaller {

    /** The brief's interface: three abstract String methods without parameters. */
    public interface Person {

        String get();

        String is();

        String getName();

    }

    /** A valid accessor with the second prefix, for a JSON boolean. */
    public interface Flags {

        boolean isActive();

    }

    public static class Document extends MappedObject {

        public Document(JsonNode node) {
            super(node, MethodHandles.lookup());
        }

        public static Document parse(String json) throws IOException {
            return of(json, Document::new);
        }

        public <T> T at(String expression, Class<T> type) {
            return valueAt(expression, type);
        }

    }

    /** One call: what it returned with its runtime type, or what it threw with its message and cause. */
    static String call(Callable<Object> call) {
        try {
            return "returns " + Recorder.scalar(call.call());
        }
        catch (Throwable ex) {
            return "throws " + ex.getClass().getName() + "(" + (ex.getMessage() == null ? "no message" : Recorder.text(ex.getMessage())) + ")"
                    + (ex.getCause() == null ? ", no cause" : ", cause " + ex.getCause().getClass().getName());
        }
    }

    /**
     * One call on a thread of its own with a small stack, so that a call that recurses without end stops early.
     * The answer says whether a value came back. The types that follow are what this JVM threw: they depend on
     * which classes it had loaded before, and no row predicts them.
     */
    static String onItsOwnThread(String label, Callable<Object> call) throws InterruptedException {
        String[] answer = new String[1];
        Thread thread = new Thread(null, () -> {
            try {
                answer[0] = label + " returns " + Recorder.scalar(call.call());
            }
            catch (Throwable ex) {
                Throwable root = ex;
                for (int links = 0; root.getCause() != null && links < 1_000_000; links++) {
                    root = root.getCause();
                }
                answer[0] = label + " does not return: throws " + ex.getClass().getName() + ", root cause " + root.getClass().getName();
            }
        }, "object-method", 256 * 1024);
        thread.start();
        thread.join();
        return answer[0];
    }

    private static String created(Object projection) {
        return "projection created as a proxy: " + (projection != null && Proxy.isProxyClass(projection.getClass()));
    }

    public static String observe(String[] args) throws Exception {
        String history = args[0];
        String json = args[1];
        Document document = Document.parse(json);
        if (history.equals("isActive")) {
            Flags flags = document.at("/person", Flags.class);
            return created(flags) + "; isActive() " + call(flags::isActive);
        }
        Person person = document.at("/person", Person.class);
        switch (history) {
            case "get":
                return created(person) + "; get() " + call(person::get);
            case "is":
                return created(person) + "; is() " + call(person::is);
            case "getName":
                return created(person) + "; getName() " + call(person::getName);
            case "get then getName twice": {
                String failed = call(person::get);
                String first = call(person::getName);
                String second = call(person::getName);
                String independent = new ObjectMapper().readTree(json).at("/person/name").asString();
                return created(person) + "; get() " + failed + "; getName() " + first + "; getName() again " + second
                        + "; an independent parse reads " + Recorder.scalar(independent);
            }
            case "Object methods": {
                String text = onItsOwnThread("toString()", person::toString);
                String hash = onItsOwnThread("hashCode()", person::hashCode);
                String same = onItsOwnThread("equals(itself)", () -> person.equals(person));
                return created(person) + "; " + text + "; " + hash + "; " + same + "; then getName() " + call(person::getName);
            }
            default:
                throw new IllegalArgumentException(history);
        }
    }

}
