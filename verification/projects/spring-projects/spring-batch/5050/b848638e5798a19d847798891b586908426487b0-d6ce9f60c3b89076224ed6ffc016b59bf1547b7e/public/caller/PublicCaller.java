import org.springframework.batch.core.job.parameters.JobParameter;

public class PublicCaller {
    public static String observe(String[] args) {
        try {
            JobParameter<String> p = switch (args[0]) {
                case "missing" -> new JobParameter<>(null, "v", String.class, true);
                case "unidentified" -> new JobParameter<>(null, "v", String.class, false);
                case "valid" -> new JobParameter<>("p", "v", String.class, true);
                case "overload" -> new JobParameter<>("p", null, String.class);
                default -> throw new IllegalArgumentException(args[0]);
            };
            return "name=" + (p.name() == null ? "<null>" : p.name()) + ", value=" + p.value()
                    + ", type=" + p.type().getName() + ", identifying=" + p.identifying();
        } catch (IllegalArgumentException failure) {
            return failure.getClass().getName() + "(" + failure.getMessage() + "), cause=" + failure.getCause();
        }
    }
}
