import java.io.IOException;
import java.time.Duration;
import org.springframework.core.retry.RetryPolicy;

public class PublicCaller {
    public static String observe(String[] args) {
        boolean filter = args[0].equals("4");
        var builder = RetryPolicy.builder();
        if (filter) {
            builder.includes(IOException.class);
        }
        if (!args[0].equals("3")) {
            builder.timeout(args[0].equals("2") ? Duration.ZERO : Duration.ofMillis(42));
        }
        RetryPolicy policy = builder.build();
        Duration timeout = policy.getTimeout();
        String backOff = policy.getBackOff().toString();
        String text = policy.toString();
        String retry = filter ? " retry=" + policy.shouldRetry(new IOException()) : "";
        String prefix = "DefaultRetryPolicy[" + (filter ? "includes=[java.io.IOException], " : "");
        String suffix = "backOff=" + backOff + "]";
        return "getter=" + timeout + " omitted=" + text.equals(prefix + suffix)
                + " active=" + text.equals(prefix + "timeout=PT0.042S, " + suffix)
                + retry + " B=" + backOff + " text=" + text;
    }
}
