import java.time.chrono.AbstractChronology;
import java.time.temporal.ChronoField;
import java.time.temporal.ValueRange;
import java.util.function.LongPredicate;
import org.threeten.extra.chrono.*;

/**
 * The days that each calendar declares, by {@code range(EPOCH_DAY)}, beside the ones that {@code dateEpochDay} takes. Noticed
 * while {@link Calendars} was written: some calendars declare days that they refuse. No checker takes part.
 */
public class Ranges {
    /** The last day in a direction that is taken, from one that is. */
    static long last(long taken, long refused, LongPredicate takes) {
        while (Math.abs(refused - taken) > 1) {
            long middle = taken + (refused - taken) / 2;
            if (takes.test(middle)) taken = middle; else refused = middle;
        }
        return taken;
    }

    static void show(AbstractChronology calendar) {
        LongPredicate takes = day -> {
            try { return calendar.dateEpochDay(day).toEpochDay() == day; } catch (RuntimeException refused) { return false; }
        };
        ValueRange declared = calendar.range(ChronoField.EPOCH_DAY);
        long low = declared.getMinimum(), high = declared.getMaximum(), first = takes.test(low) ? low : last(0, low, takes), end = takes.test(high) ? high : last(0, high, takes);
        String why = "";
        for (long day : new long[] {low, high}) try { calendar.dateEpochDay(day); } catch (RuntimeException e) { why += " | " + day + ": " + e.getClass().getSimpleName() + " " + e.getMessage(); }
        System.out.println(calendar.getId() + " declares " + low + " to " + high + " and takes " + (first == low && end == high ? "them all" : first + " to " + end) + why);
    }

    public static void main(String[] args) {
        AbstractChronology[] calendars = {BritishCutoverChronology.INSTANCE, CopticChronology.INSTANCE, DiscordianChronology.INSTANCE, EthiopicChronology.INSTANCE,
            InternationalFixedChronology.INSTANCE, JulianChronology.INSTANCE, PaxChronology.INSTANCE, Symmetry010Chronology.INSTANCE, Symmetry454Chronology.INSTANCE};
        for (AbstractChronology calendar : calendars) show(calendar);
    }
}
