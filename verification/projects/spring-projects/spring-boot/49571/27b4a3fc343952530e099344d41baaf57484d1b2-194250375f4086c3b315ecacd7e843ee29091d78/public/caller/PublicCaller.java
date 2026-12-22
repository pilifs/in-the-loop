import org.springframework.boot.ansi.AnsiColor;
import org.springframework.boot.ansi.AnsiOutput;
import org.springframework.boot.ansi.AnsiOutput.Enabled;

public class PublicCaller {
    /** One red "ok" as AnsiOutput renders it now, the escape character written as its code unit. */
    static String red() {
        return Recorder.text(AnsiOutput.toString(AnsiColor.RED, "ok"));
    }

    /**
     * args: the history and the operating system name. The name is set before the first use of AnsiOutput, which
     * reads it once when the JVM initializes the class, and every row runs in a JVM of its own.
     */
    public static String observe(String[] args) {
        String previous = System.getProperty("os.name");
        System.setProperty("os.name", args[1]);
        try {
            String seen = "os.name=" + System.getProperty("os.name");
            switch (args[0]) {
                case "detect":
                    AnsiOutput.setEnabled(Enabled.DETECT);
                    AnsiOutput.setConsoleAvailable(true);
                    return seen + " / detect=" + red();
                case "modes": {
                    AnsiOutput.setEnabled(Enabled.DETECT);
                    AnsiOutput.setConsoleAvailable(false);
                    String detect = red();
                    AnsiOutput.setEnabled(Enabled.ALWAYS);
                    String always = red();
                    AnsiOutput.setEnabled(Enabled.NEVER);
                    return seen + " / detect=" + detect + " / always=" + always + " / never=" + red();
                }
                default:
                    throw new IllegalArgumentException(args[0]);
            }
        }
        finally {
            AnsiOutput.setEnabled(Enabled.DETECT);
            AnsiOutput.setConsoleAvailable(null);
            System.setProperty("os.name", previous);
        }
    }
}
