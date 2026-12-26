import java.util.Random;

/**
 * The claims of {@link Calendar} on the JVM: every day of two centuries around 1970, then random values and the ends of an
 * int and a long. The two false ones have to fail somewhere.
 */
public class Table {
    static int calls, wrong;
    static String first = "-";

    static void count(boolean holds, long at) {
        calls++;
        if (!holds && wrong++ == 0) first = Long.toString(at);
    }

    static void report(String name) {
        System.out.println(name + " " + calls + " " + wrong + " " + first);
        calls = wrong = 0;
        first = "-";
    }

    static void days(int day) { count(Calendar.dateBack(day) && Calendar.date(day), day); }

    static void times(long time) {
        count(Calendar.millisBack(time) && Calendar.microsBack(time) && Calendar.localBack(time) && Calendar.localMicrosBack(time)
            && Calendar.local(time), time);
    }

    public static void main(String[] args) {
        Random random = new Random(2520);
        for (int day = -36525; day <= 36525; day++) days(day);
        for (int i = 0; i < 2000000; i++) days(random.nextInt());
        for (int k = 0; k < 1000; k++) { days(Integer.MIN_VALUE + k); days(Integer.MAX_VALUE - k); }
        report("days");
        for (int i = 0; i < 1000000; i++) times(random.nextLong() >> random.nextInt(40));
        for (int k = 0; k < 1000; k++) { times(Long.MIN_VALUE + k); times(Long.MAX_VALUE - k); times(k - 500); }
        report("times");
        for (int day = -36525; day <= 36525; day++) count(Calendar.dateWithASlip(day), day);
        report("slip");
        for (int k = -1000; k <= 1000; k++) count(Calendar.localCutOff(k * 1000003L), k * 1000003L);
        report("cut");
    }
}
