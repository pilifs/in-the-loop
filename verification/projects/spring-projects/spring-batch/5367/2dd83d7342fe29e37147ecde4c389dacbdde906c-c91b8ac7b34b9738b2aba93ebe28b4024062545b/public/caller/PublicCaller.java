import org.springframework.batch.core.ExitStatus;

public class PublicCaller {
    private final Throwable e = new Exception("first");
    private final Throwable f = new Exception("second");

    private String state(ExitStatus status) {
        Throwable error = status.getExitException();
        String ref = error == null ? "null" : error == e ? "e" : error == f ? "f" : "other";
        return status.getExitCode() + "(" + status.getExitDescription() + "," + ref + ")";
    }

    private String run(String operation) {
        ExitStatus a = new ExitStatus("FAILED", "d");
        ExitStatus b = new ExitStatus("FAILED", "d", e);
        ExitStatus savedA = a;
        ExitStatus savedB = b;
        String result;
        switch (operation) {
            case "combine" -> result = state(a.and(b));
            case "reverse" -> result = state(b.and(a));
            case "identity" -> {
                ExitStatus same = a.and(null);
                result = state(same) + ", same=" + (same == savedA);
            }
            case "twice" -> {
                ExitStatus first = a.and(b);
                String before = state(first);
                ExitStatus second = a.and(new ExitStatus("FAILED", "d", f));
                result = "first=" + before + " then " + state(first) + ", second=" + state(second);
            }
            case "replace" -> result = state(b.replaceExitCode("STOPPED"));
            case "append" -> result = state(b.addExitDescription("detail"));
            default -> throw new IllegalArgumentException(operation);
        }
        return result + " / a=" + state(savedA) + " / b=" + state(savedB);
    }

    public static String observe(String[] args) {
        return new PublicCaller().run(args[0]);
    }
}
