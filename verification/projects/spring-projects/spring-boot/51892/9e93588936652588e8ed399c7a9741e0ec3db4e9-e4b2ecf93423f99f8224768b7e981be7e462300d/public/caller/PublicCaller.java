import java.lang.reflect.Field;
import java.time.Period;
import java.time.temporal.ChronoUnit;

import org.springframework.boot.convert.ApplicationConversionService;
import org.springframework.boot.convert.PeriodFormat;
import org.springframework.boot.convert.PeriodStyle;
import org.springframework.boot.convert.PeriodUnit;
import org.springframework.core.convert.TypeDescriptor;

public class PublicCaller {
    /** The real annotated field the conversion service reads the style and the unit from. */
    @PeriodFormat(PeriodStyle.SIMPLE)
    @PeriodUnit(ChronoUnit.WEEKS)
    Period weeks;

    static String failure(RuntimeException ex) {
        Throwable cause = ex.getCause();
        return ex.getClass().getName() + " message=" + ex.getMessage() + " cause=" + (cause == null ? "null" : cause.getClass().getName());
    }

    /** Print, then read the printed text back with the same style. A failure is followed by a print in days. */
    static String print(Period value, ChronoUnit unit) {
        String text;
        try {
            text = PeriodStyle.SIMPLE.print(value, unit);
        } catch (RuntimeException ex) {
            return "print threw " + failure(ex) + " / afterwards print(ZERO, DAYS)="
                    + PeriodStyle.SIMPLE.print(Period.ZERO, ChronoUnit.DAYS);
        }
        Period back = PeriodStyle.SIMPLE.parse(text);
        return "print=" + text + " / parse=" + back + " equalsInput=" + back.equals(value) + " isZero=" + back.isZero();
    }

    /** No catch here: a failure reaches the launcher, which records the thrown type and its causes. */
    static String convert(Period value) throws NoSuchFieldException {
        Field field = PublicCaller.class.getDeclaredField("weeks");
        TypeDescriptor source = new TypeDescriptor(field);
        boolean annotated = source.hasAnnotation(PeriodFormat.class) && source.hasAnnotation(PeriodUnit.class);
        Object converted = new ApplicationConversionService().convert(value, source, TypeDescriptor.valueOf(String.class));
        return "annotated=" + annotated + " / class=" + (converted == null ? "null" : converted.getClass().getName())
                + " value=" + converted + " iso=" + value;
    }

    /** Zero under no unit and under each of the JDK's units, in their declared order. */
    static String everyUnit() {
        StringBuilder out = new StringBuilder();
        int printed = 0;
        int failed = 0;
        ChronoUnit[] units = ChronoUnit.values();
        for (int i = -1; i < units.length; i++) {
            ChronoUnit unit = (i < 0) ? null : units[i];
            out.append(i < 0 ? "" : " ").append(unit == null ? "null" : unit.name()).append("=");
            try {
                String text = PeriodStyle.SIMPLE.print(Period.ZERO, unit);
                out.append(text).append("~").append(PeriodStyle.SIMPLE.parse(text));
                printed++;
            } catch (RuntimeException ex) {
                out.append(ex.getClass().getSimpleName());
                failed++;
            }
        }
        return out + " / printed=" + printed + " failed=" + failed;
    }

    public static String observe(String[] args) throws NoSuchFieldException {
        return switch (args[0]) {
            case "zero-weeks" -> print(Period.ZERO, ChronoUnit.WEEKS);
            case "one-week" -> print(Period.ofWeeks(1), ChronoUnit.WEEKS);
            case "zero-years" -> print(Period.ZERO, ChronoUnit.YEARS);
            case "field-zero" -> convert(Period.ZERO);
            case "field-three-days" -> convert(Period.ofDays(3));
            case "every-unit" -> everyUnit();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
