import java.util.concurrent.Callable;

/**
 * How one call ended, shared by the V01 and V02 callers: the exception's type, message and cause, and the first method
 * that refused, read past the precondition helpers of Guava and Spring. It uses the JDK alone.
 */
public final class Outcome {
    private Outcome() {
    }

    /** What a call returned, rendered by the caller, or how it threw. */
    static String of(Callable<String> call) {
        try {
            return call.call();
        }
        catch (Throwable ex) {
            return "throws " + describe(ex);
        }
    }

    /** Type and message of the exception, each cause in turn, and where the outermost one was raised. */
    static String describe(Throwable thrown) {
        StringBuilder out = new StringBuilder(thrown.getClass().getName()).append(": ").append(thrown.getMessage());
        if (thrown.getCause() == null) {
            out.append(", without a cause");
        }
        int depth = 0;
        for (Throwable cause = thrown.getCause(); cause != null && depth < 12; cause = cause.getCause(), depth++) {
            out.append(", caused by ").append(cause.getClass().getName()).append(": ").append(cause.getMessage());
        }
        return out.append(", raised in ").append(raisedIn(thrown)).toString();
    }

    private static String raisedIn(Throwable thrown) {
        for (StackTraceElement frame : thrown.getStackTrace()) {
            String type = frame.getClassName();
            if (type.startsWith("java.") || type.startsWith("jdk.") || type.equals("com.google.common.base.Preconditions")
                    || type.equals("org.springframework.util.Assert")) {
                continue;
            }
            return type + "." + (frame.getMethodName().startsWith("lambda$") ? "a lambda" : frame.getMethodName());
        }
        return "no frame";
    }
}
