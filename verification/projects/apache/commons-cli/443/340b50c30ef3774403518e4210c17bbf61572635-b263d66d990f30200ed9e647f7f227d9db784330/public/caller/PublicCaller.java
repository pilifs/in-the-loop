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
        int[] offsets = columns(args[0].equals("padding") ? 4 : 3, args[0].equals("wide"),
                args[0].equals("version") ? "1.1234.5678" : "1.0");
        return offsets[0] + "," + offsets[1];
    }

    public static boolean aligned(int padding) {
        int[] offsets = columns(padding, false, "1.0");
        return offsets[0] == 7 + padding && offsets[1] == offsets[0];
    }

    public static void main(String[] args) {
        System.out.println(aligned(Integer.parseInt(args[0])));
    }
}
