import java.io.PrintWriter;
import java.io.StringWriter;
import org.apache.commons.cli.HelpFormatter;
import org.apache.commons.cli.Option;
import org.apache.commons.cli.Options;

public class PublicCaller {
    private static int[] columns(int padding, boolean wide, String version) {
        Option.Builder option = Option.builder("n").since(version).desc("Count");
        if (wide) {
            option.longOpt("number");
        }
        Options options = new Options().addOption(option.get());
        StringWriter buffer = new StringWriter();
        PrintWriter output = new PrintWriter(buffer);
        HelpFormatter.builder().setShowSince(true).get().printHelp(
                output, 80, "count", null, options, padding, 5, null, false);
        output.flush();
        int header = -1;
        int row = -1;
        for (String line : buffer.toString().split("\\R")) {
            if (line.startsWith("Options")) {
                header = line.indexOf("Since");
            }
            if (line.contains("-n")) {
                row = line.indexOf(version);
            }
        }
        return new int[]{header, row};
    }

    public static String observe(String[] args) {
        if (args[0].equals("wide")) {
            int[] pair = columns(3, true, "1.0");
            return pair[0] + "," + pair[1];
        }
        StringBuilder offsets = new StringBuilder();
        boolean holds = true;
        for (int p = 3; p <= 8; p++) {
            int[] pair = columns(p, false, "1.0");
            if (p > 3) offsets.append(" ");
            offsets.append(pair[0]).append(",").append(pair[1]);
            holds &= pair[0] >= 0 && pair[1] == pair[0];
            if (args[0].equals("formula")) holds &= pair[0] == Math.max(7, p + 2) + p;
        }
        return offsets + " " + holds;
    }
}
