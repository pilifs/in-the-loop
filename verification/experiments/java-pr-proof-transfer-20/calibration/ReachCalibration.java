/** A separate primitive-only calibration fixture. No upstream campaign classes are used. */
public class ReachCalibration {
    public static int observed(int x) { return x + 1; }

    public static void check(int x) {
        if (x >= 0 && x <= 2) {
            int result = observed(x);
            assert result > x : "positive readback";
        }
    }

    public static void falseControl(int x) {
        if (x >= 0 && x <= 2) {
            int result = observed(x);
            assert result == 0 : "false post-call readback";
        }
    }

    public static void main(String[] args) {
        if (args[0].equals("false")) falseControl(1);
        else check(1);
    }
}
